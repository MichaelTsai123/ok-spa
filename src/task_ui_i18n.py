"""Chinese display text for task details, notifications and validation.

Both Simplified Chinese (zh_CN) and Traditional Chinese (zh_TW, Taiwan)
are rendered from the same patterns and tables below; the language is a
parameter, never a second copy of the rule list.

Tasks keep stable English keys and diagnostic messages for configs, reports and
tests.  ok-script's Qt views already pass those strings through its ``app``
translation context; this module supplies the project's missing catalog and
the sentences that contain runtime values.  Nothing here changes task state or
the language of a saved report.
"""

from __future__ import annotations

import contextvars
import gettext
import re
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QTranslator

from src.daily_plan import DAILY_STEPS
from src.ui_text import traditional_chinese_text
from src.ui_text import uses_simplified_chinese as _uses_simplified_chinese
from src.ui_text import uses_simplified_chinese_ui, uses_traditional_chinese_ui

_I18N_DIR = Path(__file__).resolve().parent.parent / "i18n"
_CATALOG_PATH = _I18N_DIR / "zh_CN" / "LC_MESSAGES" / "ok.mo"

# Language being rendered by the rule lambdas below.  A context variable
# keeps the render helpers language-aware without threading a parameter
# through every rule.
_RENDER_LANGUAGE = contextvars.ContextVar("task_ui_language", default="zh_CN")

# Terms used in sentences assembled by validators.  The PO catalog remains the
# first source; this is also a fallback for a source checkout without a build.
_FIELD_ZH = {
    "Auto Lock": "自动锁定",
    "Lock Button": "锁定按键",
    "Click Cooldown": "点击冷却",
    "Match Threshold": "匹配阈值",
    "OCR Threshold": "OCR 阈值",
    "Lock Threshold": "锁定阈值",
    "Combat HUD Threshold": "战斗界面阈值",
    "HUD Loss Grace": "战斗界面消失宽限",
    "Lock Session Gap": "锁定会话间隔",
    "Auto Resolve": "自动化解",
    "Resolve Left": "化解识别区域左边界",
    "Resolve Right": "化解识别区域右边界",
    "Resolve Top": "化解识别区域上边界",
    "Resolve Bottom": "化解识别区域下边界",
    "Resolve Match Threshold": "化解提示识别阈值",
    "Resolve Cooldown": "化解响应冷却",
    "Auto Dodge": "自动闪避",
    "Dodge Key": "闪避按键",
    "Dodge Key Hold": "闪避按住时长",
    "Dodge Left": "闪避识别区域左边界",
    "Dodge Right": "闪避识别区域右边界",
    "Dodge Top": "闪避识别区域上边界",
    "Dodge Bottom": "闪避识别区域下边界",
    "Dodge Match Threshold": "闪避提示识别阈值",
    "Dodge Cooldown": "闪避响应冷却",
    "Prompt Notifications": "提示响应通知",
    "Navigation Timeout (s)": "导航超时（秒）",
    "Page Timeout (s)": "每页超时（秒）",
    "Page Interval (s)": "翻页间隔（秒）",
    "Max Pages per Pool": "每个卡池最多页数",
    "Step Timeout (s)": "每步超时（秒）",
    "Loading Timeout (s)": "加载超时（秒）",
    "Press Cooldown": "按键冷却",
    "Key Hold": "按键持续时间",
    "Left": "左边界",
    "Right": "右边界",
    "Top": "上边界",
    "Bottom": "下边界",
    "Read Only (No Claim)": "只读预览（不领取）",
    "Bounty Scope": "悬赏范围",
    "Accept One Extra Column": "接受多一栏收益",
    "Claim Rewards": "领取奖励",
    "Custom Codes": "补充兑换码",
    "Fetch Online Codes": "联网获取兑换码",
    "Mode": "模式",
    "Skip Story": "跳过剧情",
}

_FIELD_TW = {
    'Auto Lock': '自動鎖定',
    'Lock Button': '鎖定按鍵',
    'Click Cooldown': '點選冷卻',
    'Match Threshold': '匹配閾值',
    'OCR Threshold': 'OCR 閾值',
    'Lock Threshold': '鎖定閾值',
    'Combat HUD Threshold': '戰鬥介面閾值',
    'HUD Loss Grace': '戰鬥介面消失寬限期',
    'Lock Session Gap': '鎖定工作階段間隔',
    'Auto Resolve': '自動化解',
    'Resolve Left': '化解辨識區域左邊界',
    'Resolve Right': '化解辨識區域右邊界',
    'Resolve Top': '化解辨識區域上邊界',
    'Resolve Bottom': '化解辨識區域下邊界',
    'Resolve Match Threshold': '化解提示辨識閾值',
    'Resolve Cooldown': '化解回應冷卻',
    'Auto Dodge': '自動閃避',
    'Dodge Key': '閃避按鍵',
    'Dodge Key Hold': '閃避按住時間',
    'Dodge Left': '閃避辨識區域左邊界',
    'Dodge Right': '閃避辨識區域右邊界',
    'Dodge Top': '閃避辨識區域上邊界',
    'Dodge Bottom': '閃避辨識區域下邊界',
    'Dodge Match Threshold': '閃避提示辨識閾值',
    'Dodge Cooldown': '閃避回應冷卻',
    'Prompt Notifications': '提示回應通知',
    'Navigation Timeout (s)': '導航逾時（秒）',
    'Page Timeout (s)': '每頁逾時（秒）',
    'Page Interval (s)': '翻頁間隔（秒）',
    'Max Pages per Pool': '每個卡池最多頁數',
    'Step Timeout (s)': '每步逾時（秒）',
    'Loading Timeout (s)': '載入逾時（秒）',
    'Press Cooldown': '按鍵冷卻',
    'Key Hold': '按鍵持續時間',
    'Left': '左邊界',
    'Right': '右邊界',
    'Top': '上邊界',
    'Bottom': '下邊界',
    'Read Only (No Claim)': '唯讀預覽（不領取）',
    'Bounty Scope': '懸賞範圍',
    'Accept One Extra Column': '接受多一欄的收益',
    'Claim Rewards': '領取獎勵',
    'Custom Codes': '補充兌換碼',
    'Fetch Online Codes': '連網取得兌換碼',
    'Mode': '模式',
    'Skip Story': '跳過劇情',
}

