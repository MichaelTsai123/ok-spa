"""Workshop axis data works: validation, read-only preview and save-as.

N3b only carries ``kind=axis`` ``schema=1`` data works.  A data work contains
text for one battle axis; it is never a plugin and nothing here installs or
executes it.  Incoming text is validated with the local Axis model, shown as a
read-only preview, and on explicit confirmation saved as a new entry through
``src.axis.model.Store``.  An existing axis that happens to share the name is
never overwritten, the active ("正在使用") choice is never changed, and no game
input is sent.
"""

from __future__ import annotations

from dataclasses import replace

from src.axis import model
from src.ui_text import tr as _tr

KIND = "axis"
SCHEMA = 1
# Protocol caps for an axis data work (N3b plan / upstream protocol notes).
MAX_TEXT = 8000
MAX_LINES = 120
MAX_STEPS = 200
MAX_NAME = 40
MAX_MEMBER = 16
# The local Axis model is stricter for names; keep using its limit as well.
_NAME_LIMIT = min(MAX_NAME, model.NAME_LIMIT)


def _fail(message: str) -> ValueError:
    return ValueError(message)


def read(payload) -> model.Axis:
    """Validate an axis data payload and return a usable (non-draft) Axis.

    ``payload`` is the ``data`` object of a kind=axis schema=1 work and must be
    exactly ``{"text": "<axis text>"}``.  Any problem raises ``ValueError`` with
    a short Chinese explanation; nothing is created or modified on failure.
    """
    if not isinstance(payload, dict) or set(payload) != {"text"}:
        raise _fail(_tr(
            "战斗轴数据格式不对：只能有一项文字。",
            "Invalid axis data: it must contain only the 'text' item."))
    text = payload["text"]
    if not isinstance(text, str) or not text.strip():
        raise _fail(_tr("战斗轴内容是空的。", "The axis text is empty."))
    if len(text) > MAX_TEXT:
        raise _fail(_tr(
            "战斗轴内容太长（最多 8000 字）。",
            "The axis text is too long (8000 characters max)."))
    lines = text.split("\n")
    if len(lines) > MAX_LINES:
        raise _fail(_tr(
            "战斗轴行数太多（最多 120 行）。",
            "The axis text has too many lines (120 max)."))
    for line in lines:
        if not line.isprintable():
            raise _fail(_tr(
                "战斗轴含有不可见的控制字符。",
                "The axis text contains control characters."))
    try:
        axis = model.parse(text, draft=False)
    except model.AxisError as error:
        detail = "；".join(error.problems[:3])
        raise _fail(_tr("这条轴不能用：", "This axis is not usable: ") + detail) from None
    name = " ".join(axis.name.split())
    if len(name) > _NAME_LIMIT:
        raise _fail(_tr(
            "战斗轴名称太长（最多 30 字）。",
            "The axis name is too long (30 characters max)."))
    problem = model.name_problem(name)
    if problem:
        raise _fail(_tr("战斗轴名称不对：", "Invalid axis name: ") + problem)
    if len(axis.steps) > MAX_STEPS:
        raise _fail(_tr(
            "战斗轴步骤太多（最多 200 步）。",
            "The axis has too many steps (200 max)."))
    for member in axis.team:
        if isinstance(member, str) and len(member) > MAX_MEMBER:
            raise _fail(_tr(
                "战斗轴里的角色名太长（最多 16 字）。",
                "A character name in the axis is too long (16 characters max)."))
    cleaned = replace(axis, name=name)
    problems = model.structure_problems(cleaned) or model.check(cleaned)
    if problems:
        detail = "；".join(problems[:3])
        raise _fail(_tr("这条轴不能用：", "This axis is not usable: ") + detail)
    return cleaned


def _team_line(axis: model.Axis) -> str:
    slots = []
    for index, member in enumerate(axis.team, 1):
        if not member or member == model.EMPTY:
            slots.append(_tr(f"{index}号位空位", f"slot {index}: empty", f"{index}號位空位"))
        else:
            slots.append(_tr(f"{index}号位 {member}", f"slot {index}: {member}", f"{index}號位 {member}"))
    return "  ".join(slots) if slots else _tr("（未填）", "(none)")


def preview(payload) -> str:
    """Return the read-only preview text of an axis data payload.

    Raises ``ValueError`` when the payload is not a complete, usable axis.
    """
    axis = read(payload)
    lines = [
        _tr(f"战斗轴「{axis.name}」", f"Axis '{axis.name}'", f"戰鬥軸「{axis.name}」"),
        _tr("队伍：", "Team: ") + _team_line(axis),
    ]
    for title_zh, title_en, steps in (
        ("启动（只打一遍）", "Opening (once)", axis.opening),
        ("循环（之后反复执行）", "Loop (repeats)", axis.loop),
    ):
        lines.append("")
        lines.append(_tr(f"【{title_zh}】共 {len(steps)} 步", f"[{title_en}] {len(steps)} steps", f"【{_tr(title_zh, title_en)}】共 {len(steps)} 步"))
        for index, step in enumerate(steps, 1):
            text = f"{index}. {model.how(step, axis.team)}"
            marks = []
            if step.optional:
                marks.append(_tr("没亮就跳过", "skip if not lit"))
            if step.joined:
                marks.append(_tr("紧跟上一步", "follows the previous step"))
            if marks:
                text += _tr("（", " (") + _tr("，", ", ").join(marks) + _tr("）", ")")
            lines.append(text)
    lines += [
        "",
        _tr(
            "只读预览：不会开始战斗、不会发送键鼠，也不会改动已有的轴。",
            "Read-only preview: no battle starts, no input is sent and existing axes are not changed."),
    ]
    return "\n".join(lines)


def save(payload, *, store=None) -> str:
    """Validate and save the axis as a new entry; return the saved name.

    The name is chosen with ``Store.free`` so an existing axis is never
    overwritten.  The active axis (``Store.using``) is left untouched.  Saving
    only writes the new ``.axis`` file through the public Axis store.
    """
    axis = read(payload)
    target = model.Store() if store is None else store
    if not isinstance(target, model.Store):
        raise TypeError(_tr("轴存储类型无效。", "Invalid axis store."))
    name = target.free(axis.name)
    return target.save(replace(axis, name=name))
