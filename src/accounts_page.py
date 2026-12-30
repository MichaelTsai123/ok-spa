"""Settings page for the optional saved-login account rotation.

The page edits ``configs/accounts.json`` through :mod:`src.accounts` and shows
the risk note that rotation is opt-in.  It never stores a password or a
verification code, and it only ever displays masked phone numbers and masked
UIDs.  Server channel/clock settings and the timed rotation schedule live on
the same page so all multi-account configuration is in one file.
"""

from __future__ import annotations

import logging

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QFormLayout, QHBoxLayout,
    QHeaderView, QLineEdit, QSizePolicy, QSpinBox, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from ok.ui.qt.kit import Button, Card, Label
from ok.ui.qt.widget.CustomTab import CustomTab

from src import accounts
from src.account_schedule import (
    SCHEDULE_DAILY, SCHEDULE_INTERVAL, SCHEDULE_MODES,
    RotationSchedule, ScheduleError,
)
from src.game_server import (
    CHANNEL_AUTO, CHANNEL_BILIBILI_CN, CHANNEL_CHOICES, CHANNEL_GLOBAL,
    CHANNEL_OFFICIAL_CN, GameServerError, ServerProfile,
    format_clock_minutes, format_timezone_offset, format_weekdays_list,
    parse_weekdays_list,
)
from src.ui_text import tr as _tr

logger = logging.getLogger(__name__)

_COLUMNS = (
    ("label", "账号", "Account"),
    ("phone", "手机号前 3 后 4", "Phone (first 3 / last 4)"),
    ("uid", "UID（脱敏）", "UID (masked)"),
    ("profile", "方案", "Profile"),
    ("channel", "通道", "Channel"),
    ("server", "区服", "Server"),
)

_WEEKDAYS = (
    (0, "周一", "Monday"),
    (1, "周二", "Tuesday"),
    (2, "周三", "Wednesday"),
    (3, "周四", "Thursday"),
    (4, "周五", "Friday"),
    (5, "周六", "Saturday"),
    (6, "周日", "Sunday"),
)


def _channel_label(channel: str) -> str:
    if channel == CHANNEL_OFFICIAL_CN:
        return _tr("官服（国服）", "Official CN")
    if channel == CHANNEL_BILIBILI_CN:
        return _tr("B 服", "Bilibili CN")
    if channel == CHANNEL_GLOBAL:
        return _tr("国际服", "Global")
    return _tr("自动识别", "Auto-detect")


def _schedule_label(mode: str) -> str:
    if mode == SCHEDULE_INTERVAL:
        return _tr("按间隔", "Every interval")
    if mode == SCHEDULE_DAILY:
        return _tr("每天定时", "Daily time")
    return _tr("关闭定时", "Off")