_PAGE_ZH = {
    "HOME": "主界面",
    "MENU": "主菜单",
    "CITY": "城市",
    "ESTATE": "地产",
    "UNKNOWN": "未知",
}

_PAGE_TW = {
    'HOME': '主介面',
    'MENU': '主選單',
    'CITY': '城市',
    'ESTATE': '地產',
    'UNKNOWN': '未知',
}

_DAILY_STATUS_ZH = {
    "completed": "已完成",
    "partial": "部分完成",
    "blocked": "已阻止",
    "failed": "失败",
}

_DAILY_STATUS_TW = {
    'completed': '已完成',
    'partial': '部分完成',
    'blocked': '已受阻',
    'failed': '失敗',
}

_OUTCOME_ZH = {
    "verified": "已核验",
    "returned": "已返回",
    "read_only": "只读预览",
    "skipped": "已跳过，未领取",
    "not_ready": "未就绪",
    "incomplete": "读数不完整",
    "blocked": "已阻止",
    "timeout": "导航超时",
    "unconfirmed": "回执未确认",
    "state_conflict": "页面状态矛盾",
    "no_button": "未找到唯一按钮",
    "aborted": "已中止",
    "error": "运行异常",
    "confirmation_failed": "操作前确认失败",
    "reader_error": "画面读取失败",
    "not_foreground": "游戏不在前台",
    "send_error": "输入调用异常",
    "stopped": "已停止",
    "return_unconfirmed": "未能确认返回主界面",
    "unknown": "未知",
}

_OUTCOME_TW = {
    'verified': '已驗證',
    'returned': '已返回',
    'read_only': '唯讀預覽',
    'skipped': '已跳過，未領取',
    'not_ready': '未就緒',
    'incomplete': '讀數不完整',
    'blocked': '已受阻',
    'timeout': '導航逾時',
    'unconfirmed': '未確認回報',
    'state_conflict': '頁面狀態不一致',
    'no_button': '找不到唯一按鈕',
    'aborted': '已中止',
    'error': '執行異常',
    'confirmation_failed': '操作前確認失敗',
    'reader_error': '畫面讀取失敗',
    'not_foreground': '遊戲不在前景',
    'send_error': '輸入呼叫發生錯誤',
    'stopped': '已停止',
    'return_unconfirmed': '無法確認已返回主介面',
    'unknown': '未知',
}

_CARD_STATUS_ZH = {
    "single_done": "单次推关完成",
    "pilot": "托管运行结束",
    "all_cleared": "全部通关",
    "character_cleared": "当前角色已通关",
    "claim_done": "领奖后停止",
    "runs_done": "已完成设定局数",
    "advice": "只看建议已结束",
    "finale": "已进入红藤之末",
}

_CARD_STATUS_TW = {
    'single_done': '單次推關完成',
    'pilot': '託管執行已結束',
    'all_cleared': '全部通關',
    'character_cleared': '目前角色已通關',
    'claim_done': '領獎後停止',
    'runs_done': '已完成設定的局數',
    'advice': '僅查看建議，已結束',
    'finale': '已進入紅藤之末',
}

_DAILY_STEP_ZH = {step.title_en: step.title_zh for step in DAILY_STEPS}
_DAILY_STEP_STATE_ZH = {
    **_DAILY_STATUS_ZH,
    "stopped": "已停止",
    "skipped": "已跳过",
    "off": "未启用",
    "pending": "待执行",
    "running": "运行中",
    "not_applicable": "不适用",
}

_DAILY_STEP_STATE_TW = {
    **_DAILY_STATUS_TW,
    'stopped': '已停止',
    'skipped': '已跳過',
    'off': '未啟用',
    'pending': '待執行',
    'running': '執行中',
    'not_applicable': '不適用',
}


@lru_cache(maxsize=8)
def _load_translation(language: str, mtime_ns: int, size: int):
    del mtime_ns, size  # cache-key components only
    path = _I18N_DIR / language / "LC_MESSAGES" / "ok.mo"
    with path.open("rb") as stream:
        return gettext.GNUTranslations(stream)


def _translation(language: str = "zh_CN"):
    path = _I18N_DIR / language / "LC_MESSAGES" / "ok.mo"
    try:
        stat = path.stat()
    except OSError:
        return None
    try:
        return _load_translation(language, stat.st_mtime_ns, stat.st_size)
    except (OSError, EOFError):
        return None


