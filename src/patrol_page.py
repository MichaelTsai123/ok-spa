"""Gather Routes page: record, inspect, share and replay passive patrol routes.

The page only manages local JSON routes and the AutoGatherRouteTask config.
All game input is sent by the foreground task; recording itself only observes
W/A/S/D.  There is no recording save hotkey (F10 is the global pause hotkey);
recording ends through the page/task stop control.
"""
from __future__ import annotations

from pathlib import Path

from ok import og
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QFileDialog, QHBoxLayout, QHeaderView, QLineEdit,
    QSizePolicy, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ok.ui.qt.kit import Button, Card, Label
from ok.ui.qt.tasks.tasks_page import start_task, stop_task
from ok.ui.qt.widget.CustomTab import CustomTab

from src.patrol.routes import (
    RouteError,
    clean_name,
    clean_start,
    default_route_folder,
    delete_route,
    export_route_text,
    import_route,
    load_route,
    route_exists,
    scan_routes,
)
from src.patrol.settings import (
    MAX_ROUNDS,
    MAX_START_SEGMENT,
    MIN_ROUNDS,
    MODE_PLAYBACK,
    MODE_RECORD,
    validate_setting,
)
from src.task_icons import task_icon
from src.ui_dialogs import confirm_dialog as _confirm_dialog
from src.ui_text import tr as _tr

_COLUMNS = (
    ("use", "使用", "Use"),
    ("name", "路线名称", "Route"),
    ("duration", "时长", "Duration"),
    ("segments", "分段", "Segments"),
    ("start", "起点备注", "Start note"),
    ("last", "上次完成", "Last completed"),
)


def _format_duration(milliseconds):
    return f"{int(milliseconds) / 1000.0:.1f}s"