class AccountsPage(CustomTab):
    """List, reorder and enable the optional saved-login rotation."""

    name = _tr("多账号", "Accounts")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.book = accounts.AccountBook()
        self._entries: list[accounts.AccountEntry] = []
        self._enabled = False
        self._build_ui()
        self._load()

    # -- layout --------------------------------------------------------------
    def _build_ui(self) -> None:
        # CustomTab only provides ``view``/``vBoxLayout``; the page's widgets
        # live in its own content widget (same layout as the other custom tabs).
        self.content = QWidget(self.view)
        self.content.setObjectName("accountsContent")
        self.content.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.vBoxLayout.addWidget(self.content, 1)
        root = QVBoxLayout(self.content)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        intro = Label(
            _tr(
                "只通过游戏内已保存的登录列表切换账号：按手机号前 3 位与后 4 位识别，"
                "进入大世界后核对 UID 再加载该账号的方案。"
                "本功能默认关闭，不会保存或输入密码、验证码，也不会绕过游戏登录流程；"
                "B 服、国际服或已绑定 UID 时自动登录与轮换会暂停，需手动登录。"
                "多账号自动化可能涉及游戏用户协议与风控，请自行确认合规后再启用。",
                "Switches accounts only through the game's own saved-login list: it matches the "
                "first three and last four digits of the phone number, then verifies the UID in "
                "the open world before loading that account's profile. "
                "This feature is off by default; it never stores or types a password or a "
                "verification code and never bypasses the game login flow. On Bilibili CN, "
                "Global, or with a bound UID, automatic login and rotation pause and wait for "
                "manual login. Multi-account automation may conflict with the game's terms or "
                "risk controls, so confirm that it is acceptable for you before enabling it.",
            ),
            "secondary", self.content, word_wrap=True,
        )
        intro.setObjectName("accountsIntro")
        intro.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        root.addWidget(intro)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.enable_box = QCheckBox(_tr("启用多账号轮换", "Enable account rotation"), self.content)
        self.enable_box.setObjectName("accountsEnabled")
        self.enable_box.toggled.connect(self._on_enabled)
        bar.addWidget(self.enable_box)
        bar.addStretch(1)
        self.add_button = Button(
            _tr("添加", "Add"), variant="subtle", size="small", parent=self.content,
        )
        self.add_button.setObjectName("accountsAdd")
        self.add_button.clicked.connect(self._on_add)
        self.edit_button = Button(
            _tr("编辑", "Edit"), variant="subtle", size="small", parent=self.content,
        )
        self.edit_button.setObjectName("accountsEdit")
        self.edit_button.clicked.connect(self._on_edit)
        self.remove_button = Button(
            _tr("删除", "Remove"), variant="subtle", size="small", parent=self.content,
        )
        self.remove_button.setObjectName("accountsRemove")
        self.remove_button.clicked.connect(self._on_remove)
        for button in (self.add_button, self.edit_button, self.remove_button):
            bar.addWidget(button)
        root.addLayout(bar)

        settings_row = QHBoxLayout()
        settings_row.setSpacing(12)
        root.addLayout(settings_row)
        self._build_server_card(settings_row)
        self._build_schedule_card(settings_row)

        self.card = Card(self.content)
        self.card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(16, 12, 16, 12)
        self.table = QTableWidget(0, len(_COLUMNS), self.card)
        self.table.setObjectName("accountsTable")
        self.table.setHorizontalHeaderLabels([_tr(zh, en) for _, zh, en in _COLUMNS])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        card_layout.addWidget(self.table)
        root.addWidget(self.card, 1)

        order_bar = QHBoxLayout()
        order_bar.setSpacing(8)
        self.up_button = Button(
            _tr("上移", "Move up"), variant="subtle", size="small", parent=self.content,
        )
        self.up_button.setObjectName("accountsUp")
        self.up_button.clicked.connect(lambda: self._move(-1))
        self.down_button = Button(
            _tr("下移", "Move down"), variant="subtle", size="small", parent=self.content,
        )
        self.down_button.setObjectName("accountsDown")
        self.down_button.clicked.connect(lambda: self._move(1))
        self.save_button = Button(
            _tr("保存", "Save"), variant="primary", parent=self.content,
        )
        self.save_button.setObjectName("accountsSave")
        self.save_button.clicked.connect(self._on_save)
        order_bar.addWidget(self.up_button)
        order_bar.addWidget(self.down_button)
        order_bar.addStretch(1)
        order_bar.addWidget(self.save_button)
        root.addLayout(order_bar)

        self.status_label = Label("", "secondary", self.content, word_wrap=True)
        self.status_label.setObjectName("accountsStatus")
        root.addWidget(self.status_label)

    def _build_server_card(self, row: QHBoxLayout) -> None:
        self.server_card = Card(self.content)
        self.server_card.setObjectName("accountsServerCard")
        layout = QVBoxLayout(self.server_card)
        layout.setContentsMargins(12, 8, 12, 8)
        title = Label(_tr("区服与刷新", "Server and reset"), "secondary", self.server_card)
        layout.addWidget(title)
        form = QFormLayout()
        form.setSpacing(6)
        self.channel_combo = QComboBox(self.server_card)
        self.channel_combo.setObjectName("accountsChannel")
        for channel in CHANNEL_CHOICES:
            self.channel_combo.addItem(_channel_label(channel), channel)
        form.addRow(_tr("游戏通道", "Game channel"), self.channel_combo)
        self.server_name_edit = QLineEdit(self.server_card)
        self.server_name_edit.setObjectName("accountsServerName")
        self.server_name_edit.setMaxLength(40)
        form.addRow(_tr("区服名称", "Server name"), self.server_name_edit)
        self.bound_uid_edit = QLineEdit(self.server_card)
        self.bound_uid_edit.setObjectName("accountsBoundUid")
        self.bound_uid_edit.setPlaceholderText(_tr("留空不绑定；如 12***89", "Empty or e.g. 12***89"))
        form.addRow(_tr("绑定账号 UID", "Bound UID"), self.bound_uid_edit)
        self.timezone_edit = QLineEdit(self.server_card)
        self.timezone_edit.setObjectName("accountsTimezone")
        self.timezone_edit.setPlaceholderText(_tr("留空跟随电脑，如 UTC+08:00", "Empty follows PC, e.g. UTC+08:00"))
        form.addRow(_tr("服务器时区", "Server timezone"), self.timezone_edit)
        self.daily_reset_edit = QLineEdit(self.server_card)
        self.daily_reset_edit.setObjectName("accountsDailyReset")
        self.daily_reset_edit.setPlaceholderText("04:00")
        form.addRow(_tr("每日刷新时间", "Daily reset"), self.daily_reset_edit)
        self.weekly_weekday_combo = QComboBox(self.server_card)
        self.weekly_weekday_combo.setObjectName("accountsWeeklyWeekday")
        for value, zh, en in _WEEKDAYS:
            self.weekly_weekday_combo.addItem(_tr(zh, en), value)
        form.addRow(_tr("每周刷新日", "Weekly reset day"), self.weekly_weekday_combo)
        layout.addLayout(form)
        row.addWidget(self.server_card, 1)

    def _build_schedule_card(self, row: QHBoxLayout) -> None:
        self.schedule_card = Card(self.content)
        self.schedule_card.setObjectName("accountsScheduleCard")
        layout = QVBoxLayout(self.schedule_card)
        layout.setContentsMargins(12, 8, 12, 8)
        title = Label(_tr("定时轮换", "Timed rotation"), "secondary", self.schedule_card)
        layout.addWidget(title)
        form = QFormLayout()
        form.setSpacing(6)
        self.schedule_mode_combo = QComboBox(self.schedule_card)
        self.schedule_mode_combo.setObjectName("accountsScheduleMode")
        for mode in SCHEDULE_MODES:
            self.schedule_mode_combo.addItem(_schedule_label(mode), mode)
        form.addRow(_tr("触发方式", "Trigger"), self.schedule_mode_combo)
        self.interval_spin = QSpinBox(self.schedule_card)
        self.interval_spin.setObjectName("accountsScheduleInterval")
        self.interval_spin.setRange(1, 7 * 24 * 60)
        form.addRow(_tr("间隔（分钟）", "Interval (min)"), self.interval_spin)
        self.daily_time_edit = QLineEdit(self.schedule_card)
        self.daily_time_edit.setObjectName("accountsScheduleDailyTime")
        self.daily_time_edit.setPlaceholderText("04:30")
        form.addRow(_tr("每日时间", "Daily time"), self.daily_time_edit)
        self.weekdays_edit = QLineEdit(self.schedule_card)
        self.weekdays_edit.setObjectName("accountsScheduleWeekdays")
        self.weekdays_edit.setPlaceholderText(_tr("留空每天；1–7 逗号分隔", "Empty daily; 1–7 separated"))
        form.addRow(_tr("执行星期", "Weekdays"), self.weekdays_edit)
        hint = Label(
            _tr(
                "首次保存只记录起始时间，之后到期才轮换；保存后自动登录任务按最新设置检查。",
                "The first save only arms the schedule; rotation runs once due. Auto Login picks up changes.",
            ),
            "secondary", self.schedule_card, word_wrap=True,
        )
        form.addRow(hint)
        layout.addLayout(form)
        row.addWidget(self.schedule_card, 1)

    # -- state ---------------------------------------------------------------
    def _load(self) -> None:
        try:
            state = self.book.load()
        except Exception as error:  # noqa: BLE001 - a broken book must not crash the page
            logger.warning(f"accounts page: could not load the book: {error}")
            self._entries = []
            self._enabled = False
            self._server = ServerProfile()
            self._schedule = RotationSchedule()
            self._sync_settings_widgets()
            self._set_status(_tr(
                "无法读取账号文件，当前没有可用账号。",
                "The accounts file could not be read; no account is in use.",
            ))
            self._fill_table()
            return
        self._entries = list(state.entries)
        self._enabled = state.enabled
        self._server = state.server
        self._schedule = state.schedule
        self.enable_box.blockSignals(True)
        self.enable_box.setChecked(state.enabled)
        self.enable_box.blockSignals(False)
        self._sync_settings_widgets()
        if state.warning == "corrupt":
            self._set_status(_tr(
                "账号文件已损坏，原文件已备份；当前没有可用账号。",
                "The accounts file was corrupt; the original was backed up and no account is in use.",
            ))
        elif state.warning == "invalid":
            self._set_status(_tr(
                "账号文件内容无效，当前没有可用账号。",
                "The accounts file was invalid; no account is in use.",
            ))
        elif state.warning == "unreadable":
            self._set_status(_tr(
                "无法读取账号文件，当前没有可用账号。",
                "The accounts file could not be read; no account is in use.",
            ))
        else:
            self._set_status("")
        self._fill_table()

    def _sync_settings_widgets(self) -> None:
        server = self._server
        index = self.channel_combo.findData(server.channel)
        self.channel_combo.setCurrentIndex(max(index, 0))
        self.server_name_edit.setText(server.server)
        self.bound_uid_edit.setText(server.bound_uid)
        self.timezone_edit.setText(format_timezone_offset(server.timezone_offset) or "")
        self.daily_reset_edit.setText(format_clock_minutes(server.daily_reset))
        day_index = self.weekly_weekday_combo.findData(server.weekly_weekday)
        self.weekly_weekday_combo.setCurrentIndex(max(day_index, 0))
        schedule = self._schedule
        mode_index = self.schedule_mode_combo.findData(schedule.mode)
        self.schedule_mode_combo.setCurrentIndex(max(mode_index, 0))
        self.interval_spin.setValue(schedule.interval_minutes)
        self.daily_time_edit.setText(format_clock_minutes(schedule.daily_time))
        self.weekdays_edit.setText(format_weekdays_list(schedule.weekdays))

    def _fill_table(self) -> None:
        self.table.setRowCount(len(self._entries))
        for row, entry in enumerate(self._entries):
            values = (
                entry.label, entry.phone, entry.uid, entry.profile,
                _channel_label(entry.channel), entry.server,
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                self.table.setItem(row, column, item)

    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def _selected(self) -> int:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        return rows[0].row() if rows else -1

    def _on_enabled(self, checked: bool) -> None:
        self._enabled = bool(checked)
        if checked and not self._entries:
            self._set_status(_tr(
                "先添加至少一个账号再启用轮换。",
                "Add at least one account before enabling rotation.",
            ))

    def _ask_channel(self, current: str) -> tuple[str, bool]:
        from PySide6.QtWidgets import QInputDialog

        labels = [_channel_label(channel) for channel in CHANNEL_CHOICES]
        index = CHANNEL_CHOICES.index(current) if current in CHANNEL_CHOICES else 0
        label, ok = QInputDialog.getItem(
            self.content, _tr("游戏通道", "Game channel"), _tr("通道", "Channel"),
            labels, index, False,
        )
        if not ok:
            return current, False
        return CHANNEL_CHOICES[labels.index(label)], True

    def _on_add(self) -> None:
        from PySide6.QtWidgets import QInputDialog

        label, ok = QInputDialog.getText(self.content, _tr("账号名称", "Account name"), _tr("名称", "Name"))
        if not ok or not label.strip():
            return
        prefix, ok = QInputDialog.getText(
            self.content, _tr("手机号前 3 位", "First 3 digits"), _tr("前 3 位", "First 3"),
        )
        if not ok:
            return
        suffix, ok = QInputDialog.getText(
            self.content, _tr("手机号后 4 位", "Last 4 digits"), _tr("后 4 位", "Last 4"),
        )
        if not ok:
            return
        uid, ok = QInputDialog.getText(
            self.content,
            _tr("UID（只保存脱敏值）", "UID (stored masked)"),
            _tr("UID", "UID"),
        )
        if not ok:
            return
        channel, ok = self._ask_channel(CHANNEL_AUTO)
        if not ok:
            return
        server, ok = QInputDialog.getText(
            self.content, _tr("区服名称", "Server name"), _tr("区服", "Server"),
        )
        if not ok:
            return
        try:
            entry = accounts.normalize_entry({
                "label": label, "phone_prefix": prefix, "phone_suffix": suffix,
                "uid": uid, "channel": channel, "server": server,
            })
            self._entries = list(accounts.validate_entries([*self._entries, entry]))
        except accounts.AccountError as error:
            self._set_status(str(error))
            return
        self._fill_table()
        self._set_status(_tr("已添加，点击“保存”写入。", "Added; click Save to store it."))

    def _on_edit(self) -> None:
        from PySide6.QtWidgets import QInputDialog

        row = self._selected()
        if row < 0:
            self._set_status(_tr("先选择一个账号。", "Select an account first."))
            return
        entry = self._entries[row]
        profile, ok = QInputDialog.getItem(
            self.content, _tr("方案", "Profile"), _tr("方案", "Profile"),
            list(accounts.PROFILE_CHOICES),
            list(accounts.PROFILE_CHOICES).index(entry.profile), False,
        )
        if not ok:
            return
        channel, ok = self._ask_channel(entry.channel)
        if not ok:
            return
        server, ok = QInputDialog.getText(
            self.content, _tr("区服名称", "Server name"), _tr("区服", "Server"), text=entry.server,
        )
        if not ok:
            return
        try:
            self._entries[row] = accounts.normalize_entry(
                entry.with_metadata(profile, channel=channel, server=server)
            )
        except accounts.AccountError as error:
            self._set_status(str(error))
            return
        self._fill_table()
        self._set_status(_tr("已修改，点击“保存”写入。", "Changed; click Save to store it."))

    def _on_remove(self) -> None:
        row = self._selected()
        if row < 0:
            self._set_status(_tr("先选择一个账号。", "Select an account first."))
            return
        del self._entries[row]
        self._fill_table()
        self._set_status(_tr("已删除，点击“保存”写入。", "Removed; click Save to store it."))

    def _move(self, delta: int) -> None:
        row = self._selected()
        target = row + delta
        if row < 0 or not 0 <= target < len(self._entries):
            return
        self._entries[row], self._entries[target] = self._entries[target], self._entries[row]
        self._fill_table()
        self.table.selectRow(target)

    def _collect_server(self) -> ServerProfile:
        bound = self.bound_uid_edit.text().strip()
        if bound:
            try:
                bound = accounts.mask_uid(bound)
            except accounts.AccountError as error:
                raise GameServerError(str(error)) from error
        return ServerProfile(
            channel=self.channel_combo.currentData(),
            server=self.server_name_edit.text(),
            timezone_offset=self.timezone_edit.text() or None,
            daily_reset=self.daily_reset_edit.text() or format_clock_minutes(240),
            weekly_weekday=int(self.weekly_weekday_combo.currentData()),
            bound_uid=bound,
        )

    def _collect_schedule(self) -> RotationSchedule:
        try:
            weekdays = parse_weekdays_list(self.weekdays_edit.text())
        except GameServerError as error:
            raise ScheduleError(str(error)) from error
        return RotationSchedule(
            mode=self.schedule_mode_combo.currentData(),
            interval_minutes=int(self.interval_spin.value()),
            daily_time=self.daily_time_edit.text() or "04:30",
            weekdays=weekdays,
        )

    def _on_save(self) -> None:
        try:
            server = self._collect_server()
            schedule = self._collect_schedule()
            self.book.save(
                self._entries, enabled=self._enabled,
                rotation=[entry.label for entry in self._entries],
                server=server, schedule=schedule,
            )
        except (accounts.AccountError, GameServerError, ScheduleError) as error:
            self._set_status(str(error))
            return
        except Exception as error:  # noqa: BLE001 - a failed write must stay visible
            self._set_status(_tr(f"保存失败：{error}", f"Could not save: {error}", f"儲存失敗：{error}"))
            return
        self._server = server
        self._schedule = schedule
        self._set_status(_tr("已保存。", "Saved."))

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        self._load()