def _catalog_text(text: str, language: str | None = None) -> str:
    translation = _translation(language or _RENDER_LANGUAGE.get())
    if translation is None:
        return text
    return translation.gettext(text)


def _table(zh_table: dict, tw_table: dict, key: str, default=None):
    """Look up a status/field label in the language being rendered."""
    if _RENDER_LANGUAGE.get() == "zh_TW":
        return tw_table.get(key, zh_table.get(key, key if default is None else default))
    return zh_table.get(key, key if default is None else default)


def _field_text(text: str) -> str:
    translated = _catalog_text(text)
    if translated != text:
        return translated
    return _table(_FIELD_ZH, _FIELD_TW, text)


def _page_text(page: str) -> str:
    return _table(_PAGE_ZH, _PAGE_TW, page)


def _daily_status_text(status: str) -> str:
    return _table(_DAILY_STATUS_ZH, _DAILY_STATUS_TW, status)


def _outcome_text(outcome: str) -> str:
    return _table(_OUTCOME_ZH, _OUTCOME_TW, outcome)


def _card_status_text(status: str) -> str:
    return _table(_CARD_STATUS_ZH, _CARD_STATUS_TW, status)


# Numbers in the estate/player reports use comma-grouped integers or "?", and
# two columns are represented as e.g. "12,300 / 4,500".
_PAIR = r"[0-9?,]+(?: / [0-9?,]+)?"
_DESC = (
    r"ordinary income (?P<amount>" + _PAIR + r") "
    r"\((?P<rate>" + _PAIR + r")/min\), balance (?P<balance>" + _PAIR + r")"
)


def _estate_desc(match: re.Match) -> str:
    if _RENDER_LANGUAGE.get() == "zh_TW":
        return f"普通收益 {match['amount']}（{match['rate']}/分鐘），餘額 {match['balance']}"
    return f"普通收益 {match['amount']}（{match['rate']}/分钟），余额 {match['balance']}"


# Profile steps are keyed by the plan's task ids; their display names live in
# the catalog, so renaming a task only needs the catalog updated.
_PROFILE_STEP_EN = {
    "estate": "City Estate Income",
    "daily": "Daily Automation",
    "training": "Auto Training",
    "redvine": "Redvine Card Game",
    "coffee": "Coffee Workshop",
}


def _profile_step_text(step: str) -> str:
    return _catalog_text(_PROFILE_STEP_EN.get(step, step))


def _profile_result_text(match: re.Match) -> str:
    return f"方案 {match['profile']} · {_profile_step_text(match['step'])}"


_RULES = []


def _rule(pattern: str, render, render_tw=None):
    """Register one pattern with a Simplified and a Traditional renderer.

    ``render_tw`` defaults to the Simplified renderer for rules whose output
    is already language-neutral once the field/status tables above have
    supplied Traditional labels.
    """
    _RULES.append((re.compile(pattern), render, render_tw or render))


def _format(fmt: str, fmt_tw: str | None = None):
    def render(match):
        template = fmt_tw if fmt_tw is not None and _RENDER_LANGUAGE.get() == "zh_TW" else fmt
        return template.format(**match.groupdict())

    return render


# Profiles validate their own cycle settings and their import files, so those
# sentences are assembled at runtime from a key, a task name or a range.
_rule(
    r"(?P<field>.+?) must be an integer between (?P<low>-?\d+) and (?P<high>-?\d+)\.",
    lambda m: f"{_field_text(m['field'])}必须是 {m['low']} 到 {m['high']} 之间的整数。",
    lambda m: f"{_field_text(m['field'])}必須是 {m['low']} 到 {m['high']} 之間的整數。",
)
_rule(
    r"The profile file names an unknown task: (?P<task>[^.]*)\.",
    lambda m: f"方案文件包含未知任务：{m['task']}。",
    lambda m: f"方案檔案包含未知任務：{m['task']}。",
)
_rule(
    r"The settings for (?P<task>[^.]*) have an invalid shape\.",
    lambda m: f"{m['task']} 的设置格式无效。",
    lambda m: f"{m['task']} 的設定格式無效。",
)
_rule(
    r"(?P<task>[^.:]+) carries a setting that cannot be imported: (?P<key>[^.]*)\.",
    lambda m: f"{m['task']} 包含不允许导入的设置：{m['key']}。",
    lambda m: f"{m['task']} 包含不允許匯入的設定：{m['key']}。",
)
_rule(
    r"The (?P<key>[^.]*) setting of (?P<task>[^.]*) has the wrong type or content\.",
    lambda m: f"{m['task']} 的设置 {_field_text(m['key'])}类型或内容无效。",
    lambda m: f"{m['task']} 的設定 {_field_text(m['key'])}型別或內容無效。",
)
_rule(
    r"The (?P<key>[^.]*) setting of (?P<task>[^.]*) is invalid: (?P<problem>.*)\.",
    lambda m: f"{m['task']} 的 {_field_text(m['key'])}无效：{m['problem']}。",
    lambda m: f"{m['task']} 的 {_field_text(m['key'])}無效：{m['problem']}。",
)
_rule(
    r"These imported settings were refused by the task: (?P<keys>.*)\.",
    lambda m: f"以下导入设置被任务拒绝：{m['keys']}。",
    lambda m: f"以下匯入設定被任務拒絕：{m['keys']}。",
)
_rule(
    r"The profile resource ledger cannot be read or is corrupt \((?P<error>[^)]*)\)\.",
    lambda m: f"方案资源账本无法读取或已损坏（{m['error']}）。",
    lambda m: f"方案資源帳本無法讀取或已損壞（{m['error']}）。",
)