class PatrolRoutesPage(CustomTab):
    """A small custom tab for route storage, recording and playback settings."""

    icon = task_icon("gather_route")
    add_after_default_tabs = True

    @property
    def name(self):
        return _tr("采集路线", "Gather Routes")

    def __init__(self, *args, folder=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._folder_override = Path(folder) if folder is not None else None
        self._task = None
        self._summaries = {}
        self._syncing = False
        self._build_ui()
        self._load_task_values()
        self.refresh_routes()

    # -- layout --------------------------------------------------------------
    def _build_ui(self):
        self.content = QWidget(self.view)
        self.content.setObjectName("patrolContent")
        self.content.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding,
        )
        self.vBoxLayout.addWidget(self.content, 1)
        root = QVBoxLayout(self.content)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        root.addWidget(Label(
            _tr("采集路线（实验）", "Gather Routes (Experimental)"), "title", self.content,
        ))
        intro = Label(
            _tr(
                "路线只记录方向与时长，不做小地图定位、镜头朝向或地标纠正（本地没有经过真机复验的 16:9 小地图标定），"
                "属于实验性的按时长回放：每条路线请从录制起点开始。录制为被动只读，只观察你的 W/A/S/D 按键，"
                "不会移动角色或发送按键；请从本页或任务停止按钮结束录制，F10 是全局暂停热键，不用于保存。"
                "回放遇敌时仅在开启「遭遇时自动战斗」后交给现有共享自动战斗，打完保守停止而不续走；"
                "不会按 F 开箱/采集（仅走路经过拾取），不会主动找怪，也不修改游戏设置。"
                "导出与分享只包含方向、时长、分段和可选起点备注，不包含位置图、截图、路径或本地完成时间。",
                "Routes store only directions and durations, with no minimap position, camera-yaw or "
                "landmark correction (this repository has no native 16:9 minimap calibration verified "
                "for route correction); playback is experimental and duration-based, so start each route "
                "at its recorded starting point. Recording is passive and read-only: it observes your "
                "W/A/S/D presses and never moves the player or sends keys; end recording from this page "
                "or the task stop control. F10 is the global pause hotkey and never saves a recording. "
                "Playback hands an encounter to the existing shared automatic combat only when Fight "
                "When Attacked is enabled, then stops conservatively instead of resuming the route. It "
                "never presses F to open boxes or collect loot (walk-over pickups only), never seeks "
                "enemies and never changes game settings. Exports and shares contain only directions, "
                "durations, segments and the optional start note, never position images, screenshots, "
                "paths, credentials or local completion timestamps.",
            ),
            "secondary", self.content, word_wrap=True,
        )
        intro.setObjectName("patrolIntro")
        intro.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        root.addWidget(intro)

        # Route list card
        self.list_card = Card(self.content)
        self.list_card.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding,
        )
        card_layout = QVBoxLayout(self.list_card)
        card_layout.setContentsMargins(16, 12, 16, 12)
        card_layout.setSpacing(8)
        route_bar = QHBoxLayout()
        route_bar.setSpacing(8)
        self.refresh_button = Button(
            _tr("刷新", "Refresh"), variant="subtle", size="small", parent=self.list_card,
        )
        self.refresh_button.setObjectName("patrolRefresh")
        self.refresh_button.clicked.connect(self._on_refresh)
        self.delete_button = Button(
            _tr("删除所选", "Delete selected"), variant="subtle", size="small",
            parent=self.list_card,
        )
        self.delete_button.setObjectName("patrolDelete")
        self.delete_button.clicked.connect(self._on_delete)
        self.export_button = Button(
            _tr("导出所选路线", "Export selected"), variant="subtle", size="small",
            parent=self.list_card,
        )
        self.export_button.setObjectName("patrolExport")
        self.export_button.clicked.connect(self._on_export)
        self.import_button = Button(
            _tr("导入路线", "Import route"), variant="subtle", size="small",
            parent=self.list_card,
        )
        self.import_button.setObjectName("patrolImport")
        self.import_button.clicked.connect(self._on_import)
        for button in (
            self.refresh_button, self.delete_button, self.export_button, self.import_button,
        ):
            route_bar.addWidget(button)
        route_bar.addStretch(1)
        card_layout.addLayout(route_bar)

        self.route_table = QTableWidget(0, len(_COLUMNS), self.list_card)
        self.route_table.setObjectName("patrolRoutes")
        self.route_table.setHorizontalHeaderLabels([_tr(zh, en) for _, zh, en in _COLUMNS])
        self.route_table.verticalHeader().setVisible(False)
        self.route_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.route_table.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection
        )
        self.route_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.route_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.route_table.itemChanged.connect(self._on_route_item_changed)
        card_layout.addWidget(self.route_table, 1)
        self.routes_error_label = Label("", "secondary", self.list_card, word_wrap=True)
        self.routes_error_label.setObjectName("patrolRouteErrors")
        self.routes_error_label.setVisible(False)
        card_layout.addWidget(self.routes_error_label)
        root.addWidget(self.list_card, 1)

        # Recording/playback card
        self.action_card = Card(self.content)
        actions = QVBoxLayout(self.action_card)
        actions.setContentsMargins(16, 12, 16, 12)
        actions.setSpacing(8)

        record_row = QHBoxLayout()
        record_row.setSpacing(8)
        record_row.addWidget(Label(_tr("录制", "Record"), "body", self.action_card))
        self.record_name_edit = QLineEdit(self.action_card)
        self.record_name_edit.setObjectName("patrolRecordName")
        self.record_name_edit.setPlaceholderText(
            _tr("路线名称（留空自动按时间命名）", "Route name (empty = timestamp)")
        )
        self.record_name_edit.setMaxLength(32)
        record_row.addWidget(self.record_name_edit, 1)
        self.start_note_edit = QLineEdit(self.action_card)
        self.start_note_edit.setObjectName("patrolStartNote")
        self.start_note_edit.setPlaceholderText(
            _tr("可选起点备注，如站位与朝向", "Optional start note (position/facing)")
        )
        self.start_note_edit.setMaxLength(120)
        record_row.addWidget(self.start_note_edit, 1)
        self.record_button = Button(
            _tr("开始录制", "Start recording"), variant="primary",
            parent=self.action_card,
        )
        self.record_button.setObjectName("patrolRecord")
        self.record_button.clicked.connect(self._on_start_recording)
        record_row.addWidget(self.record_button)
        actions.addLayout(record_row)

        play_row = QHBoxLayout()
        play_row.setSpacing(8)
        play_row.addWidget(Label(_tr("回放", "Playback"), "body", self.action_card))
        play_row.addWidget(Label(_tr("轮数", "Rounds"), "secondary", self.action_card))
        self.rounds_spin = QSpinBox(self.action_card)
        self.rounds_spin.setObjectName("patrolRounds")
        self.rounds_spin.setRange(MIN_ROUNDS, MAX_ROUNDS)
        self.rounds_spin.setValue(1)
        play_row.addWidget(self.rounds_spin)
        play_row.addWidget(Label(
            _tr("起始分段（仅首条路线）", "Start segment (first route)"),
            "secondary", self.action_card,
        ))
        self.start_segment_spin = QSpinBox(self.action_card)
        self.start_segment_spin.setObjectName("patrolStartSegment")
        self.start_segment_spin.setRange(0, MAX_START_SEGMENT)
        self.start_segment_spin.setValue(0)
        self.start_segment_spin.setToolTip(_tr(
            "0 表示从路线开头开始；N 表示首轮首条路线从第 N 段开始，之后路线与轮次从头开始。",
            "0 starts at the beginning; N starts the first route of the first round at "
            "segment N; later routes and rounds start from the beginning.",
        ))
        play_row.addWidget(self.start_segment_spin)
        play_row.addStretch(1)
        self.play_button = Button(
            _tr("开始巡游", "Start patrol"), variant="primary", parent=self.action_card,
        )
        self.play_button.setObjectName("patrolPlay")
        self.play_button.clicked.connect(self._on_start_playback)
        self.stop_button = Button(
            _tr("停止任务", "Stop task"), variant="secondary", parent=self.action_card,
        )
        self.stop_button.setObjectName("patrolStop")
        self.stop_button.clicked.connect(self._on_stop)
        play_row.addWidget(self.play_button)
        play_row.addWidget(self.stop_button)
        actions.addLayout(play_row)

        self.status_label = Label("", "secondary", self.action_card, word_wrap=True)
        self.status_label.setObjectName("patrolStatus")
        self.status_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        actions.addWidget(self.status_label)
        self.info_label = Label("", "secondary", self.action_card, word_wrap=True)
        self.info_label.setObjectName("patrolInfo")
        self.info_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        actions.addWidget(self.info_label)
        root.addWidget(self.action_card)

    # -- task/folder helpers -------------------------------------------------
    def _folder(self):
        if self._folder_override is not None:
            return self._folder_override
        return default_route_folder()

    def _executor(self):
        executor = getattr(self, "executor", None)
        if executor is None:
            executor = getattr(og, "executor", None)
        return executor

    def _resolve_task(self):
        executor = self._executor()
        if executor is None:
            return self._task
        getter = getattr(executor, "get_task_by_class", None)
        if callable(getter):
            try:
                from src.tasks.AutoGatherRouteTask import AutoGatherRouteTask

                return getter(AutoGatherRouteTask)
            except Exception:
                return self._task
        for task in getattr(executor, "onetime_tasks", ()) or ():
            if type(task).__name__ == "AutoGatherRouteTask":
                return task
        return self._task if self._task is not None else None

    @staticmethod
    def _is_busy(task):
        if task is None:
            return False
        return bool(
            getattr(task, "enabled", False)
            or getattr(task, "running", False)
            or getattr(task, "paused", False)
        )

    def _set_status(self, text):
        self.status_label.setText(str(text or ""))

    def _task_config(self, task):
        config = getattr(task, "config", None)
        return config if config is not None else {}

    def _configured_routes(self, task):
        raw = self._task_config(task).get("Routes", []) if task is not None else []
        if not isinstance(raw, (list, tuple)):
            return []
        return [str(item) for item in raw if isinstance(item, str)]

    def _load_task_values(self):
        task = self._resolve_task()
        self._task = task
        if task is None:
            return
        config = self._task_config(task)
        self.record_name_edit.setText(str(config.get("Record Name", "") or ""))
        self.start_note_edit.setText(str(config.get("Start Note", "") or ""))
        try:
            self.rounds_spin.setValue(int(config.get("Rounds", 1)))
        except (TypeError, ValueError):
            self.rounds_spin.setValue(1)
        try:
            self.start_segment_spin.setValue(int(config.get("Start Segment", 0)))
        except (TypeError, ValueError):
            self.start_segment_spin.setValue(0)

    def _write_config(self, task, updates):
        config = self._task_config(task)
        for key, value in updates.items():
            config[key] = value

    def _set_editing_enabled(self, editing):
        for widget in (
            self.record_button, self.play_button, self.import_button,
            self.delete_button, self.export_button,
        ):
            widget.setEnabled(bool(editing))
        for widget in (
            self.record_name_edit, self.start_note_edit,
            self.rounds_spin, self.start_segment_spin,
        ):
            widget.setEnabled(bool(editing))
        self.route_table.setEnabled(bool(editing))

    # -- route list ----------------------------------------------------------
    def refresh_routes(self):
        task = self._resolve_task()
        if task is not self._task:
            self._task = task
            self._load_task_values()
        busy = self._is_busy(task)
        self._set_editing_enabled(not busy)
        self.stop_button.setEnabled(busy)
        self.refresh_button.setEnabled(True)
        folder = self._folder()
        summaries, errors = scan_routes(folder)
        configured = self._configured_routes(task)
        ordered = []
        seen = set()
        by_name = {item["name"]: item for item in summaries}
        for name in configured:
            if name in by_name and name.casefold() not in seen:
                ordered.append(by_name[name])
                seen.add(name.casefold())
        for item in summaries:
            if item["name"].casefold() not in seen:
                ordered.append(item)
                seen.add(item["name"].casefold())
        self._summaries = {item["name"]: item for item in ordered}
        self._syncing = True
        try:
            self.route_table.setRowCount(0)
            for row, item in enumerate(ordered):
                self.route_table.insertRow(row)
                use_item = QTableWidgetItem("")
                use_item.setFlags(
                    Qt.ItemFlag.ItemIsEnabled
                    | Qt.ItemFlag.ItemIsSelectable
                    | Qt.ItemFlag.ItemIsUserCheckable
                )
                use_item.setCheckState(
                    Qt.CheckState.Checked
                    if item["name"].casefold() in {name.casefold() for name in configured}
                    else Qt.CheckState.Unchecked
                )
                use_item.setData(Qt.ItemDataRole.UserRole, item["name"])
                self.route_table.setItem(row, 0, use_item)
                values = (
                    item["name"],
                    _format_duration(item["duration_ms"]),
                    str(item["segment_count"]),
                    item.get("start", ""),
                    item.get("last_completed", "") or "—",
                )
                for column, value in enumerate(values, start=1):
                    cell = QTableWidgetItem(value)
                    cell.setData(Qt.ItemDataRole.UserRole, item["name"])
                    if column == 4 and item.get("start"):
                        cell.setToolTip(item["start"])
                    self.route_table.setItem(row, column, cell)
            self.route_table.resizeColumnsToContents()
        finally:
            self._syncing = False
        if errors:
            self.routes_error_label.setText(
                _tr("有无法读取的路线文件（未修改）：", "Unreadable route files (left untouched): ")
                + "；".join(errors)
            )
            self.routes_error_label.setVisible(True)
        else:
            self.routes_error_label.setVisible(False)
        info = getattr(task, "info", None) if task is not None else None
        result = info.get("Task Result", "") if isinstance(info, dict) else ""
        self.info_label.setText(str(result or ""))
        configured_missing = [name for name in configured if name not in by_name]
        if configured_missing and not self.status_label.text():
            self._set_status(_tr(
                f"配置中选择的路线文件不存在：{'、'.join(configured_missing)}",
                f"Selected route files are missing: {', '.join(configured_missing)}", f"設定中選擇的路線檔案不存在：{'、'.join(configured_missing)}",
            ))

    def _ordered_names(self):
        names = []
        for row in range(self.route_table.rowCount()):
            item = self.route_table.item(row, 1)
            if item is not None:
                names.append(item.text())
        return names

    def _checked_names(self):
        names = []
        for row in range(self.route_table.rowCount()):
            use_item = self.route_table.item(row, 0)
            name_item = self.route_table.item(row, 1)
            if (
                use_item is not None and name_item is not None
                and use_item.checkState() == Qt.CheckState.Checked
            ):
                names.append(name_item.text())
        return names

    def _selected_names(self):
        rows = sorted({
            index.row()
            for index in self.route_table.selectionModel().selectedRows()
        })
        names = []
        for row in rows:
            item = self.route_table.item(row, 1)
            if item is not None:
                names.append(item.text())
        return names

    def _select_route(self, name):
        for row in range(self.route_table.rowCount()):
            item = self.route_table.item(row, 1)
            if item is not None and item.text() == name:
                self.route_table.selectRow(row)
                return True
        return False

    def _sync_checked_routes_to_task(self):
        task = self._resolve_task()
        if task is None:
            return
        names = self._checked_names()
        config = self._task_config(task)
        if list(config.get("Routes", []) or []) == names:
            return
        try:
            self._write_config(task, {"Routes": names})
        except (TypeError, ValueError) as exc:
            self._set_status(_tr(
                f"无法保存路线选择：{exc}", f"Could not save route selection: {exc}", f"無法儲存路線選擇：{exc}",
            ))

    def _on_route_item_changed(self, item):
        if self._syncing or item is None or item.column() != 0:
            return
        self._sync_checked_routes_to_task()

    def _refresh_task_route_options(self, task=None):
        task = task if task is not None else self._resolve_task()
        refresh = getattr(task, "refresh_route_options", None)
        if callable(refresh):
            try:
                refresh()
            except Exception:
                pass

    # -- button handlers -----------------------------------------------------
    def _on_refresh(self):
        self._load_task_values()
        self.refresh_routes()
        self._set_status(_tr("路线列表已刷新。", "Route list refreshed."))

    def _on_start_recording(self):
        task = self._resolve_task()
        if task is None:
            self._set_status(_tr("尚未找到采集路线任务。", "Gather Route task is not available yet."))
            return False
        if self._is_busy(task):
            self._set_status(_tr("任务正在运行，请先停止。", "The task is already running; stop it first."))
            return False
        raw_name = self.record_name_edit.text()
        raw_note = self.start_note_edit.text()
        for key, value in (("Record Name", raw_name), ("Start Note", raw_note)):
            error = validate_setting(key, value)
            if error:
                self._set_status(error)
                return False
        name = clean_name(raw_name) if raw_name.strip() else ""
        note = clean_start(raw_note)
        folder = self._folder()
        if name and route_exists(folder, name):
            self._set_status(_tr(
                f"已存在同名路线「{name}」，不会覆盖；请换名或先删除。",
                f'A route named "{name}" already exists and will not be overwritten; '
                "choose another name or delete it first.", f"已存在同名路線「{name}」，不會覆蓋；請換名或先刪除。",
            ))
            return False
        try:
            self._write_config(task, {
                "Mode": MODE_RECORD,
                "Record Name": name,
                "Start Note": note,
            })
        except (TypeError, ValueError) as exc:
            self._set_status(_tr(f"无法保存录制设置：{exc}", f"Could not save recording settings: {exc}", f"無法儲存錄製設定：{exc}"))
            return False
        try:
            start_task(task, self)
        except Exception as exc:
            self._set_status(_tr(f"无法启动任务：{exc}", f"Could not start the task: {exc}", f"無法啟動任務：{exc}"))
            return False
        self._set_status(_tr(
            "录制已开始：用 W/A/S/D 行走，从本页「停止任务」或任务停止按钮结束并保存；"
            "F10 只用于全局暂停，不会保存录制。",
            "Recording started: walk with W/A/S/D and stop from Stop task here or the "
            "task stop control to save. F10 is global pause only and never saves a recording.",
        ))
        self.refresh_routes()
        return True

    def _on_start_playback(self):
        task = self._resolve_task()
        if task is None:
            self._set_status(_tr("尚未找到采集路线任务。", "Gather Route task is not available yet."))
            return False
        if self._is_busy(task):
            self._set_status(_tr("任务正在运行，请先停止。", "The task is already running; stop it first."))
            return False
        names = self._checked_names()
        if not names:
            self._set_status(_tr(
                "请先在路线列表勾选至少一条要巡游的路线。",
                "Check at least one route in the list before starting patrol.",
            ))
            return False
        rounds = int(self.rounds_spin.value())
        start_segment = int(self.start_segment_spin.value())
        for key, value in (
            ("Routes", names), ("Rounds", rounds), ("Start Segment", start_segment),
        ):
            error = validate_setting(key, value)
            if error:
                self._set_status(error)
                return False
        first = self._summaries.get(names[0])
        if start_segment > 0 and first is not None and start_segment > first["segment_count"]:
            self._set_status(_tr(
                f"起始分段 {start_segment} 超过首条路线「{names[0]}」的 {first['segment_count']} 段。",
                f"Start Segment {start_segment} exceeds the {first['segment_count']} segment(s) "
                f'of the first route "{names[0]}".', f"起始分段 {start_segment} 超過首條路線「{names[0]}」的 {first['segment_count']} 段。",
            ))
            return False
        try:
            self._write_config(task, {
                "Mode": MODE_PLAYBACK,
                "Routes": list(names),
                "Rounds": rounds,
                "Start Segment": start_segment,
            })
        except (TypeError, ValueError) as exc:
            self._set_status(_tr(f"无法保存回放设置：{exc}", f"Could not save playback settings: {exc}", f"無法儲存回放設定：{exc}"))
            return False
        try:
            start_task(task, self)
        except Exception as exc:
            self._set_status(_tr(f"无法启动任务：{exc}", f"Could not start the task: {exc}", f"無法啟動任務：{exc}"))
            return False
        self._set_status(_tr(
            f"已开始回放 {len(names)} 条路线，共 {rounds} 轮；请保持游戏在前台且从路线起点开始。",
            f"Started patrolling {len(names)} route(s) for {rounds} round(s); keep the game "
            "in the foreground and start at the route's starting point.", f"已開始回放 {len(names)} 條路線，共 {rounds} 輪；請保持遊戲在前景且從路線起點開始。",
        ))
        self.refresh_routes()
        return True

    def _on_stop(self):
        task = self._resolve_task()
        if task is None or not self._is_busy(task):
            self._set_status(_tr("没有正在运行的任务。", "No task is running."))
            self.refresh_routes()
            return False
        try:
            stop_task(task)
        except Exception as exc:
            self._set_status(_tr(f"停止任务失败：{exc}", f"Could not stop the task: {exc}", f"停止任務失敗：{exc}"))
            return False
        self._set_status(_tr("已发送停止请求。", "Stop requested."))
        self.refresh_routes()
        return True

    def _on_delete(self):
        task = self._resolve_task()
        if self._is_busy(task):
            self._set_status(_tr("任务正在运行，不能删除路线。", "Routes cannot be deleted while the task is running."))
            return False
        names = self._selected_names()
        if not names:
            self._set_status(_tr("请先在列表中选中要删除的路线。", "Select the route(s) to delete first."))
            return False
        if not _confirm_dialog(
            self,
            _tr("删除路线", "Delete routes"),
            _tr(
                f"确定删除选中的 {len(names)} 条本地路线吗？此操作不可撤销。",
                f"Delete the {len(names)} selected local route(s)? This cannot be undone.", f"確定刪除選中的 {len(names)} 條本地路線嗎？此操作不可撤銷。",
            ),
            _tr("删除", "Delete"),
        ):
            return False
        deleted = []
        errors = []
        for name in names:
            try:
                if delete_route(self._folder(), name):
                    deleted.append(name)
            except (RouteError, OSError) as exc:
                errors.append(f"{name}: {exc}")
        if task is not None and deleted:
            configured = self._configured_routes(task)
            remaining = [name for name in configured if name not in set(deleted)]
            if remaining != configured:
                try:
                    self._write_config(task, {"Routes": remaining})
                except (TypeError, ValueError) as exc:
                    errors.append(str(exc))
        self._refresh_task_route_options(task)
        self._load_task_values()
        self.refresh_routes()
        if errors:
            self._set_status(_tr(
                f"已删除 {len(deleted)} 条路线，但有错误：{'；'.join(errors)}",
                f"Deleted {len(deleted)} route(s), but some errors occurred: {'; '.join(errors)}", f"已刪除 {len(deleted)} 條路線，但有錯誤：{'；'.join(errors)}",
            ))
        else:
            self._set_status(_tr(
                f"已删除 {len(deleted)} 条路线。", f"Deleted {len(deleted)} route(s).", f"已刪除 {len(deleted)} 條路線。",
            ))
        return not errors

    def export_route_file(self, path, name):
        path = Path(path)
        try:
            text = export_route_text(load_route(self._folder(), name))
            path.write_text(text, encoding="utf-8")
        except (RouteError, OSError) as exc:
            self._set_status(_tr(f"导出失败：{exc}", f"Export failed: {exc}", f"匯出失敗：{exc}"))
            return False
        self._set_status(_tr(
            f"已导出路线「{name}」到 {path}（仅含方向、时长、分段和起点备注）。",
            f'Exported "{name}" to {path} (directions, durations, segments and start note only).', f"已匯出路線「{name}」到 {path}（僅含方向、時長、分段和起點備註）。",
        ))
        return True

    def _on_export(self):
        names = self._selected_names()
        if len(names) != 1:
            self._set_status(_tr(
                "请只选中一条路线再导出。", "Select exactly one route to export.",
            ))
            return False
        name = names[0]
        path, _selected = QFileDialog.getSaveFileName(
            self,
            _tr("导出路线", "Export route"),
            f"{name}.route.json",
            "JSON (*.json)",
        )
        if not path:
            return False
        return self.export_route_file(path, name)

    def import_route_file(self, path):
        path = Path(path)
        try:
            payload = path.read_bytes()
            document = import_route(self._folder(), payload)
        except (RouteError, OSError) as exc:
            self._set_status(_tr(f"导入失败：{exc}", f"Import failed: {exc}", f"匯入失敗：{exc}"))
            return None
        task = self._resolve_task()
        self._refresh_task_route_options(task)
        self._load_task_values()
        self.refresh_routes()
        self._select_route(document["name"])
        self._set_status(_tr(
            f"已导入路线「{document['name']}」。", f'Imported route "{document["name"]}".', f"已匯入路線「{document['name']}」。",
        ))
        return document["name"]

    def _on_import(self):
        path, _selected = QFileDialog.getOpenFileName(
            self,
            _tr("导入路线", "Import route"),
            "",
            "JSON (*.json)",
        )
        if not path:
            return None
        return self.import_route_file(path)


__all__ = ["PatrolRoutesPage"]
