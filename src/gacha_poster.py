"""Render the gacha summary and pool cards to a local PNG.

The poster is painted with QPainter onto an offscreen QImage.  It never draws
the account UID, local file paths, login data or any other private identifier;
its only inputs are aggregate statistics and public pull results.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
)

from src.gacha_visuals import pool_type_label

TITLE_ZH = "抽卡分析"
TITLE_EN = "Gacha Analysis"
WIDTH = 1080
PADDING = 44
GAP = 18
CARD_MIN_HEIGHT = 190


class GachaImageError(RuntimeError):
    pass


def _tr(zh: str, en: str, zh_tw: str | None = None) -> str:
    try:
        from src.ui_text import tr

        return tr(zh, en, zh_tw)
    except Exception:
        return zh


def _palette(dark: bool) -> dict[str, str]:
    if dark:
        return {
            "bg": "#181521", "bg_bottom": "#211A31", "surface": "#262033",
            "surface_alt": "#2E2740", "border": "#473C5E", "ink": "#F7EEDF",
            "muted": "#9F91AC", "violet": "#B8A8FF", "violet_soft": "#342B52",
            "gold": "#E9B965", "gold_soft": "#3B3045",
        }
    return {
        "bg": "#F3EAD8", "bg_bottom": "#EADDC7", "surface": "#FFFBF3",
        "surface_alt": "#FCF4E6", "border": "#DCCDB6", "ink": "#30283E",
        "muted": "#635855", "violet": "#5946B2", "violet_soft": "#EEE8F8",
        "gold": "#85561A", "gold_soft": "#F6E8C8",
    }


def _font(pixels: int, weight: int = 400) -> QFont:
    font = QFont()
    font.setFamilies(["Microsoft YaHei UI", "Segoe UI", "PingFang SC", "Noto Sans CJK SC", "sans-serif"])
    font.setPixelSize(max(8, int(pixels)))
    font.setWeight(QFont.Weight(weight))
    return font


def _text(painter: QPainter, rect: QRectF, text: str, pixels: int, color: str,
          weight: int = 400, align=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
          elide: bool = True) -> None:
    font = _font(pixels, weight)
    painter.setFont(font)
    metrics = QFontMetricsF(font)
    shown = metrics.elidedText(text, Qt.TextElideMode.ElideRight, max(1.0, rect.width())) if elide else text
    painter.setPen(QColor(color))
    painter.drawText(rect, int(align), shown)


def _number(value) -> str:
    if value is None:
        return "—"
    return f"{float(value):.2f}"


def _pity(pool: dict) -> str:
    status = pool.get("status")
    if status == "empty":
        return _tr("暂无记录", "No records")
    if status == "invalid":
        return _tr("记录异常", "Invalid records")
    hard = pool.get("hard_pity")
    current = int(pool.get("current_pity") or 0)
    prefix = "≥" if status == "lower_bound" else ""
    if status == "debut_limit":
        return _tr("已满 {n} 抽", "{n}-pull limit").format(n=hard or current)
    if hard:
        return f"{prefix}{current} / {hard}"
    return f"{prefix}{current}"


def _overview_cells(summary: dict) -> list[tuple[str, str]]:
    cells = [
        (_tr("总抽数", "Total pulls"), str(int(summary.get("total_pulls") or 0))),
        (_tr("五星", "5★"), str(int(summary.get("five_stars") or 0))),
        (_tr("四星", "4★"), str(int(summary.get("four_stars") or 0))),
        (_tr("平均五星", "Avg 5★"), _number(summary.get("average_five_stars"))),
        (_tr("平均UP", "Avg UP"), _number(summary.get("average_up_five_stars"))),
        (
            _tr("限定UP率", "Limited UP rate"),
            "—" if summary.get("limited_up_rate") is None else f"{float(summary['limited_up_rate']):.1%}",
        ),
    ]
    return cells


def _pool_events(summary: dict, pool_id: str) -> list[dict]:
    return [
        event for event in (summary.get("five_star_events") or [])
        if str(event.get("pool_id")) == str(pool_id)
    ]


def _layout_pools(summary: dict, partial: dict | None) -> list[dict]:
    pools = list(summary.get("pools") or [])
    cards = []
    for pool in pools:
        events = _pool_events(summary, str(pool.get("pool_id") or ""))
        partial_gap = (partial or {}).get(str(pool.get("pool_id") or ""))
        lines = min(6, len(events))
        cards.append({
            "pool": pool,
            "events": events,
            "partial": bool(partial_gap),
            "partial_gap": partial_gap or {},
            "height": CARD_MIN_HEIGHT + lines * 24,
        })
    return cards


def render_summary_image(summary: dict, *, dark: bool = False, partial: dict | None = None) -> QImage:
    """Return an offscreen QImage with overview statistics and every pool card.

    ``summary`` is the plain dictionary returned by
    :func:`src.gacha_analysis.summarise`.  No UID, file path or account value
    is accepted or painted.
    """
    palette = _palette(bool(dark))
    cards = _layout_pools(summary, partial)
    columns = 2
    rows = max(1, (len(cards) + columns - 1) // columns)
    row_heights = []
    for row_index in range(rows):
        left = cards[row_index * columns] if row_index * columns < len(cards) else None
        right = cards[row_index * columns + 1] if row_index * columns + 1 < len(cards) else None
        row_heights.append(max(left["height"] if left else 0, right["height"] if right else 0, 120))
    header_height = 124
    overview_height = 112
    footer_height = 58
    height = PADDING + header_height + 16 + overview_height + 26 + sum(row_heights) + GAP * max(0, rows - 1) + footer_height + PADDING
    image = QImage(int(WIDTH), int(height), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(QColor(palette["bg"]))
    painter = QPainter(image)
    painter.setRenderHints(
        QPainter.RenderHint.Antialiasing
        | QPainter.RenderHint.TextAntialiasing
        | QPainter.RenderHint.SmoothPixmapTransform
    )
    background = QLinearGradient(QPointF(0, 0), QPointF(WIDTH * 0.45, height))
    background.setColorAt(0.0, QColor(palette["bg"]))
    background.setColorAt(1.0, QColor(palette["bg_bottom"]))
    painter.fillRect(QRectF(0, 0, WIDTH, height), background)

    # Header: title and a privacy note (never the UID or path).
    y = PADDING + 8
    _text(painter, QRectF(PADDING, y, WIDTH - PADDING * 2, 44),
          _tr(TITLE_ZH, TITLE_EN), 32, palette["ink"], 700)
    y += 48
    _text(painter, QRectF(PADDING, y, WIDTH - PADDING * 2, 24),
          _tr("本地抽卡记录汇总 · 不含 UID 与本机路径", "Local gacha summary · no UID or local paths"),
          14, palette["muted"])

    # Overview tiles.
    y += 48
    cells = _overview_cells(summary)
    tile_gap = 10
    tile_width = (WIDTH - PADDING * 2 - tile_gap * (len(cells) - 1)) / max(1, len(cells))
    for index, (caption, value) in enumerate(cells):
        rect = QRectF(PADDING + index * (tile_width + tile_gap), y, tile_width, overview_height - 12)
        path = QPainterPath()
        path.addRoundedRect(rect, 16, 16)
        painter.fillPath(path, QColor(palette["surface"]))
        painter.setPen(QPen(QColor(palette["border"]), 1))
        painter.drawPath(path)
        _text(painter, QRectF(rect.x() + 12, rect.y() + 14, rect.width() - 24, 34),
              value, 22, palette["violet"], 700)
        _text(painter, QRectF(rect.x() + 12, rect.y() + 52, rect.width() - 24, 24),
              caption, 12, palette["muted"])

    # Pool cards.
    y = PADDING + header_height + 16 + overview_height + 26
    card_gap = GAP
    card_width = (WIDTH - PADDING * 2 - card_gap) / 2
    if not cards:
        rect = QRectF(PADDING, y, WIDTH - PADDING * 2, 100)
        path = QPainterPath()
        path.addRoundedRect(rect, 18, 18)
        painter.fillPath(path, QColor(palette["surface"]))
        painter.setPen(QPen(QColor(palette["border"]), 1))
        painter.drawPath(path)
        _text(painter, rect.adjusted(20, 0, -20, 0),
              _tr("还没有抽卡记录", "No pull records yet"), 16, palette["muted"],
              align=Qt.AlignmentFlag.AlignCenter)
    for row_index in range(rows):
        row_height = row_heights[row_index]
        for column in range(columns):
            card_index = row_index * columns + column
            if card_index >= len(cards):
                continue
            card = cards[card_index]
            pool = card["pool"]
            rect = QRectF(PADDING + column * (card_width + card_gap), y, card_width, row_height)
            path = QPainterPath()
            path.addRoundedRect(rect, 18, 18)
            painter.fillPath(path, QColor(palette["surface"]))
            painter.setPen(QPen(QColor(palette["border"]), 1))
            painter.drawPath(path)

            title = str(pool.get("pool_name") or "")
            _text(painter, QRectF(rect.x() + 16, rect.y() + 12, rect.width() - 120, 30),
                  title, 19, palette["ink"], 700)
            type_label = pool_type_label(str(pool.get("pool_id") or ""))
            if type_label:
                badge = QRectF(rect.right() - 106, rect.y() + 15, 90, 24)
                badge_path = QPainterPath()
                badge_path.addRoundedRect(badge, 12, 12)
                painter.fillPath(badge_path, QColor(palette["violet_soft"]))
                _text(painter, badge, type_label, 11, palette["violet"], 600,
                      align=Qt.AlignmentFlag.AlignCenter)

            summary_line = _tr("{pulls} 抽 · {five} 个五星", "{pulls} pulls · {five} 5★").format(
                pulls=int(pool.get("pulls") or 0), five=int(pool.get("five_stars") or 0))
            if pool.get("average_five_stars") is not None:
                summary_line += " · " + _tr("平均 {avg} 抽", "avg {avg}").format(
                    avg=_number(pool.get("average_five_stars")))
            if card["partial"]:
                summary_line += " · " + _tr("没读全", "Incomplete")
            _text(painter, QRectF(rect.x() + 16, rect.y() + 46, rect.width() - 32, 22),
                  summary_line, 13, palette["muted"])

            pity_color = palette["gold"] if pool.get("status") == "ok" else palette["muted"]
            _text(painter, QRectF(rect.x() + 16, rect.y() + 72, rect.width() - 32, 22),
                  _tr("当前垫抽：{value}", "Pity: {value}").format(value=_pity(pool)),
                  13, pity_color, 600)
            if card["partial"]:
                gap = card["partial_gap"]
                reason = str(gap.get("reason") or "").strip()
                where = _tr("没读全", "Incomplete")
                if gap.get("page"):
                    where += _tr("（停在第 {page} 页）", " (stopped on page {page})").format(
                        page=int(gap.get("page") or 0))
                if reason:
                    where += f" · {reason}"
                _text(painter, QRectF(rect.x() + 16, rect.y() + 96, rect.width() - 32, 20),
                      where, 11, palette["muted"])

            event_top = rect.y() + (118 if card["partial"] else 100)
            events = card["events"]
            if not events:
                _text(painter, QRectF(rect.x() + 16, event_top, rect.width() - 32, 24),
                      _tr("暂无五星记录", "No 5★ yet"), 12, palette["muted"])
            for index, event in enumerate(events[:6]):
                line_y = event_top + index * 24
                name = str(event.get("name") or "")
                up = bool(event.get("is_up")) if event.get("limited") else False
                time_text = str(event.get("time") or "")[:10]
                pity = event.get("five_pity")
                parts = [name]
                if up:
                    parts.append("UP")
                if pity:
                    parts.append(_tr("{n} 抽", "{n} pulls").format(n=int(pity)))
                if time_text:
                    parts.append(time_text)
                _text(painter, QRectF(rect.x() + 16, line_y, rect.width() - 32, 22),
                      " · ".join(parts), 12,
                      palette["gold"] if up else palette["ink"], 600 if up else 400)
            if len(events) > 6:
                _text(painter, QRectF(rect.x() + 16, event_top + 6 * 24, rect.width() - 32, 20),
                      _tr("另有 {n} 个五星", "+{n} more 5★").format(n=len(events) - 6),
                      11, palette["muted"])
        y += row_height + card_gap

    footer_y = height - PADDING - footer_height + 18
    _text(painter, QRectF(PADDING, footer_y, WIDTH - PADDING * 2, 24),
          "ok-spa · " + _tr("抽卡分析", "Gacha Analysis"), 12, palette["muted"],
          align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    painter.end()
    return image


def save_summary_image(
    summary: dict,
    target: Path | str,
    *,
    dark: bool = False,
    partial: dict | None = None,
) -> Path:
    """Save the rendered poster as a PNG file and return its path."""
    path = Path(target)
    if not path.parent.exists():
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise GachaImageError("图片保存失败：目录不可写。") from exc
    image = render_summary_image(summary, dark=dark, partial=partial)
    if not image.save(str(path), "PNG"):
        raise GachaImageError("图片保存失败：请检查目标文件夹与写入权限。")
    if path.stat().st_size <= 0:
        raise GachaImageError("图片保存失败：文件为空。")
    return path


__all__ = [
    "GachaImageError",
    "render_summary_image",
    "save_summary_image",
]