# Config validators produce field names and ranges dynamically.  Complete
# catalog sentences take precedence, so these cover newly added or changed
# options without duplicating each static translation here.
_rule(
    r"(?P<field>.+?) must be a number between (?P<low>-?\d+(?:\.\d+)?) and "
    r"(?P<high>-?\d+(?:\.\d+)?)(?P<seconds> seconds)?\.",
    lambda m: f"{_field_text(m['field'])}必须是 {m['low']} 到 {m['high']}"
    f"{' 秒' if m['seconds'] else ' '}之间的数字。",
    lambda m: f"{_field_text(m['field'])}必須是 {m['low']} 到 {m['high']}"
    f"{' 秒' if m['seconds'] else ' '}之間的數字。",
)
_rule(
    r"(?P<field>.+?) must be between (?P<low>-?\d+(?:\.\d+)?) and "
    r"(?P<high>-?\d+(?:\.\d+)?)(?P<seconds> seconds)?\.",
    lambda m: f"{_field_text(m['field'])}必须在 {m['low']} 到 {m['high']}"
    f"{' 秒' if m['seconds'] else ' '}之间。",
    lambda m: f"{_field_text(m['field'])}必須在 {m['low']} 到 {m['high']}"
    f"{' 秒' if m['seconds'] else ' '}之間。",
)
_rule(
    r"(?P<first>.+?) must be smaller than (?P<second>.+?)\.",
    lambda m: f"{_field_text(m['first'])}必须小于{_field_text(m['second'])}。",
    lambda m: f"{_field_text(m['first'])}必須小於{_field_text(m['second'])}。",
)
_rule(
    r"(?P<field>.+?) must be true or false\.",
    lambda m: f"{_field_text(m['field'])}必须是 true 或 false。",
    lambda m: f"{_field_text(m['field'])}必須是 true 或 false。",
)
_rule(
    r"(?P<field>.+?) must be a number\.",
    lambda m: f"{_field_text(m['field'])}必须是数字。",
    lambda m: f"{_field_text(m['field'])}必須是數字。",
)
_rule(
    r"Custom Codes contains an unsupported entry \((?P<sample>[^)]*)\)\. "
    r"Use 4–32 uppercase letters or digits per code\.",
    _format(
        "补充兑换码包含不支持的条目（{sample}）。"
        "每个兑换码必须为 4–32 位大写字母或数字。"
    ),
)

