"""打轴页：在左侧常驻页里管理本机的轴，编辑队伍与步骤，导入导出文字。

页面只读写 ``configs/axes`` 下的数据与剪贴板，不启动任务、不发送任何游戏输入。
页面上的改动先经过 :mod:`src.axis.model` 的结构校验再落盘；校验不通过的草稿
仍可保存继续编辑，但会明确标出「还不能用」，运行时不会拿它来提示。
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QCompleter, QDoubleSpinBox, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QVBoxLayout,
    QWidget,
)

from ok.ui.qt.kit import Button, Card, ComboBox, Label, confirm
from ok.ui.qt.widget.CustomTab import CustomTab

from src.ui_text import tr as _tr

from . import advice, model, roster
from .model import EMPTY, KINDS, AxisError, Step
from .overlay import avatar

SECTIONS = (('opening', '启动', 'Opening'), ('loop', '循环', 'Loop'))
SAMPLE = advice.SAMPLE
BLANK = '新的轴'


class TeamNameEdit(QLineEdit):
    """队伍输入框：单击或空框获得焦点时展开整份角色预设，输入后按关键词筛选。"""

    def _show_all_roles(self):
        completer = self.completer()
        if completer is None:
            return
        completer.setCompletionPrefix('')
        completer.complete()

    def _deferred_show_all(self):
        # 等这次鼠标/焦点事件处理完再弹，否则弹窗会被随后的点击动作关掉。
        QTimer.singleShot(0, self._show_all_roles)

    def mousePressEvent(self, event):  # noqa: N802 - Qt override
        super().mousePressEvent(event)
        if event.button() == Qt.MouseButton.LeftButton:
            self._deferred_show_all()

    def focusInEvent(self, event):  # noqa: N802 - Qt override
        super().focusInEvent(event)
        if event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason):
            self._deferred_show_all()

    def keyPressEvent(self, event):  # noqa: N802 - Qt override
        if event.key() == Qt.Key.Key_Down and not self.completer().popup().isVisible():
            self._show_all_roles()
            return
        super().keyPressEvent(event)


class AxisPage(CustomTab):
    """左侧「打轴」页：选轴、新建/复制/删除、改名、编辑队伍和步骤、导入导出。"""

    icon = str(Path(__file__).resolve().with_name('axis.svg'))
    add_after_default_tabs = True

    @property
    def name(self):
        return _tr('打轴', 'Axis')

    def __init__(self, store=None, parent=None):
        super().__init__()
        if parent is not None:
            self.setParent(parent)
        self.store = store if store is not None else model.Store()
        self.axis = None
        self.current = ''
        self.message = ''
        self.problems = []
        self._target = 'loop'
        self._building = False
        self.tips = []
        self._build()
        self.reload()

    # ------------------------------------------------------------------ UI
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(10)

        title = QLabel(_tr('打轴', 'Axis'), self)
        font = title.font()
        font.setBold(True)
        font.setPointSize(max(12, font.pointSize() + 3))
        title.setFont(font)
        root.addWidget(title)
        intro = Label(_tr(
            '把「谁上场、依次按什么、按多久」写成一套轴。这里只保存、编辑和导入导出；'
            '进入战斗后提示条只告诉你怎么按，手动模式下不会替你发任何按键。',
            'Save who fights, which keys to press in order and for how long. This page only '
            'stores, edits, imports and exports axes. In combat the strip only shows what to '
            'press; manual mode never sends keys for you.'), role='body', word_wrap=True, parent=self)
        root.addWidget(intro)

        head = Card(self)
        hl = QVBoxLayout(head)
        hl.setContentsMargins(12, 10, 12, 10)
        hl.setSpacing(8)
        row = QHBoxLayout()
        row.addWidget(QLabel(_tr('正在用的轴', 'Active axis'), head))
        self.pick = ComboBox(parent=head)
        self.pick.setMinimumWidth(180)
        self.pick.currentIndexChanged.connect(self._pick_changed)
        row.addWidget(self.pick, 1)
        self.open_button = Button(_tr('打开', 'Open'), parent=head,
                                  hint=_tr('打开选中的轴来编辑', 'Open the selected axis for editing'))
        self.open_button.clicked.connect(lambda *_: self.open(self.pick.currentText()))
        row.addWidget(self.open_button)
        self.new_button = Button(_tr('新建', 'New'), parent=head,
                                 hint=_tr('新建一套空白轴', 'Create a blank axis'))
        self.new_button.clicked.connect(lambda *_: self.create())
        row.addWidget(self.new_button)
        self.copy_button = Button(_tr('复制一份', 'Duplicate'), parent=head,
                                  hint=_tr('按当前轴复制成新的一套，不覆盖原轴', 'Copy the current axis under a new name'))
        self.copy_button.clicked.connect(lambda *_: self.duplicate())
        row.addWidget(self.copy_button)
        self.import_button = Button(_tr('从剪贴板导入', 'Import'), parent=head,
                                    hint=_tr('读取剪贴板里的轴文字，校验通过后存为新轴', 'Read axis text from the clipboard and save it as a new axis'))
        self.import_button.clicked.connect(lambda *_: self.import_text())
        row.addWidget(self.import_button)
        self.export_button = Button(_tr('导出到剪贴板', 'Export'), parent=head,
                                    hint=_tr('把这套轴写成文字复制到剪贴板', 'Copy this axis as text to the clipboard'))
        self.export_button.clicked.connect(lambda *_: self.export_text())
        row.addWidget(self.export_button)
        self.delete_button = Button(_tr('删除', 'Delete'), parent=head, variant='danger',
                                    hint=_tr('删除前会先问一次', 'Always asks before deleting'))
        self.delete_button.clicked.connect(lambda *_: self.delete_current())
        row.addWidget(self.delete_button)
        hl.addLayout(row)
        self.notice_label = Label('', role='body', word_wrap=True, parent=head)
        hl.addWidget(self.notice_label)
        root.addWidget(head)

        self.empty_label = Label('', role='body', word_wrap=True, parent=self)
        root.addWidget(self.empty_label)
        self.empty_actions = QWidget(self)
        empty_row = QHBoxLayout(self.empty_actions)
        empty_row.setContentsMargins(0, 0, 0, 0)
        self.sample_button = Button(
            _tr('放一套示例', 'Use sample'), parent=self.empty_actions,
            hint=_tr('放进一套可直接修改的灰姑娘队示例轴',
                     'Create an editable Cinderella sample axis'))
        self.sample_button.clicked.connect(lambda *_: self.create_sample())
        empty_row.addWidget(self.sample_button)
        empty_row.addStretch(1)
        root.addWidget(self.empty_actions)

        self.editor = QWidget(self)
        el = QVBoxLayout(self.editor)
        el.setContentsMargins(0, 0, 0, 0)
        el.setSpacing(8)

        form = QGridLayout()
        form.addWidget(QLabel(_tr('名称', 'Name'), self.editor), 0, 0)
        self.title_edit = QLineEdit(self.editor)
        self.title_edit.setMaxLength(model.NAME_LIMIT)
        self.title_edit.setPlaceholderText(_tr('给这套轴起个名字', 'Name this axis'))
        self.title_edit.editingFinished.connect(self._title_edited)
        form.addWidget(self.title_edit, 0, 1, 1, 3)
        form.addWidget(QLabel(_tr('队伍 1～4 号位', 'Team slots 1-4'), self.editor), 1, 0)
        self.team_edits = []
        self.team_avatars = []
        known_names = [info['name'] for info in roster.ROLES.values()]
        for i in range(model.TEAM_LIMIT):
            edit = TeamNameEdit(self.editor)
            edit.setMaxLength(model.TEAM_NAME_LIMIT)
            edit.setPlaceholderText(_tr(f'{i + 1} 号位（空）', f'Slot {i + 1} (empty)', f"{i + 1} 號位（空）"))
            completer = QCompleter(known_names, edit)
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            edit.setCompleter(completer)
            edit.editingFinished.connect(self._team_edited)
            self.team_edits.append(edit)
            form.addWidget(edit, 1, 1 + i)
            face = QLabel(self.editor)
            face.setAlignment(Qt.AlignmentFlag.AlignCenter)
            face.setFixedSize(32, 32)
            self.team_avatars.append(face)
            form.addWidget(face, 2, 1 + i)
        el.addLayout(form)
        suggest_row = QHBoxLayout()
        self.suggest_button = Button(
            _tr('按这队排一套参考轴', 'Suggest reference axis'), parent=self.editor,
            hint=_tr('按角色常见打法自动排好启动和循环，替换现有步骤前会先确认',
                     'Fill opening and loop from common patterns; asks before replacing existing steps'))
        self.suggest_button.clicked.connect(lambda *_: self.suggest())
        suggest_row.addWidget(self.suggest_button)
        suggest_row.addStretch(1)
        el.addLayout(suggest_row)

        self.status_label = Label('', role='body', word_wrap=True, parent=self.editor)
        el.addWidget(self.status_label)
        self.tips_label = Label('', role='body', word_wrap=True, parent=self.editor)
        el.addWidget(self.tips_label)

        tools = Card(self.editor)
        tl = QHBoxLayout(tools)
        tl.setContentsMargins(10, 8, 10, 8)
        tl.setSpacing(6)
        tl.addWidget(QLabel(_tr('加到', 'Add to'), tools))
        self.section_combo = ComboBox(parent=tools)
        self.section_combo.addItem(_tr('循环', 'Loop'), 'loop')
        self.section_combo.addItem(_tr('启动', 'Opening'), 'opening')
        grand = self.section_combo.findData(self._target)
        if grand >= 0:
            self.section_combo.setCurrentIndex(grand)
        self.section_combo.currentIndexChanged.connect(self._section_changed)
        tl.addWidget(self.section_combo)
        self.kind_combo = ComboBox(parent=tools)
        for kind, info in KINDS.items():
            label = info.name + (f'（{info.label}）' if info.label else '')
            self.kind_combo.addItem(label, kind)
        self.kind_combo.currentIndexChanged.connect(self._sync_add_controls)
        tl.addWidget(self.kind_combo)
        self.slot_combo = ComboBox(parent=tools)
        for i in range(1, model.TEAM_LIMIT + 1):
            self.slot_combo.addItem(_tr(f'{i} 号位', f'Slot {i}', f"{i} 號位"), i)
        tl.addWidget(self.slot_combo)
        self.seconds_box = QDoubleSpinBox(tools)
        self.seconds_box.setDecimals(1)
        self.seconds_box.setSingleStep(0.5)
        self.seconds_box.setMinimum(0.0)
        self.seconds_box.setMaximum(90.0)
        tl.addWidget(self.seconds_box)
        self.optional_box = QCheckBox(_tr('没亮就跳过', 'Skip if dark'), tools)
        tl.addWidget(self.optional_box)
        self.joined_box = QCheckBox(_tr('合轴', 'Joined'), tools)
        self.joined_box.setToolTip(_tr('紧跟上一步按，不等它放完', 'Press right after the previous step'))
        tl.addWidget(self.joined_box)
        self.add_button = Button(_tr('添加步骤', 'Add step'), parent=tools,
                                 hint=_tr('把选好的动作加到启动或循环末尾', 'Append the chosen action to the opening or loop'))
        self.add_button.clicked.connect(lambda *_: self._add_from_controls())
        tl.addWidget(self.add_button)
        tl.addStretch(1)
        el.addWidget(tools)

        lists = QHBoxLayout()
        self.lists = {}
        self.list_labels = {}
        for key, zh, en in SECTIONS:
            box = QVBoxLayout()
            self.list_labels[key] = QLabel(_tr(zh, en), self.editor)
            box.addWidget(self.list_labels[key])
            widget = QListWidget(self.editor)
            widget.setMinimumHeight(150)
            widget.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
            widget.currentRowChanged.connect(lambda row, k=key: self._row_selected(k, row))
            self.lists[key] = widget
            box.addWidget(widget)
            lists.addLayout(box, 1)
        el.addLayout(lists)

        steps_row = QHBoxLayout()
        self.up_button = Button(_tr('上移', 'Move up'), parent=self.editor)
        self.up_button.clicked.connect(lambda *_: self._move_selected(-1))
        steps_row.addWidget(self.up_button)
        self.down_button = Button(_tr('下移', 'Move down'), parent=self.editor)
        self.down_button.clicked.connect(lambda *_: self._move_selected(1))
        steps_row.addWidget(self.down_button)
        self.join_button = Button(_tr('切换合轴', 'Toggle joined'), parent=self.editor)
        self.join_button.clicked.connect(lambda *_: self._join_selected())
        steps_row.addWidget(self.join_button)
        self.optional_button = Button(_tr('切换没亮就跳过', 'Toggle skip-if-dark'), parent=self.editor)
        self.optional_button.clicked.connect(lambda *_: self._optional_selected())
        steps_row.addWidget(self.optional_button)
        self.remove_button = Button(_tr('删除这一步', 'Remove step'), parent=self.editor, variant='danger')
        self.remove_button.clicked.connect(lambda *_: self._remove_selected())
        steps_row.addWidget(self.remove_button)
        steps_row.addStretch(1)
        el.addLayout(steps_row)

        self.script_panel = QWidget(self.editor)
        sp = QVBoxLayout(self.script_panel)
        sp.setContentsMargins(0, 0, 0, 0)
        sp.setSpacing(6)
        self.script_title = QLabel(_tr('脚本（DSL）', 'Script (DSL)'), self.script_panel)
        sp.addWidget(self.script_title)
        self.script_edit = QPlainTextEdit(self.script_panel)
        self.script_edit.setPlaceholderText(_tr(
            '例如：E, if_(full, Q, attack(2)), until(empty, E)\n'
            '条件/循环/资源槽/切人/移动指令只在这里编辑；脚本轴只支持自动打轴。',
            'For example: E, if_(full, Q, attack(2)), until(empty, E)\n'
            'Conditions, loops, resource bars, switches and movement live here; '
            'script axes are for Axis Auto only.'))
        self.script_edit.setMinimumHeight(120)
        sp.addWidget(self.script_edit)
        self.script_save_button = Button(
            _tr('保存脚本', 'Save script'), parent=self.script_panel,
            hint=_tr('校验通过后保存脚本，失败不会改动现有轴',
                     'Validate and save the script; failure keeps the current axis'))
        self.script_save_button.clicked.connect(lambda *_: self.save_script())
        sp.addWidget(self.script_save_button)
        self.script_panel.setVisible(False)
        el.addWidget(self.script_panel)
        root.addWidget(self.editor)
        root.addStretch(1)
        self._sync_add_controls()

    # ------------------------------------------------------------- helpers
    def _say(self, text):
        self.message = text
        self.notice_label.setText(text)

    def _flash(self, text):
        self._say(text)

    def _fill_pick(self, names, current):
        self.pick.blockSignals(True)
        try:
            self.pick.clear()
            for name in names:
                self.pick.addItem(name)
            index = self.pick.findText(current)
            self.pick.setCurrentIndex(index if index >= 0 else (0 if names else -1))
        finally:
            self.pick.blockSignals(False)

    def _show_editor(self, shown):
        self.editor.setVisible(bool(shown))
        self.empty_label.setVisible(not shown)
        self.empty_actions.setVisible(not shown)
        self.open_button.setEnabled(bool(shown))
        self.copy_button.setEnabled(bool(shown))
        self.export_button.setEnabled(bool(shown))
        self.delete_button.setEnabled(bool(shown))

    def _section_changed(self, *_):
        data = self.section_combo.currentData()
        if data in ('opening', 'loop'):
            self._target = data

    def _row_selected(self, section, row):
        if self._building or row < 0:
            return
        self._target = section
        index = self.section_combo.findData(section)
        if index >= 0:
            self.section_combo.blockSignals(True)
            self.section_combo.setCurrentIndex(index)
            self.section_combo.blockSignals(False)
        other = 'loop' if section == 'opening' else 'opening'
        widget = self.lists[other]
        if widget.currentRow() >= 0:
            widget.blockSignals(True)
            widget.setCurrentRow(-1)
            widget.blockSignals(False)

    def _sync_add_controls(self, *_):
        kind = self.kind_combo.currentData()
        info = KINDS.get(kind)
        if info is None:
            return
        is_switch = kind == 'switch'
        self.slot_combo.setEnabled(is_switch)
        self.optional_box.setEnabled(bool(info.lit))
        self.optional_box.setChecked(bool(info.lit) and self.optional_box.isChecked())
        timed = bool(info.seconds)
        self.seconds_box.setEnabled(timed and not is_switch)
        if timed and not is_switch:
            self.seconds_box.setMaximum(float(info.longest or info.seconds))
            self.seconds_box.setValue(float(info.seconds))
        else:
            self.seconds_box.setValue(0.0)

    def _selected(self):
        widget = self.lists.get(self._target)
        if widget is None:
            return None, None
        row = widget.currentRow()
        return (self._target, row) if row is not None and row >= 0 else (self._target, None)

    # ----------------------------------------------------------- validation
    def _refresh_state(self):
        axis = self.axis
        if axis is None:
            self.problems = []
            self.tips = []
            self.status_label.setText('')
            self.tips_label.setText('')
            return
        self.problems = list(model.check(axis))
        if self.problems:
            self.status_label.setText(_tr('还不能用：', 'Not ready: ') + '；'.join(self.problems))
        else:
            self.status_label.setText(_tr('已保存，这套轴可以用。', 'Saved. This axis is ready.'))
        self.tips = list(advice.tips(axis))
        self.tips_label.setText(('\n'.join('· ' + tip for tip in self.tips)) if self.tips else '')

    def _fill_form(self):
        axis = self.axis
        if axis is None:
            return
        self._building = True
        try:
            self.title_edit.setText(axis.name)
            for i, edit in enumerate(self.team_edits):
                name = axis.team[i] if i < len(axis.team) else ''
                edit.setText('' if name == EMPTY else name)
            self._refresh_team_avatars()
            for key, _zh, _en in SECTIONS:
                widget = self.lists[key]
                widget.blockSignals(True)
                widget.clear()
                for n, step in enumerate(getattr(axis, key), 1):
                    prefix = '+' if step.joined else ''
                    text = f'{n}. {prefix}{model.describe(step, axis.team)}'
                    if step.optional:
                        text += _tr('（没亮就跳过）', ' (skip if dark)')
                    item = QListWidgetItem(text)
                    if step.kind == 'switch':
                        name = axis.team[step.slot - 1] if 0 < step.slot <= len(axis.team) else ''
                        picture = avatar(name) if name else None
                        if picture is not None:
                            item.setIcon(QIcon(picture.scaled(
                                26, 26, Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation)))
                    widget.addItem(item)
                widget.blockSignals(False)
            is_script = bool(getattr(axis, 'is_script', False))
            self.script_panel.setVisible(is_script)
            if is_script:
                self.script_edit.setPlainText(axis.script)
            self.add_button.setEnabled(not is_script)
            self.join_button.setEnabled(not is_script)
            self.optional_button.setEnabled(not is_script)
            self.remove_button.setEnabled(not is_script)
            self.suggest_button.setEnabled(not is_script)
        finally:
            self._building = False

    def _refresh_team_avatars(self):
        axis = self.axis
        for i, label in enumerate(self.team_avatars):
            name = axis.team[i] if axis is not None and i < len(axis.team) else ''
            name = '' if name == EMPTY else (name or '')
            picture = avatar(name) if name else None
            label.clear()
            if picture is not None:
                label.setPixmap(picture.scaled(
                    30, 30, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation))
            else:
                label.setText(name[:1] if name else '')
            label.setToolTip(name)

    def _apply(self, new_axis, select=None):
        """Save a structural-valid draft; on failure keep the previous data intact."""
        if new_axis is None:
            return False
        try:
            saved = self.store.save(new_axis)
        except AxisError as error:
            self._flash(_tr('没有保存：', 'Not saved: ') + '；'.join(error.problems))
            self._fill_form()
            self._refresh_state()
            return False
        except OSError as error:
            self._flash(_tr('没有保存：写入轴文件失败（', 'Not saved: writing the axis file failed (') + type(error).__name__ + '）')
            self._fill_form()
            self._refresh_state()
            return False
        self.axis = new_axis
        self.current = saved
        self._fill_pick(self.store.names(), saved)
        self._fill_form()
        if select is not None:
            section, row = select
            index = self.section_combo.findData(section)
            if index >= 0:
                self.section_combo.setCurrentIndex(index)
            if 0 <= row < self.lists[section].count():
                self.lists[section].setCurrentRow(row)
        self._refresh_state()
        return True

    # ------------------------------------------------------------ lifecycle
    def reload(self, prefer=None):
        names = self.store.names()
        wanted = prefer or self.store.using() or (names[0] if names else '')
        if self.axis is not None and self.axis.name in names and not prefer:
            wanted = self.axis.name
        self._fill_pick(names, wanted)
        if not names:
            self.axis = None
            self.current = ''
            self._show_editor(False)
            self.empty_label.setText(_tr(
                '还没有轴。点「新建」从空白开始，或把写好的轴文字复制后点「从剪贴板导入」。',
                'No axes yet. Click New to start blank, or copy axis text and click Import.'))
            self._refresh_state()
            self._say('')
            return False
        return self.open(wanted)

    def open(self, name=None):
        name = name if name is not None else self.pick.currentText()
        if not name:
            return False
        try:
            axis = self.store.load(name, draft=True)
        except (AxisError, OSError, UnicodeError) as error:
            self.axis = None
            self.current = ''
            self._show_editor(False)
            detail = '；'.join(error.problems) if isinstance(error, AxisError) else type(error).__name__
            self.empty_label.setText(_tr('打不开这套轴：', 'Cannot open this axis: ') + f'「{name}」{detail}')
            self._refresh_state()
            self._say('')
            return False
        self.axis = axis
        self.current = name
        try:
            self.store.use(name)
        except (AxisError, OSError, UnicodeError) as error:
            self._flash(_tr('没能记住正在用的轴：', 'Could not remember the active axis: ') + type(error).__name__)
        self._fill_pick(self.store.names(), name)
        self._show_editor(True)
        self._fill_form()
        self._refresh_state()
        self._say('')
        return True

    def _pick_changed(self, *_):
        if self._building:
            return
        self.open(self.pick.currentText())

    # -------------------------------------------------------------- actions
    def create(self, source=None):
        base = source.name if source is not None else BLANK
        try:
            free = self.store.free(base)
        except AxisError as error:
            self._flash(_tr('没有新建：', 'Not created: ') + '；'.join(error.problems))
            return False
        new_axis = replace(source, name=free) if source is not None else model.Axis(name=free)
        try:
            saved = self.store.save(new_axis)
            self.store.use(saved)
        except (AxisError, OSError, UnicodeError) as error:
            detail = '；'.join(error.problems) if isinstance(error, AxisError) else type(error).__name__
            self._flash(_tr('没有新建：', 'Not created: ') + detail)
            return False
        self.axis = None
        self._fill_pick(self.store.names(), saved)
        self.current = saved
        self.axis = replace(new_axis, name=saved)
        self._show_editor(True)
        self._fill_form()
        self._refresh_state()
        self._say(_tr(f'已新建「{saved}」。填好队伍和循环步骤后就能用。', f'Created "{saved}". Fill in the team and loop to make it usable.', f"已新建「{saved}」。填好隊伍和循環步驟後就能用。"))
        return True

    def create_sample(self):
        try:
            source = model.parse(advice.SAMPLE)
        except AxisError as error:
            self._flash(_tr('示例没有载入：', 'Sample not loaded: ') + '；'.join(error.problems))
            return False
        if not self.create(source):
            return False
        self._say(_tr(f'已放好示例「{self.current}」，可以照着队伍和自己的习惯改。',
                      f'Placed sample "{self.current}"; adjust it for your team.', f"已放好範例「{self.current}」，可以照著隊伍和自己的習慣改。"))
        return True

    def suggest(self, ask=True):
        if self.axis is None:
            return False
        if self.axis.is_script:
            self._flash(_tr('脚本轴不能直接换成参考轴；请先新建或复制一套普通轴。',
                            'A script axis cannot be replaced by the reference axis; create a new plain axis first.'))
            return False
        try:
            loop = advice.suggest(self.axis.team)
        except AxisError as error:
            self._flash(_tr('没有排轴：', 'Not suggested: ') + '；'.join(error.problems))
            return False
        except (TypeError, ValueError) as error:
            self._flash(_tr('没有排轴：', 'Not suggested: ') + type(error).__name__)
            return False
        if self.axis.steps and ask and not confirm(
                self, _tr('用参考轴换掉现有步骤？', 'Replace current steps with the reference axis?'),
                _tr('启动和循环里已经编的步骤都会换掉；想留着先点「复制一份」。',
                    'Existing opening and loop steps will be replaced; duplicate the axis first to keep them.')):
            return False
        if not self._apply(replace(self.axis, opening=(), loop=loop), select=('loop', 0)):
            return False
        self._say(_tr('已按队伍排好参考轴，这是常见打法的起点，可以继续改。',
                      'Reference axis filled for this team; treat it as a starting point and adjust it.'))
        return True

    def duplicate(self):
        if self.axis is None:
            return False
        base = self.axis.name + _tr(' 副本', ' copy')
        return self.create(replace(self.axis, name=base))

    def delete_current(self, ask=True):
        if self.axis is None or not self.current:
            return False
        name = self.current
        if ask and not confirm(self, _tr('删除轴', 'Delete axis'),
                               _tr(f'确定删除「{name}」吗？删除后不能恢复。', f'Delete "{name}"? This cannot be undone.', f"確定刪除「{name}」嗎？刪除後不能恢復。")):
            return False
        try:
            self.store.delete(name)
        except OSError as error:
            self._flash(_tr('没有删除：', 'Not deleted: ') + type(error).__name__)
            return False
        self.axis = None
        self.current = ''
        self.reload()
        self._say(_tr(f'已删除「{name}」。', f'Deleted "{name}".', f"已刪除「{name}」。"))
        return True

    def rename(self, value=None):
        if self.axis is None:
            return False
        text = self.title_edit.text() if value is None else value
        if text == self.current:
            self.title_edit.setText(self.current)
            return True
        problem = model.name_problem(text)
        if problem:
            self.title_edit.setText(self.current)
            self._flash(_tr('名称没改：', 'Name not changed: ') + problem)
            return False
        try:
            free = self.store.free(text)
            renamed = replace(self.axis, name=free)
            saved = self.store.save(renamed)
            if saved != self.current:
                self.store.delete(self.current)
            self.store.use(saved)
        except (AxisError, OSError, UnicodeError) as error:
            detail = '；'.join(error.problems) if isinstance(error, AxisError) else type(error).__name__
            self.title_edit.setText(self.current)
            self._flash(_tr('名称没改：', 'Name not changed: ') + detail)
            return False
        self.axis = renamed
        self.current = saved
        self._fill_pick(self.store.names(), saved)
        self._fill_form()
        self._refresh_state()
        self._say(_tr(f'已改名为「{saved}」。', f'Renamed to "{saved}".', f"已改名為「{saved}」。"))
        return True

    def _title_edited(self):
        if self._building or self.axis is None:
            return
        if self.title_edit.text() != self.axis.name:
            self.rename()

    def set_team(self, names):
        if self.axis is None:
            return False
        cleaned = []
        for name in list(names)[:model.TEAM_LIMIT]:
            text = '' if name is None else str(name).strip()
            cleaned.append(EMPTY if not text else text)
        while cleaned and cleaned[-1] == EMPTY:
            cleaned.pop()
        team = tuple(cleaned)
        try:
            candidate = replace(self.axis, team=team)
            problems = [p for p in model.structure_problems(candidate) if '号位' in p]
        except (TypeError, ValueError) as error:
            problems = [type(error).__name__]
            candidate = None
        if problems:
            self._fill_form()
            self._refresh_state()
            self._flash(_tr('队伍没改：', 'Team not changed: ') + '；'.join(problems))
            return False
        if not self._apply(candidate):
            return False
        self._say(_tr('队伍已保存。', 'Team saved.'))
        return True

    def _team_edited(self):
        if self._building or self.axis is None:
            return
        names = [edit.text() for edit in self.team_edits]
        current = list(self.axis.team) + [EMPTY] * (model.TEAM_LIMIT - len(self.axis.team))
        current = ['' if n == EMPTY else n for n in current]
        if names == current:
            return
        self.set_team(names)

    def save_script(self, text=None):
        if self.axis is None:
            return False
        value = (self.script_edit.toPlainText() if text is None else text).strip()
        if not value:
            self._flash(_tr('脚本没保存：循环脚本不能为空。', 'Script not saved: the loop script cannot be empty.'))
            return False
        if not self._apply(replace(self.axis, script=value)):
            return False
        self._say(_tr('脚本已保存。', 'Script saved.'))
        return True

    def _import_from(self, text):
        try:
            axis = model.parse(text)
        except AxisError as error:
            self._flash(_tr('导入失败，没有保存：', 'Import failed, nothing saved: ') + '；'.join(error.problems))
            return False
        except (TypeError, ValueError) as error:
            self._flash(_tr('导入失败，没有保存：', 'Import failed, nothing saved: ') + type(error).__name__)
            return False
        try:
            free = self.store.free(axis.name)
            stored = replace(axis, name=free)
            saved = self.store.save(stored)
            self.store.use(saved)
        except (AxisError, OSError, UnicodeError) as error:
            detail = '；'.join(error.problems) if isinstance(error, AxisError) else type(error).__name__
            self._flash(_tr('导入失败，没有保存：', 'Import failed, nothing saved: ') + detail)
            return False
        self.axis = None
        self.current = saved
        self.axis = replace(stored, name=saved)
        self._fill_pick(self.store.names(), saved)
        self._show_editor(True)
        self._fill_form()
        self._refresh_state()
        added = _tr(f'已导入为「{saved}」', f'Imported as "{saved}"', f"已匯入為「{saved}」")
        self._say(added + (_tr('（原来的名字已有轴，没有覆盖）。', ' (the original name was taken; nothing was overwritten).')
                           if free != axis.name else '。'))
        return True

    def import_text(self, text=None):
        if text is None:
            text = QApplication.clipboard().text()
        return self._import_from(text)

    def export_text(self, copy=True):
        if self.axis is None:
            self._flash(_tr('没有可导出的轴。', 'There is no axis to export.'))
            return ''
        problems = model.check(self.axis)
        if problems:
            self._flash(_tr('还不能导出：', 'Not ready to export: ') + '；'.join(problems))
            return ''
        text = model.dump(self.axis)
        if copy:
            QApplication.clipboard().setText(text)
        self._say(_tr('已把轴文字复制到剪贴板。', 'Axis text copied to the clipboard.'))
        return text

    # --------------------------------------------------------------- steps
    def _add_from_controls(self):
        kind = self.kind_combo.currentData()
        seconds = self.seconds_box.value()
        self.add_step(self.section_combo.currentData() or self._target, kind,
                      slot=self.slot_combo.currentData() or 1, seconds=seconds,
                      optional=self.optional_box.isChecked(), joined=self.joined_box.isChecked())

    def add_step(self, section, kind, *, slot=1, seconds=None, optional=False, joined=False):
        if self.axis is None or section not in ('opening', 'loop'):
            return False
        info = KINDS.get(kind)
        if info is None:
            self._flash(_tr('没有添加：不认识的动作。', 'Not added: unknown action.'))
            return False
        if kind == 'switch':
            step = Step('switch', int(slot), 0.0, False, bool(joined))
        else:
            value = info.seconds if seconds is None else float(seconds)
            if not info.longest:
                value = 0.0
            elif value <= 0:
                value = info.seconds
            step = Step(kind, 0, value, bool(optional and info.lit), bool(joined))
        steps = getattr(self.axis, section) + (step,)
        if self._apply(replace(self.axis, **{section: steps}), select=(section, len(steps) - 1)):
            self._say(_tr(f'已加到「{"启动" if section == "opening" else "循环"}」末尾。',
                          'Appended to the end of the section.', f"已加到「{'啟動' if section == 'opening' else '循環'}」末尾。"))
            return True
        return False

    def _edit_step(self, section, row, transform, note=''):
        if self.axis is None or section not in ('opening', 'loop'):
            return False
        steps = list(getattr(self.axis, section))
        if not (0 <= row < len(steps)):
            return False
        steps[row] = transform(steps[row])
        if self._apply(replace(self.axis, **{section: tuple(steps)}), select=(section, row)):
            if note:
                self._say(note)
            return True
        return False

    def remove_step(self, section, row):
        if self.axis is None or section not in ('opening', 'loop'):
            return False
        steps = list(getattr(self.axis, section))
        if not (0 <= row < len(steps)):
            return False
        del steps[row]
        target = min(row, len(steps) - 1)
        if self._apply(replace(self.axis, **{section: tuple(steps)}), select=(section, target) if target >= 0 else None):
            self._say(_tr('已删除这一步。', 'Step removed.'))
            return True
        return False

    def move_step(self, section, row, delta):
        if self.axis is None or section not in ('opening', 'loop'):
            return False
        steps = list(getattr(self.axis, section))
        target = row + int(delta)
        if not (0 <= row < len(steps)) or not (0 <= target < len(steps)):
            return False
        steps[row], steps[target] = steps[target], steps[row]
        if self._apply(replace(self.axis, **{section: tuple(steps)}), select=(section, target)):
            self._say(_tr('已调整顺序。', 'Order changed.'))
            return True
        return False

    def toggle_joined(self, section, row):
        return self._edit_step(section, row, lambda step: replace(step, joined=not step.joined))

    def set_optional(self, section, row, optional):
        def change(step):
            info = KINDS.get(step.kind)
            return replace(step, optional=bool(optional) and bool(info and info.lit))
        return self._edit_step(section, row, change)

    def set_seconds(self, section, row, seconds):
        def change(step):
            info = KINDS.get(step.kind)
            if info is None or not info.longest:
                return replace(step, seconds=0.0)
            return replace(step, seconds=max(0.1, min(float(info.longest), float(seconds))))
        return self._edit_step(section, row, change)

    def _current_selection(self):
        for key, _zh, _en in SECTIONS:
            row = self.lists[key].currentRow()
            if row >= 0:
                return key, row
        return None, None

    def _move_selected(self, delta):
        section, row = self._current_selection()
        if section is not None:
            self.move_step(section, row, delta)

    def _join_selected(self):
        section, row = self._current_selection()
        if section is not None:
            self.toggle_joined(section, row)

    def _optional_selected(self):
        section, row = self._current_selection()
        if section is not None and 0 <= row < len(getattr(self.axis, section)):
            self.set_optional(section, row, not getattr(self.axis, section)[row].optional)

    def _remove_selected(self):
        section, row = self._current_selection()
        if section is not None:
            self.remove_step(section, row)

    # -------------------------------------------------------------- events
    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        if self.store.names() != [self.pick.itemText(i) for i in range(self.pick.count())]:
            self.reload()