# Task result/notification sentences with runtime values.
_rule(
    r"Card Game stopped after an unexpected (?P<error>[A-Za-z_][A-Za-z0-9_]*); "
    r"check the game screen before retrying\.",
    _format("红藤卡牌因意外错误 {error} 停止；请检查游戏画面后重试。"),
    _format("紅藤祕弈因意外錯誤 {error} 停止；請檢查遊戲畫面後重試。"),
)
_rule(
    r"Card Game stopped after an unexpected (?P<error>[A-Za-z_][A-Za-z0-9_]*); "
    r"check the game screen before retrying\. 请核对待核记录 (?P<id>charge-\d+)。?",
    _format("红藤卡牌因意外错误 {error} 停止；请检查游戏画面后重试。请核对待核记录 {id}。"),
    _format("紅藤祕弈因意外錯誤 {error} 停止；請檢查遊戲畫面後重試。請核對待核紀錄 {id}。"),
)
_rule(
    r"Card Game run finished \((?P<status>[^)]+)\)\.",
    lambda m: f"红藤卡牌运行结束（{_card_status_text(m['status'])}）。",
    lambda m: f"紅藤祕弈執行結束（{_card_status_text(m['status'])}）。",
)
_rule(
    r"Coffee Workshop finished, but automatic exit was not confirmed: (?P<reason>.+)",
    lambda m: f"咖啡工坊已完成，但未能确认自动退出：{m['reason']}",
    lambda m: f"咖啡工坊已完成，但未能確認自動退出：{m['reason']}",
)
_rule(
    r"Coffee Workshop stopped after (?P<error>[A-Za-z_][A-Za-z0-9_]*); "
    r"check the game screen before retrying\.",
    _format("咖啡工坊因意外错误 {error} 停止；请检查游戏画面后重试。"),
    _format("咖啡工坊因意外錯誤 {error} 停止；請檢查遊戲畫面後重試。"),
)
_rule(
    r"Coffee Workshop stopped after (?P<error>[A-Za-z_][A-Za-z0-9_]*); "
    r"check the game screen before retrying\. 请核对待核记录 (?P<id>charge-\d+)。?",
    _format("咖啡工坊因意外错误 {error} 停止；请检查游戏画面后重试。请核对待核记录 {id}。"),
    _format("咖啡工坊因意外錯誤 {error} 停止；請檢查遊戲畫面後重試。請核對待核紀錄 {id}。"),
)
_rule(
    r"Story skip confirmation button detected \(confidence (?P<confidence>\d+\.\d+)\); "
    r"clicked it to confirm skipping the story\.",
    _format("检测到剧情跳过确认按钮（置信度 {confidence}），已点击确认跳过剧情。"),
    _format("檢測到劇情跳過確認按鈕（信心值 {confidence}），已點選確認跳過劇情。"),
)
_rule(
    r"Story Skip button detected \(confidence (?P<confidence>\d+\.\d+)\); "
    r"clicked it to skip the story\.",
    _format("检测到剧情跳过按钮（置信度 {confidence}），已点击跳过剧情。"),
    _format("檢測到劇情跳過按鈕（信心值 {confidence}），已點選跳過劇情。"),
)
_rule(
    r"Story dialogue advance prompt detected \(confidence (?P<confidence>\d+\.\d+)\); "
    r"sent (?P<key>\S+) to advance the dialogue\.",
    _format("检测到剧情对话推进提示（置信度 {confidence}），已发送 {key} 推进对话。"),
    _format("檢測到劇情對話推進提示（信心值 {confidence}），已傳送 {key} 推進對話。"),
)
_rule(
    r"Story dialogue subtitle detected \(confidence (?P<confidence>\d+\.\d+)\); "
    r"sent Space to advance the dialogue\.",
    _format("检测到剧情对话字幕（置信度 {confidence}），已发送空格键推进对话。"),
    _format("檢測到劇情對話字幕（信心值 {confidence}），已傳送空格鍵推進對話。"),
)
_rule(
    r"Clue at \((?P<x>-?\d+), (?P<y>-?\d+)\) detected "
    r"\(confidence (?P<confidence>\d+\.\d+)\); clicked it to collect the clue\.",
    _format("在 ({x}, {y}) 检测到线索（置信度 {confidence}），已点击收集。"),
    _format("在 ({x}, {y}) 檢測到線索（信心值 {confidence}），已點選收集。"),
)
_rule(
    r"Login screen detected \(confidence (?P<confidence>\d+\.\d+)\); "
    r"clicked the screen to enter the game\.",
    _format("检测到登录界面（置信度 {confidence}），已点击屏幕进入游戏。"),
    _format("檢測到登入介面（信心值 {confidence}），已點選螢幕進入遊戲。"),
)
_rule(
    r"Dodge prompt icon detected; pressed (?P<key>.+) to dodge\.",
    _format("检测到闪避提示图标，已按下 {key} 闪避。"),
    _format("檢測到閃避提示圖示，已按下 {key} 閃避。"),
)
_rule(
    r"Quest follow stopped: (?P<reason>.+)\.",
    _format("跟随任务已停止：{reason}。"),
    _format("跟隨任務已停止：{reason}。"),
)
_rule(
    r"Quest follow: pressed (?P<key>\S+) for objective '(?P<objective>.*)' \((?P<label>.*)\)\.",
    _format("跟随任务：已为目标「{objective}」按下 {key}（{label}）。"),
    _format("跟隨任務：已為目標「{objective}」按下 {key}（{label}）。"),
)
_rule(
    r"Prologue assist stopped: (?P<reason>.+)\.",
    _format("开荒辅助已停止：{reason}。"),
    _format("開荒輔助已停止：{reason}。"),
)
_rule(
    r"Prologue assist: clicked tutorial button '(?P<label>.*)'\.",
    _format("开荒辅助：已点击教程按钮「{label}」。"),
    _format("開荒輔助：已點選教程按鈕「{label}」。"),
)
_rule(
    r"Prologue assist: pressed (?P<key>\S+) for (?P<kind>grapple|interact) prompt '(?P<label>.*)'\.",
    lambda m: f"开荒辅助：已按 {m['key']} 响应"
    f"{'钩索' if m['kind'] == 'grapple' else '交互'}提示「{m['label']}」。",
    lambda m: f"開荒輔助：已按 {m['key']} 響應"
    f"{'鉤索' if m['kind'] == 'grapple' else '互動'}提示「{m['label']}」。",
)

# One-click daily and the City Estate status report.  Lines are translated
# independently because a report joins many status sentences with newlines.
_rule(
    r"Daily Automation · (?P<status>[a-z_]+)",
    lambda m: f"一键日常 · {_daily_status_text(m['status'])}",
    lambda m: f"一鍵日常 · {_daily_status_text(m['status'])}",
)
_rule(
    r"Step results: (?P<items>.+)\.",
    lambda m: "步骤结果：" + "；".join(
        _daily_step_result_text(item) for item in m["items"].split("; ")
    ) + "。",
    lambda m: "步驟結果：" + "；".join(
        _daily_step_result_text(item) for item in m["items"].split("; ")
    ) + "。",
)
_rule(
    r"City Estate: (?P<outcome>[a-z_]+)\.",
    lambda m: f"城市地产：{_outcome_text(m['outcome'])}。",
    lambda m: f"地產：{_outcome_text(m['outcome'])}。",
)
_rule(
    r"City Estate · (?P<scope>.+)",
    lambda m: f"城市地产 · {m['scope'].replace('foreground game window', '前台游戏窗口')}",
    lambda m: f"地產 · {m['scope'].replace('foreground game window', '前景遊戲視窗')}",
)
_rule(
    r"'(?P<label>.+)' was not a unique target on the (?P<page>\S+) page; no click was sent\.",
    lambda m: f"在{_page_text(m['page'])}页面上无法唯一定位“{m['label']}”；未发送点击。",
    lambda m: f"在{_page_text(m['page'])}頁面上無法唯一定位「{m['label']}」；未傳送點選。",
)
_rule(
    r"The estate page showed conflicting claim labels; no click was sent\.",
    _format("地产页面显示了相互矛盾的领取标签；未发送点击。"),
    _format("地產頁面顯示了相互矛盾的領取標籤；未傳送點選。"),
)
_rule(
    r"Read-only preview: ordinary income is on cooldown (?P<clock>\d+:\d+); "
    r"(?P<desc>" + _DESC + r")\.",
    lambda m: f"只读预览：普通收益冷却中（{m['clock']}）；{_estate_desc(m)}。",
    lambda m: f"唯讀預覽：普通收益冷卻中（{m['clock']}）；{_estate_desc(m)}。",
)
_rule(
    r"Ordinary income is on cooldown (?P<clock>\d+:\d+); skipped without claiming\."
    r"(?: (?P<desc>" + _DESC + r")\.)?",
    lambda m: f"普通收益冷却中（{m['clock']}）；已跳过，未领取。"
    + (f"{_estate_desc(m)}。" if m["desc"] is not None else ""),
    lambda m: f"普通收益冷卻中（{m['clock']}）；已跳過，未領取。"
    + (f"{_estate_desc(m)}。" if m["desc"] is not None else ""),
)
_rule(
    r"Ordinary income is not ready or its income/rate reading is incomplete; no claim\."
    r"(?: (?P<desc>" + _DESC + r")\.)?",
    lambda m: "普通收益尚未就绪，或收益/速率读数不完整；未领取。"
    + (f"{_estate_desc(m)}。" if m["desc"] is not None else ""),
    lambda m: "普通收益尚未就緒，或收益/速率讀數不完整；未領取。"
    + (f"{_estate_desc(m)}。" if m["desc"] is not None else ""),
)
_rule(
    r"The pre-claim balance was incomplete; no claim\."
    r"(?: (?P<desc>" + _DESC + r")\.)?",
    lambda m: "领取前余额读数不完整；未领取。"
    + (f"{_estate_desc(m)}。" if m["desc"] is not None else ""),
    lambda m: "領取前餘額讀數不完整；未領取。"
    + (f"{_estate_desc(m)}。" if m["desc"] is not None else ""),
)
_rule(
    r"Read-only preview: ordinary income is claimable; (?P<desc>" + _DESC
    + r")\. Nothing was submitted\.",
    lambda m: f"只读预览：可领取普通收益；{_estate_desc(m)}。未提交领取。",
    lambda m: f"唯讀預覽：可領取普通收益；{_estate_desc(m)}。未提交領取。",
)
_rule(
    r"Receipt not confirmed before the timeout\. Stopped; no retry was made\.",
    _format("超时前未能确认回执。已停止，未重试。"),
    _format("逾時前未能確認領取結果。已停止，未重試。"),
)
_rule(
    r"Ordinary-income receipt was verified, but returning to the main screen was not confirmed\.",
    _format("普通收益回执已核验，但未能确认返回主界面。"),
    _format("普通收益領取結果已核驗，但未能確認返回主介面。"),
)
_rule(
    r"Could not confirm return to the main screen\.",
    _format("无法确认已返回主界面。"),
    _format("無法確認已返回主介面。"),
)
_rule(
    r"Timed out before confirming the (?P<page>\S+) page; stopped\.",
    lambda m: f"确认{_page_text(m['page'])}页面超时；已停止。",
    lambda m: f"確認{_page_text(m['page'])}頁面逾時；已停止。",
)
_rule(
    r"No readable (?P<page>\S+) page for (?P<seconds>[0-9.]+)s while waiting for loading "
    r"or a page transition\.",
    lambda m: f"等待加载或页面切换时，连续 {m['seconds']} 秒未能识别{_page_text(m['page'])}页面。",
    lambda m: f"等待載入或頁面切換時，連續 {m['seconds']} 秒未能辨識{_page_text(m['page'])}頁面。",
)
_rule(
    r"'当前可领取' was not a unique target inside its button region; no click was sent\.",
    _format("无法在「当前可领取」按钮区域内唯一定位该按钮；未发送点击。"),
    _format("無法在「目前可領取」按鈕區域內唯一定位該按鈕；未傳送點選。"),
)
_rule(
    r"Ordinary income (?P<amount>" + _PAIR + r") cleared; balance (?P<old>" + _PAIR
    + r") -> (?P<new>" + _PAIR + r"), matching the preview; cooldown (?P<clock>\d+:\d+)\.",
    _format("普通收益 {amount} 已到账；余额 {old} → {new}，与预览一致；冷却 {clock}。"),
    _format("普通收益 {amount} 已入帳；餘額 {old} → {new}，與預覽一致；冷卻 {clock}。"),
)
_rule(
    r"Ordinary income (?P<amount>" + _PAIR + r") cleared; balance (?P<old>" + _PAIR
    + r") -> (?P<new>" + _PAIR + r") \(change (?P<change>" + _PAIR
    + r")\): one column is \+1, accepted by config; cooldown (?P<clock>\d+:\d+)\.",
    _format("普通收益 {amount} 已到账；余额 {old} → {new}（变化 {change}）：其中一栏多 +1，設定接受；冷却 {clock}。"),
    _format("普通收益 {amount} 已入帳；餘額 {old} → {new}（變化 {change}）：其中一欄多 +1，設定接受；冷卻 {clock}。"),
)
_rule(
    r"Receipt differs from the preview by one extra in one column \((?P<change>" + _PAIR
    + r")\)\. It was not accepted as verified; stopped and no retry was made\.",
    _format("回执与预览相比，其中一栏多出 1（{change}）。未将其视为已核验；已停止，未重试。"),
    _format("領取結果與預覽相比，其中一欄多出 1（{change}）。未將其視為已核驗；已停止，未重試。"),
)
_rule(r"Returned to the main screen\.", _format("已返回主界面。"),
    _format("已返回主介面。"))
_rule(
    r"Receipt verified; main screen return was not confirmed\.",
    _format("回执已核验，但未能确认返回主界面。"),
    _format("領取結果已核驗，但未能確認返回主介面。"),
)
_rule(r"Main screen return was not confirmed\.", _format("未能确认返回主界面。"),
    _format("未能確認返回主介面。"))
_rule(
    r"Could not recheck the click on a fresh frame \((?P<reason>.+)\); no input was sent\.",
    _format("无法在新画面上重新核对点击（{reason}）；未发送输入。"),
    _format("無法在新畫面上重新核對點選（{reason}）；未傳送輸入。"),
)
_rule(
    r"The page changed before the action was confirmed; no input was sent\.",
    _format("确认操作前页面已变化；未发送输入。"),
    _format("確認操作前頁面已變化；未傳送輸入。"),
)
_rule(
    r"'(?P<target>.+)' was not unique on the fresh frame; no click was sent\.",
    _format("新画面上无法唯一定位“{target}”；未发送点击。"),
    _format("新畫面上無法唯一定位「{target}」；未傳送點選。"),
)
_rule(
    r"The income state changed before the claim click could be confirmed; nothing was submitted\.",
    _format("确认领取点击前收益状态已变化；未提交领取。"),
    _format("確認領取點選前收益狀態已變化；未提交領取。"),
)
_rule(
    r"The game window was not in the foreground; no input was sent\.",
    _format("游戏窗口不在前台；未发送输入。"),
    _format("遊戲視窗不在前景；未傳送輸入。"),
)
_rule(
    r"The input call raised (?P<error>[^;]+); stopped without retrying\. Check the "
    r"in-game balance before the next run\.",
    _format("输入调用抛出异常（{error}）；已停止，未重试。下次运行前请检查游戏内余额。"),
    _format("輸入呼叫丟擲異常（{error}）；已停止，未重試。下次執行前請檢查遊戲內餘額。"),
)
_rule(
    r"The task was stopped before an action could be confirmed\.",
    _format("操作确认前任务已停止。"),
    _format("操作確認前任務已停止。"),
)
_rule(
    r"City Estate ended without a result; no claim was confirmed\.",
    _format("城市地产未产生运行结果；未确认领取。"),
    _format("地產未產生執行結果；未確認領取。"),
)
_rule(
    r"The captured client area is not 16:9; this calibrated estate reader stopped without input\.",
    _format("捕获的游戏客户区不是 16:9；已校准的地产读取器已停止，未发送输入。"),
    _format("擷取的遊戲用戶端區域不是 16:9；已校準的地產讀取器已停止，未傳送輸入。"),
)
_rule(
    r"Could not read a frame cleanly; stopped without input \((?P<reason>.+)\)\.",
    _format("无法完整读取画面（{reason}）；已停止，未发送输入。"),
    _format("無法完整讀取畫面（{reason}）；已停止，未傳送輸入。"),
)
_rule(
    r"Stopped after (?P<error>[A-Za-z_][A-Za-z0-9_]*)\. No retry was made; check the "
    r"in-game balance if a claim click may already have been sent\.",
    _format("因 {error} 停止，未重试；如果领取点击可能已经发送，请检查游戏内余额。"),
    _format("因 {error} 停止，未重試；如果領取點選可能已經傳送，請檢查遊戲內餘額。"),
)


# A profile step runs as its own task; its progress and refusals name the task
# by plan key, so both halves of the sentence are rendered here.
_rule(
    r"(?P<step>[a-z]+) was not confirmed finished; paused for you to check it\.",
    lambda m: f"{_profile_step_text(m['step'])}未确认完成，已暂停，请核对后再操作。",
    lambda m: f"{_profile_step_text(m['step'])}未確認完成，已暫停，請核對後再操作。",
)
_rule(
    r"(?P<step>[a-z]+) is unavailable or already running\.",
    lambda m: f"{_profile_step_text(m['step'])}不可用或正在运行。",
    lambda m: f"{_profile_step_text(m['step'])}不可用或正在執行。",
)
_rule(r"(?P<profile>[AB]) · (?P<step>[a-z]+)", _profile_result_text)

# Daily Assistance keeps English sources so a saved report or a log file stays
# readable.  Every result sentence is fixed text without runtime values, so the
# patterns stay literal; the catalog carries the same entries for Qt views.
_rule(
    r"Start the activity claim from the world\.",
    _format("请从大世界启动活跃度补领。"),
    _format("請從大世界啟動活躍度補領。"),
)
_rule(
    r"Activity claim result was not confirmed\.",
    _format("未确认活跃度补领结果。"),
    _format("未確認活躍度補領結果。"),
)
_rule(
    r"Activity check completed\.",
    _format("活跃度检查完成。"),
    _format("活躍度檢查完成。"),
)
_rule(
    r"No free action was confirmed; skipped\.",
    _format("未确认可用的免费操作，已跳过。"),
    _format("未確認可用的免費操作，已跳過。"),
)
_rule(
    r"The page changed; skipped\.",
    _format("页面发生变化，已跳过。"),
    _format("頁面發生變化，已跳過。"),
)
_rule(
    r"Monthly card receipt confirmed\.",
    _format("已确认月卡奖励回执。"),
    _format("已確認月卡獎勵的領取結果。"),
)
_rule(
    r"Dispatch success confirmed\.",
    _format("已确认派遣成功。"),
    _format("已確認派遣成功。"),
)
_rule(
    r"Action result was not confirmed; verify it manually and do not click again\.",
    _format("操作结果未确认，请人工核对，不重复点击。"),
    _format("操作結果未確認，請人工核對，不重複點選。"),
)
_rule(
    r"Select a daily assistance mode\.",
    _format("请选择日常补领模式。"),
    _format("請選擇日常補領模式。"),
)

# Keep task output locale-independent. Also handle mixed-language results
# emitted by earlier builds. Localize the base through its own catalog/rule.
_rule(
    r"(?P<base>Coffee Workshop run finished\.|Coffee Idle Cleanup run finished\.|Card Game campaign finished: all characters are cleared\."
    r"|Card Game run finished \([^)]+\)\.)  "
    r"(?:Verified claims: (?P<count>\d+/\d+)\.|已核实领奖 (?P<legacy>\d+/\d+) 次。)",
    lambda m: f"{_localize_line(m['base'], _RENDER_LANGUAGE.get())}  已核实领奖 {m['count'] or m['legacy']} 次。",
    lambda m: f"{_localize_line(m['base'], 'zh_TW')}  已核實領獎 {m['count'] or m['legacy']} 次。",
)


_DAILY_STEP_TW = {
    step.title_en: traditional_chinese_text(step.title_zh, step.title_en)
    for step in DAILY_STEPS
}


def _daily_step_result_text(item: str) -> str:
    title, separator, state = item.rpartition("=")
    if not separator:
        return item
    if _RENDER_LANGUAGE.get() == "zh_TW":
        return (
            f"{_DAILY_STEP_TW.get(title, _DAILY_STEP_ZH.get(title, title))}"
            f"={_table(_DAILY_STEP_STATE_ZH, _DAILY_STEP_STATE_TW, state)}"
        )
    return f"{_DAILY_STEP_ZH.get(title, title)}={_DAILY_STEP_STATE_ZH.get(state, state)}"


def _localize_line(line: str, language: str = "zh_CN") -> str:
    if not line:
        return line
    translated = _catalog_text(line, language)
    if translated != line:
        return translated
    token = _RENDER_LANGUAGE.set(language)
    try:
        for pattern, render, render_tw in _RULES:
            match = pattern.fullmatch(line)
            if match is not None:
                return (render_tw if language == "zh_TW" else render)(match)
    finally:
        _RENDER_LANGUAGE.reset(token)
    return line


def localize_task_text(text: str, language: str = "zh_CN") -> str:
    """Return the Chinese display form of one task-facing string.

    ``language`` is ``zh_CN`` (Simplified, the default and historical
    behaviour) or ``zh_TW`` (Traditional, Taiwan).  Static entries come from
    the project PO/MO catalog for that language; sentences containing
    timestamps, coordinates, counts or statuses are rendered by the rules
    above.  Unknown text (including paths and technical error names) is kept
    verbatim rather than partially rewritten.
    """
    if not isinstance(text, str) or not text:
        return text
    if language not in ("zh_CN", "zh_TW"):
        language = "zh_CN"
    translated = _catalog_text(text, language)
    if translated != text:
        return translated
    lines = []
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        ending = line[len(body):]
        lines.append(_localize_line(body, language) + ending)
    return "".join(lines)


class _TaskUiTranslator(QTranslator):
    """Use the project catalog for Qt's ok-script ``app`` text context."""

    def translate(self, context, sourceText, disambiguation=None, n=-1):
        if context != "app":
            return None
        if uses_simplified_chinese_ui():
            language = "zh_CN"
        elif uses_traditional_chinese_ui():
            language = "zh_TW"
        else:
            return None
        translated = localize_task_text(sourceText, language)
        return translated if translated != sourceText else None

    def isEmpty(self) -> bool:
        return False


_ui_translator: _TaskUiTranslator | None = None
_ui_translator_app = None


def install_task_ui_i18n():
    """Install the task UI translator once, when a QApplication exists."""
    global _ui_translator, _ui_translator_app
    app = QCoreApplication.instance()
    if app is None:
        return None
    if _ui_translator is not None and _ui_translator_app is app:
        return _ui_translator
    translator = _TaskUiTranslator(app)
    app.installTranslator(translator)
    _ui_translator = translator
    _ui_translator_app = app
    return translator


class LocalizedTaskMixin:
    """Translate a rejected task setting at the Qt-facing validate boundary."""

    def validate(self, key, value):
        valid, message = super().validate(key, value)
        if not valid and isinstance(message, str):
            if uses_simplified_chinese_ui():
                message = localize_task_text(message, "zh_CN")
            elif uses_traditional_chinese_ui():
                message = localize_task_text(message, "zh_TW")
        return valid, message
