"""Focused settings for built-in tasks opened from Run -> Tasks.

The daily task page proved that a short, task-oriented form is easier to use
than exposing every raw config key and its technical description.  These
panels mirror the same task config dictionaries; they do not add a second
source of settings or perform any game actions themselves.
"""
from __future__ import annotations


from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QInputDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from ok.ui.qt.kit import Button, ComboBox, Label, NumberBox
from ok.ui.qt.kit.switch import Switch
from src.daily_training_panel import DailyTrainingOptions, _tr
from src.hover_help import HelpCue, merge_help


def _field(
    key: str,
    zh: str,
    en: str,
    *,
    kind: str = "number",
    tip_zh: str = "",
    tip_en: str = "",
    options: tuple[tuple[object, str, str], ...] = (),
    widget: str = "",
    minimum: float = 0,
    maximum: float = 1,
    step: float = 0.01,
    decimals: int = 2,
    requires: tuple[str, object] | None = None,
    disabled_zh: str = "",
    disabled_en: str = "",
) -> dict:
    return {
        "key": key,
        "zh": zh,
        "en": en,
        "kind": kind,
        "tip_zh": tip_zh,
        "tip_en": tip_en,
        "options": options,
        "widget": widget,
        "minimum": minimum,
        "maximum": maximum,
        "step": step,
        "decimals": decimals,
        "requires": requires,
        "disabled_zh": disabled_zh,
        "disabled_en": disabled_en,
    }


def _region_fields(
    prompt_zh: str,
    prompt_en: str,
    *,
    key_prefix: str = "",
    label_zh_prefix: str = "识别区域",
    label_en_prefix: str = "Search region",
) -> tuple[dict, ...]:
    """Return four independently explained bounds for one prompt template.

    ``key_prefix`` matches the config-key prefix of a merged task (for
    example ``"Resolve "``), and the label prefixes keep the two prompt
    regions distinguishable in the same settings panel.
    """
    return (
        _field(
            f"{key_prefix}Left", f"{label_zh_prefix}左边界", f"{label_en_prefix} left",
            tip_zh=f"识别{prompt_zh}图标时搜索区域的左边界（按游戏画面宽度取 0–1 比例）。",
            tip_en=f"Left edge of the search area for the {prompt_en} icon "
                   "(a 0–1 fraction of the game-frame width).",
        ),
        _field(
            f"{key_prefix}Top", f"{label_zh_prefix}上边界", f"{label_en_prefix} top",
            tip_zh=f"识别{prompt_zh}图标时搜索区域的上边界（按游戏画面高度取 0–1 比例）。",
            tip_en=f"Top edge of the search area for the {prompt_en} icon "
                   "(a 0–1 fraction of the game-frame height).",
        ),
        _field(
            f"{key_prefix}Right", f"{label_zh_prefix}右边界", f"{label_en_prefix} right",
            tip_zh=f"识别{prompt_zh}图标时搜索区域的右边界（按游戏画面宽度取 0–1 比例）。",
            tip_en=f"Right edge of the search area for the {prompt_en} icon "
                   "(a 0–1 fraction of the game-frame width).",
        ),
        _field(
            f"{key_prefix}Bottom", f"{label_zh_prefix}下边界", f"{label_en_prefix} bottom",
            tip_zh=f"识别{prompt_zh}图标时搜索区域的下边界（按游戏画面高度取 0–1 比例）。",
            tip_en=f"Bottom edge of the search area for the {prompt_en} icon "
                   "(a 0–1 fraction of the game-frame height).",
        ),
    )


_LOCK_BUTTON_OPTIONS = (
    ("left", "左键", "Left"),
    ("middle", "中键", "Middle"),
    ("right", "右键", "Right"),
)

_CLAIM_LIMIT = _field(
    "Reward Claim Limit", "单次领奖上限", "Claims per run", kind="int",
    minimum=0, maximum=99, step=1, decimals=0,
    tip_zh="每次任务最多领奖的次数，设为 0 时不领奖。",
    tip_en="Maximum reward claims per run, with zero disabling claims.",
)

_CARD_STRATEGY_OPTIONS = (
    ("Classic", "经典策略", "Classic"),
    ("E_s", "E_s 策略", "E_s"),
    ("Flush Priority", "同色优先（库拉蒂）", "Flush Priority"),
    ("Smart Speedrun", "综合速通", "Smart Speedrun"),
    ("Classic Value", "原版估分", "Classic Value"),
    ("Orphan Growth", "孤行成长流（试验）", "Orphan Growth (experimental)"),
    ("High Score", "高分稳过（试验）", "High Score (experimental)"),
)

_CARD_DIFFICULTY_OPTIONS = (
    ("Auto Max", "自动最高已解锁", "Auto Max"),
    ("I", "I 门外人大厅", "I"),
    ("II", "II 公共休息室", "II"),
    ("III", "III 静默廊道", "III"),
    ("IV", "IV 竞秘者沙龙", "IV"),
    ("V", "V 圆桌小厅", "V"),
    ("VI", "VI 丝绒耳室", "VI"),
    ("VII", "VII 烛照之台", "VII"),
    ("VIII", "VIII 红藤深处", "VIII"),
)

_CARD_CHARACTER_OPTIONS = (
    ("Auto", "自动（当前角色）", "Auto"),
    ("Red Rose", "红蔷薇", "Red Rose"),
    ("Alf", "阿芙", "Alf"),
    ("Lorin", "劳伦", "Lorin"),
    ("Bentham", "边沁", "Bentham"),
    ("Argos", "尔阁", "Argos"),
    ("Gratia", "库拉蒂", "Gratia"),
)

_CARD_PROGRESSION_OPTIONS = (
    ("Climb All Characters", "全角色推进", "Climb All Characters"),
    ("Climb Difficulties", "单角色升难度", "Climb Difficulties"),
    ("Single", "单局重复", "Single"),
)

_CARD_FINALE_OPTIONS = (
    ("Tally", "点击结算", "Tally"),
    ("Finale", "进入红藤之末", "Finale"),
    ("Auto", "领奖时自动进入", "Auto"),
)

_COFFEE_MODE_OPTIONS = (
    ("Daily", "日常模式", "Daily"),
    ("Fast", "快速模式", "Fast"),
    ("Peak", "高峰模式", "Peak"),
)

_COFFEE_LEVEL_OPTIONS = (
    ("Auto", "自动", "Auto"),
    ("Highest Unlocked", "最高已解锁", "Highest unlocked"),
    *((f"Level {index}", f"第 {index} 关", f"Level {index}") for index in range(1, 8)),
)

_COFFEE_NAVIGATION_OPTIONS = (
    ("Enter and Stay", "前往并停留", "Enter and stay"),
    ("Enter and Exit", "前往并退出", "Enter and exit"),
    ("Lobby Only", "仅大厅（不自动前往）", "Lobby only"),
)

_COFFEE_IDLE_CONSUME_OPTIONS = (
    ("All", "全部", "All"),
    ("Partial", "部分", "Partial"),
)

_HOTEL_DIFFICULTY_OPTIONS = (
    ("Follow Current", "跟随当前选择", "Follow current"),
    ("Lowest", "最低已解锁难度", "Lowest unlocked"),
    ("Highest", "最高已解锁难度", "Highest unlocked"),
    ("One Below Highest", "最高难度低一档", "One below highest"),
    ("Difficulty I", "难度 I", "Difficulty I"),
    ("Difficulty II", "难度 II", "Difficulty II"),
    ("Difficulty III", "难度 III", "Difficulty III"),
    ("Difficulty IV", "难度 IV", "Difficulty IV"),
    ("Difficulty V", "难度 V", "Difficulty V"),
)

_HOTEL_LEVEL_OPTIONS = (
    ("Current Level", "当前关卡", "Current level"),
    ("Glory Years", "辉煌岁月层级", "Glory Years"),
    ("Whispers and Secrets", "窃语与秘辛层级", "Whispers and Secrets"),
    ("Modern Times", "摩登时代层级", "Modern Times"),
)

_HOTEL_TEAM_OPTIONS = (
    ("Recommended 1", "推荐队伍 1", "Recommended 1"),
    ("Recommended 2", "推荐队伍 2", "Recommended 2"),
    ("Recommended 3", "推荐队伍 3", "Recommended 3"),
    ("Manual", "手动编队", "Manual"),
)

_HOTEL_REWARD_OPTIONS = (
    ("Double (x120)", "双倍领取（消耗 120 精力）", "Double (x120)"),
    ("Single (x60)", "单倍领取（消耗 60 精力）", "Single (x60)"),
    ("Prefer Double (x120/x60)", "优先双倍（不足时单倍）", "Prefer Double (x120/x60)"),
    ("Decline (Free)", "放弃（不消耗精力）", "Decline (free)"),
)

_HOTEL_RUN_MODE_OPTIONS = (
    ("Full Run", "完整通关", "Full Run"),
    ("First Room Weekly", "首房周常", "First Room Weekly"),
    ("Four-Floor Speedrun", "四层速刷", "Four-Floor Speedrun"),
)

_HOTEL_STAMINA_BUDGET_OPTIONS = (
    ("60", "60 精力", "60 stamina"),
    ("120", "120 精力", "120 stamina"),
    ("240", "240 精力", "240 stamina"),
)

_HOTEL_MAX_ROOMS_OPTIONS = (
    ("Off (Full Run)", "关闭（完整一轮）", "Off (Full Run)"),
    ("1 Room", "1 间", "1 Room"),
    ("3 Rooms", "3 间", "3 Rooms"),
    ("6 Rooms", "6 间", "6 Rooms"),
    ("12 Rooms", "12 间", "12 Rooms"),
)


TASK_SETTINGS: dict[str, dict] = {
    # Auto Battle exposes only its on/off switches on the Tasks page.
    # Tuning options stay in default_config for compatibility and internal use,
    # without surfacing every raw setting through the generic ConfigForm fallback.
    "AutoBattleTask": {
        "summary_zh": "在开启游戏内简化战斗与进攻辅助后，自动锁定目标并按住左键连击；识别到「化解」「闪避」提示及 E 技能 / Q 终结技就绪时自动按对应按键。",
        "summary_en": "With in-game simplified combat and offensive assistance enabled, auto-lock a target and hold left click to attack; resolve and dodge prompts plus ready E skill and Q ultimate icons are answered automatically.",
        "fields": (
            _field(
                "Auto Lock", "自动锁定敌人", "Auto-lock enemy", kind="bool", widget="switch",
                tip_zh="进入新战斗时自动锁定敌人。",
                tip_en="Automatically locks onto an enemy at the start of a new fight.",
            ),
            _field(
                "Auto Resolve", "自动化解", "Auto-resolve", kind="bool", widget="switch",
                tip_zh="出现化解提示时自动按空格。",
                tip_en="Automatically presses Space when a resolve prompt appears.",
            ),
            _field(
                "Auto Dodge", "自动闪避", "Auto-dodge", kind="bool", widget="switch",
                tip_zh="出现闪避提示时自动按闪避键。",
                tip_en="Automatically presses the dodge key when a dodge prompt appears.",
            ),
            _field(
                "Auto Skill", "自动释放 E 技能", "Auto E-skill", kind="bool", widget="switch",
                tip_zh="连续两帧确认 E 技能就绪后自动按技能键。",
                tip_en="Presses the skill key after the E icon is ready on two consecutive frames.",
            ),
            _field(
                "Auto Ultimate", "自动释放 Q 终结技", "Auto Q-ultimate", kind="bool", widget="switch",
                tip_zh="连续两帧确认 Q 终结技就绪后自动按终结技键。",
                tip_en="Presses the ultimate key after the Q icon is ready on two consecutive frames.",
            ),
            _field(
                "Prompt Notifications", "提示响应通知", "Prompt notifications", kind="bool", widget="switch",
                tip_zh="自动化解或自动闪避响应提示时发送系统通知；关闭后仅写入日志。",
                tip_en="Sends a system notification when Auto Resolve or Auto Dodge answers a prompt; off only writes the response to the log.",
            ),
        ),
        "note_zh": "",
        "note_en": "",
    },
    "AutoCardGameTask": {
        "summary_zh": "自动进行红藤卡牌战役：按所选策略出牌与购买，按难度、角色与推进模式循环，并遵守局数、重试、商店与终局设置。",
        "summary_en": "Plays the Redvine card campaign automatically with the chosen strategy, difficulty, character and progression mode while honouring run, retry, shop and finale settings.",
        "fields": (
            _field(
                "Claim Rewards", "领取红藤卡牌奖励", "Claim Redvine card rewards", kind="bool",
                tip_zh="自动领取红藤卡牌奖励。",
                tip_en="Automatically claims Redvine card rewards.",
            ),
            _field(
                "Use E_s Strategy", "使用 E_s 策略（实验性）", "Use E_s strategy (experimental)", kind="bool",
                tip_zh="启用 E_s 配对推演、较高商店购买目标和可选知者出售；默认仍使用经典策略。",
                tip_en="Enables E_s paired rollouts, higher shop targets, and optional Knower selling while Classic remains default.",
            ),
            _field(
                "Allow Selling Knowers", "允许出售知者", "Allow selling Knowers", kind="bool",
                tip_zh="仅与 E_s 策略同时开启时生效；出售前逐次核对弹窗、退款与知者数量，无法确认时停止。",
                tip_en="Effective only with E_s; each sale rechecks the popup, refund, and Knower count and stops if unconfirmed.",
                requires=("Use E_s Strategy", True),
                disabled_zh="未生效：需先开启「使用 E_s 策略」",
                disabled_en="Inactive: turn on “Use E_s strategy” first.",
            ),
            _field(
                "Card Strategy", "出牌策略", "Card strategy", kind="enum",
                options=_CARD_STRATEGY_OPTIONS,
                tip_zh="选择红藤出牌与商店策略，默认经典；选经典时仍可由 E_s 开关启用 E_s。",
                tip_en="Selects the Redvine play and shop strategy, defaulting to Classic while the E_s switch still enables E_s.",
            ),
            _field(
                "Advice Only", "只看建议", "Advice only", kind="bool",
                tip_zh="只读取手牌与商店并记录策略建议，不点击、不购买、不出售也不关闭任何弹窗。",
                tip_en="Reads hands and shops and logs strategy advice without clicking, buying, selling or closing popups.",
            ),
            _field(
                "Difficulty", "红藤难度", "Redvine difficulty", kind="enum",
                options=_CARD_DIFFICULTY_OPTIONS,
                tip_zh="指定新开局使用的难度 I 到 VIII，自动则按角色页进度选择已解锁的最高难度。",
                tip_en="Sets difficulty I through VIII for new runs, while Auto Max follows unlocked progress on the character page.",
            ),
            _field(
                "Character", "出战角色", "Character deck", kind="enum",
                options=_CARD_CHARACTER_OPTIONS,
                tip_zh="指定要出战的角色牌组，自动则沿用大厅当前角色，指定时会循环切换直到匹配。",
                tip_en="Chooses the character deck, with Auto keeping the lobby character and named values cycling until matched.",
            ),
            _field(
                "Progression Mode", "推进模式", "Progression mode", kind="enum",
                options=_CARD_PROGRESSION_OPTIONS,
                tip_zh="选择全角色推进、单角色升难度或单局重复，默认全角色推进。",
                tip_en="Selects climbing all characters, climbing difficulties on one character, or repeating single runs, defaulting to all characters.",
            ),
            _field(
                "Skip Cleared", "跳过已通关", "Skip cleared", kind="bool",
                tip_zh="角色显示已通关时在全角色推进模式下跳过并切换，关闭后允许重打已通关角色。",
                tip_en="Skips fully cleared characters in all-character mode and, when off, allows replaying cleared stages.",
            ),
            _field(
                "Reorder Informants", "知者重排", "Reorder informants", kind="bool",
                tip_zh="出牌前用前台拖拽把手牌中的知者按离线测算的最高分槽位顺序排列。",
                tip_en="Drags held Knowers into the highest-scoring slot order using a foreground gesture before playing.",
            ),
            _field(
                "Runs", "单局模式局数", "Runs in single mode", kind="int",
                minimum=1, maximum=99, step=1, decimals=0,
                tip_zh="单局重复模式下要完成的局数，其他推进模式忽略该值。",
                tip_en="Number of completed games in Single progression mode, ignored by the other progression modes.",
            ),
            _field(
                "Retry On Defeat", "失败自动重试次数", "Retries on defeat", kind="int",
                minimum=0, maximum=99, step=1, decimals=0,
                tip_zh="失败后自动重试的次数，设为 0 时首次失败即停止，胜利会清零计数。",
                tip_en="Automatic free retries after defeat, with zero stopping on the first loss and wins resetting the count.",
            ),
            _field(
                "Shop Enabled", "启用商店", "Shop enabled", kind="bool",
                tip_zh="允许在商店购买、出售与升级，关闭后只点下一回合离开而不买卖或刷新。",
                tip_en="Allows shop purchases, sales and upgrades and, when off, only leaves via Next without buying or refreshing.",
            ),
            _field(
                "Refresh Shop", "允许刷新商店", "Refresh shop", kind="bool",
                tip_zh="允许花费秘闻刷新商店商品，关闭后会跳过经典与 E_s 商店的刷新按钮。",
                tip_en="Allows spending secret clues to refresh offers and, when off, skips refresh in both classic and E_s shops.",
            ),
            _field(
                "Auto Switch Role", "自动换角色", "Auto switch role", kind="bool",
                tip_zh="全角色推进时通关后自动切到下一个未锁定角色，关闭则停在当前角色。",
                tip_en="Switches to the next unlocked character after clearing in all-character mode and stops when disabled.",
            ),
            _field(
                "Continue After Claim", "领奖后继续下一关", "Continue after claim", kind="bool",
                tip_zh="胜利结算并领奖或跳过后继续下一关，关闭则每次胜利后停止任务。",
                tip_en="Continues to the next stage after a win settles and rewards are claimed or skipped, stopping when off.",
            ),
            _field(
                "Speed Up", "启用倍速按钮", "Speed up", kind="bool",
                tip_zh="桌面速度可读为一倍时点击两倍速并核对变化，读不到速度时保持原样。",
                tip_en="Clicks the two-times table speed control when one-times is readable and verifies the change, leaving unreadable speeds untouched.",
            ),
            _field(
                "Finale Mode", "终局模式", "Finale mode", kind="enum",
                options=_CARD_FINALE_OPTIONS,
                tip_zh="红藤尽头结算时默认点结算，选择终局会进入红藤之末，自动则在开启领奖时进入。",
                tip_en="At the Redvine end settlement, Tally clicks settlement, Finale enters the finale, and Auto enters it when claiming rewards.",
            ),
            _field(
                "Total Timeout (s)", "总超时（秒）", "Total timeout (s)", kind="int",
                minimum=30, maximum=7200, step=1, decimals=0,
                tip_zh="整次任务的总时间上限（秒），包含购物与重试，到达上限后停止。",
                tip_en="Overall time limit in seconds for the whole run including shopping and retries, stopping when reached.",
            ),
            _field(
                "Kurati Flush Strategy", "库拉蒂同花策略", "Kurati flush strategy", kind="bool",
                tip_zh="仅库拉蒂的月/羽牌组生效：优先按同族同花规划；其他角色忽略。",
                tip_en="Only for Kurati's moon/feather deck: prefer same-family flush planning; ignored for other characters.",
            ),
            _field(
                "Stop After One Character", "单角色通关后停止", "Stop after one cleared character", kind="bool",
                tip_zh="当前角色达到 3/3 后直接报告成功并停止，不再切换到下一角色。",
                tip_en="Report success and stop when the current character reaches 3/3 instead of advancing.",
            ),
            _CLAIM_LIMIT,
        ),
        "note_zh": "开启领奖且上限大于零时，每次消耗 5 行程；任务不会购买体力或补充行程。只看建议模式只读不点击。部分新选项与坐标仅经离线测试，未真机校准。",
        "note_en": "Enable claiming and set a positive limit to spend 5 travel passes per claim; the task never buys stamina or refills passes. Advice Only is read-only. Some new options and coordinates are tested offline only and not yet calibrated on a live client.",
    },
    "AutoCoffeeTask": {
        "summary_zh": "自动经营咖啡工坊，按所选模式完成营业、结算并领取奖励。",
        "summary_en": "Runs the Coffee Workshop automatically in the selected mode, settles sales, and claims rewards.",
        "fields": (
            _field(
                "Mode", "经营模式", "Shop mode", kind="enum", options=_COFFEE_MODE_OPTIONS,
                tip_zh="咖啡工坊的经营模式。",
                tip_en="Coffee Workshop operating mode.",
            ),
            _CLAIM_LIMIT,
            _field(
                "Shop Level", "关卡选择", "Shop level", kind="enum",
                options=_COFFEE_LEVEL_OPTIONS,
                tip_zh="日常/速刷关卡：自动按未通关推进或速刷默认关，也可选最高已解锁或固定第 1–7 关；峰值忽略。",
                tip_en="Daily/Fast level: Auto uses unstarred or the default fast level, or choose Highest unlocked or Level 1–7; Peak ignores it.",
            ),
            _field(
                "Max Runs", "营业局数", "Rounds per run", kind="int",
                minimum=0, maximum=99, step=1, decimals=0,
                tip_zh="本轮最多开始的营业局数（0–99）；0 表示跟随领奖上限或体力自然停止。",
                tip_en="Maximum shifts to start per run (0–99); zero follows the claim limit or stamina until it stops.",
            ),
            _field(
                "Reserve Idle Stamina", "保留空闲行程", "Idle stamina reserve", kind="int",
                minimum=0, maximum=300, step=1, decimals=0,
                tip_zh="保留的空闲行程（0–300）；大于零时每笔领奖都按 OCR 核对余额与扣费，读不清或不足则停在领奖前。",
                tip_en="Idle stamina to keep (0–300); above zero each claim checks OCR balance and cost and stops before claiming if short or unreadable.",
            ),
            _field(
                "Allow Travel Plan Refill", "允许行程计划表补体", "Allow travel-plan refill",
                kind="bool",
                tip_zh="显式允许使用背包行程计划表补体，默认关闭；未校准库存/数量/回执时保守停止，不购买体力。",
                tip_en="Explicit opt-in to refill with owned 行程计划表 items; uncalibrated inventory/count/receipt stops safely and never buys stamina.",
            ),
            _field(
                "Navigation", "自动前往/退出", "Navigation mode", kind="enum",
                options=_COFFEE_NAVIGATION_OPTIONS,
                tip_zh="进入与退出方式：前往并停留、前往并在完成后安全退出，或仅大厅（不自动前往）。",
                tip_en="Navigation mode: enter and stay, enter and exit safely after finishing, or Lobby only without automatic travel.",
            ),
            _field(
                "Total Timeout (s)", "总超时（秒）", "Total timeout (seconds)", kind="int",
                minimum=60, maximum=86400, step=1, decimals=0,
                tip_zh="本轮总超时时间（秒，60–86400）；到期停止并释放按住的输入。",
                tip_en="Total run timeout in seconds (60–86400); expiry stops the run and releases held input.",
            ),
        ),
        "note_zh": "启动后会实际营业，领奖次数上限为零时停在领奖前；保留行程按结算页 OCR 实际余额与扣费核对，补体默认关闭且未校准时保守停止。",
        "note_en": "Running the shop consumes service opportunities; a zero claim limit stops before collecting rewards. The reserve is checked against OCR balance and cost, while refill stays off by default and stops safely when uncalibrated.",
    },
    "AutoCoffeeIdleTask": {
        "summary_zh": "独立速清空闲行程：每轮做满五杯提前结算，每次领取消耗 20 空闲行程，严格核对余额与回执。",
        "summary_en": "Standalone idle-itinerary cleanup: five cups per round, early settlement, and a verified 20-idle-stamina claim each round.",
        "fields": (
            _field(
                "Consumption Mode", "消耗模式", "Consumption mode", kind="enum",
                options=_COFFEE_IDLE_CONSUME_OPTIONS,
                tip_zh="速清消耗模式：全部继续到体力不足（每轮最多 15 次/300 点），部分按次数停止。",
                tip_en="Idle cleanup mode: All runs until stamina is short (up to 15 claims / 300 points per run), while Partial uses the claim count.",
            ),
            _field(
                "Partial Claim Limit", "部分领取次数", "Partial claim limit", kind="int",
                minimum=1, maximum=15, step=1, decimals=0,
                tip_zh="部分模式下最多领奖次数（1–15）；全部模式忽略。",
                tip_en="Maximum claims in Partial mode (1–15); ignored in All mode.",
            ),
            _field(
                "Total Timeout (s)", "总超时（秒）", "Total timeout (seconds)", kind="int",
                minimum=60, maximum=86400, step=1, decimals=0,
                tip_zh="本轮总超时时间（秒，60–86400）；到期停止并释放按住的输入。",
                tip_en="Total run timeout in seconds (60–86400); expiry stops the run and releases held input.",
            ),
        ),
        "note_zh": "仅刷「理论与实践」五杯速刷并领取每次 20 空闲行程的奖励，不购买、不补体、不按其他关卡价格领取；余额或到账读数不完整时保守停止。",
        "note_en": "Only the 理论与实践 five-cup fast clear and its 20-idle-stamina claim are used; it never buys stamina, refills, or claims other level prices, and stops when balance or receipt readings are incomplete.",
    },
    "AutoHotelTask": {
        "summary_zh": "从大世界按 F2 打开待办事项，切到希尔伯特旅馆页签并点击旅馆卡片，在入口按 F 进入；按所选关卡、难度和队伍设置登记入住，可连续刷取多轮，支持完整通关、首房周常与四层速刷，逐房间战斗并按预算与余额预检领取 5/12 宝箱及最终住宿激励，完成后可选择核对每周免费报酬与谨慎激活会员特权。",
        "summary_en": "Opens 待办事项 with F2, enters Hilbert Hotel, registers with the chosen level, difficulty, and party, and can repeat multiple runs in Full Run, First Room Weekly, or Four-Floor Speedrun mode; it clears rooms, claims the 5/12 chest and final lodging reward only within the per-run stamina budget and balance precheck, and can verify weekly free rewards or cautiously activate one membership perk after returning to the lobby.",
        "fields": (
            _field(
                "Level", "旅馆关卡", "Hotel level", kind="enum",
                options=_HOTEL_LEVEL_OPTIONS,
                tip_zh="要进入的旅馆关卡；当前关卡沿用大厅默认显示的关卡，具体关卡会先返回大厅再选择。",
                tip_en="Hotel level to enter: Current Level uses whichever level the lobby opens, while a specific level returns to the lobby first.",
            ),
            _field(
                "Difficulty", "目标难度", "Target difficulty", kind="enum",
                options=_HOTEL_DIFFICULTY_OPTIONS,
                tip_zh="旅馆住宿时选择的目标难度：跟随当前、按已解锁层级计算，或固定选择难度 I–V。",
                tip_en="Difficulty tier for the stay: follow the current page, derive from unlocked tiers, or request a fixed tier I–V.",
            ),
            _field(
                "Tier Offset", "距最高难度档数", "Tiers below highest",
                kind="int", minimum=1, maximum=4, step=1, decimals=0,
                tip_zh="选择“最高难度低一档”时相对最高已解锁难度下调的档数。",
                tip_en="How many tiers below the highest unlocked difficulty to choose for One Below Highest.",
            ),
            _field(
                "Team", "推荐队伍", "Recommended team", kind="enum",
                options=_HOTEL_TEAM_OPTIONS,
                tip_zh="空队伍时推荐 1–3 应用第 N 个可用方案、手动编队则停下由你编队，已有角色不会被替换。",
                tip_en="Empty party: Recommended 1–3 applies the Nth enabled row and Manual sets it yourself, without replacing existing members.",
            ),
            _field(
                "Final Reward", "住宿激励档位", "Lodging reward tier",
                kind="enum", options=_HOTEL_REWARD_OPTIONS,
                tip_zh="住宿激励档位：默认免费放弃，付费档位受单局预算与弹窗精力余额预检限制，速刷模式强制放弃。",
                tip_en="Lodging reward tier: Decline is free, paid tiers use the per-run budget and stamina precheck, and speedruns decline.",
            ),
            _field(
                "Resume Current Run", "中途继续当前对局", "Resume current run",
                kind="bool",
                tip_zh="在房间或战斗中途启动时，按左上角 HUD 显示的关卡、难度和进度继续当前对局。",
                tip_en="Continue a room or battle already in progress using the level and difficulty shown in the top-left HUD.",
            ),
            _field(
                "Max Rooms", "最大房间数", "Max rooms", kind="enum",
                options=_HOTEL_MAX_ROOMS_OPTIONS,
                tip_zh="达到设定的清房数后不再开新房间，仅在战后选卡完成且确认脱战安全室内状态时按 Esc 并点击暂停菜单「保留进度」保存离店。",
                tip_en="Stop starting new rooms after this quota, saving with Esc and Keep Progress only after card selection in a safe out-of-combat room.",
            ),
            _field(
                "Runs", "刷取次数", "Run count",
                kind="int", minimum=1, maximum=99, step=1, decimals=0,
                tip_zh="连续完成的旅馆轮数，每轮使用独立的单局精力预算，任一轮失败即停止。",
                tip_en="Consecutive hotel runs, each with its own stamina budget; any failed run stops the remaining runs.",
            ),
            _field(
                "Run Mode", "运行模式", "Run mode", kind="enum",
                options=_HOTEL_RUN_MODE_OPTIONS,
                tip_zh="运行模式：完整通关、首房周常或四层速刷，速刷模式强制放弃住宿激励且不接管旧存档。",
                tip_en="Run mode: Full Run, First Room Weekly, or Four-Floor Speedrun; speedruns decline paid rewards and never adopt an existing save.",
            ),
            _field(
                "Stamina Budget", "单局精力预算", "Per-run stamina budget", kind="enum",
                options=_HOTEL_STAMINA_BUDGET_OPTIONS,
                tip_zh="单局精力预算，供 5/12 宝箱与最终住宿激励共用，领取点击发出时扣减且本局不补充。",
                tip_en="Per-run stamina budget shared by the 5/12 chest and final reward, deducted when a claim click is sent and never refilled in the run.",
            ),
            _field(
                "Weekly Free Rewards", "领取每周免费报酬", "Claim weekly free rewards", kind="bool",
                tip_zh="完成后回到大厅打开每周报酬，逐档确认绿勾领取最多六档共 3000 功绩。",
                tip_en="After returning to the lobby, open Weekly Rewards and claim up to six ready tiers with a green-check verification for each.",
            ),
            _field(
                "Auto Membership Perks", "自动使用会员特权", "Auto membership perks", kind="bool",
                tip_zh="完成后回到大厅打开会员特权，每次最多谨慎激活一个印章足够且信息清晰的节点。",
                tip_en="After returning to the lobby, open Membership Perks and cautiously activate at most one affordable clearly identified node per visit.",
            ),
        ),
        "note_zh": "启动后会实际开战并支持多轮连续刷取；默认完整通关，首房周常与四层速刷会在目标房间选卡完成并确认选门提示后经暂停菜单退出结算，速刷遇旧存档或 8 间路线会停止。单局精力预算默认 60，由 5/12 宝箱与最终住宿激励按遇到顺序共用，付费点击发出即扣减且结果未知时停止不重试；每周报酬逐档确认绿勾，会员特权每次最多激活一个节点。",
        "note_en": "Starting the task really starts fights and can repeat runs; Full Run is the default, while First Room Weekly and Four-Floor Speedrun exit via the pause menu after target-room card selection and next-room prompt, stopping on an existing save or an 8-room route. The per-run stamina budget defaults to 60 and is shared in encounter order by the 5/12 chest and final lodging reward, deducted when a paid click is sent and never retried on an uncertain result; weekly rewards verify each tier's green check and membership perks activate at most one node per visit.",
    },
    "AutoCollectCluesTask": {
        "summary_zh": "自动识别并点击画面中的线索，没有线索时按住 S 转动镜头继续寻找，最后结束观察。",
        "summary_en": "Clicks visible clues automatically, holds S to look around when none are visible, and finishes observation when done.",
        "fields": (
            _field(
                "Match Threshold", "线索识别阈值", "Clue match threshold", minimum=0, maximum=1,
                tip_zh="识别画面中线索图案的图像匹配阈值。",
                tip_en="Image-match threshold for detecting clue icons in the frame.",
            ),
            _field(
                "Click Cooldown (s)", "点击冷却（秒）", "Click cooldown (s)",
                minimum=0, maximum=60, step=0.1, decimals=1,
                tip_zh="两次自动点击之间的最短间隔时长。",
                tip_en="Minimum interval between automatic clicks.",
            ),
            _field(
                "Clue Click Interval (s)", "线索点击间隔（秒）", "Interval between clues (s)",
                minimum=0, maximum=60, step=0.1, decimals=1,
                tip_zh="点击不同线索之间的间隔时长。",
                tip_en="Interval between clicks on different clues.",
            ),
        ),
        "note_zh": "运行时会点击画面中的线索；请保持游戏在前台，不要同时操作键鼠。",
        "note_en": "This task clicks clues in the game frame. Keep the game in front and do not use the mouse or keyboard at the same time.",
    },
    "DailyAssistanceTask": {
        "summary_zh": "实验功能。小月卡与地产派遣需先手动进入对应页面，活跃度奖励从大世界启动。",
        "summary_en": "Experimental. Open the monthly card or dispatch page manually, or check activity rewards from the world.",
        "fields": (
            _field(
                "Assistance Mode", "补领模式", "Action to perform", kind="enum",
                tip_zh="每次运行只处理所选的一个项目。",
                tip_en="The single action to perform during this run.",
                options=(
                    ("Off", "关闭", "Off"),
                    ("Monthly Card", "小月卡", "Monthly card"),
                    ("Estate Dispatch", "地产派遣", "Estate dispatch"),
                    ("Activity Rewards", "活跃度奖励", "Activity rewards"),
                ),
            ),
        ),
        "note_zh": "无法确认操作结果时，请手动检查。",
        "note_en": "Check the result manually if the receipt cannot be confirmed.",
    },
    "AutoEstateTask": {
        "summary_zh": "从主界面进入城市地产收益，核对并领取收益后返回主界面。",
        "summary_en": "Opens City Trends > Estate from the main screen, checks and claims the income, then returns to the main screen.",
        "fields": (
            _field(
                "Read Only (No Claim)", "只读模式（不领取奖励）", "Read-only mode (do not claim)", kind="bool",
                tip_zh="只预览地产收益而不领取奖励。",
                tip_en="Preview estate income without claiming rewards.",
            ),
            _field(
                "Accept One Extra Column", "接受多出一列的凭证", "Accept one extra receipt column", kind="bool",
                tip_zh="接受某一列余额比预览多 1 的领取凭证。",
                tip_en="Accept a claim receipt with one balance column 1 higher than the preview.",
            ),
            _field(
                "OCR Threshold", "文字识别阈值", "OCR threshold", minimum=0.01, maximum=1,
                tip_zh="识别地产文字和数字的 OCR 置信度阈值。",
                tip_en="OCR confidence threshold for estate text and numbers.",
            ),
            _field(
                "Navigation Timeout (s)", "进入页面超时（秒）", "Navigation timeout (s)",
                minimum=3, maximum=120, step=1, decimals=1,
                tip_zh="到达地产页面的等待超时时间。",
                tip_en="Timeout for reaching the estate page.",
            ),
            _field(
                "Step Timeout (s)", "单步超时（秒）", "Step timeout (s)",
                minimum=2, maximum=120, step=1, decimals=1,
                tip_zh="单步页面切换或等待领取凭证的超时时间。",
                tip_en="Timeout for a page transition or waiting for the claim receipt.",
            ),
            _field(
                "Loading Timeout (s)", "加载超时（秒）", "Loading timeout (s)",
                minimum=5, maximum=300, step=1, decimals=1,
                tip_zh="等待加载画面、过场动画或页面切换的超时时间。",
                tip_en="Timeout for loading screens, cutscenes, or page transitions.",
            ),
        ),
        "note_zh": "只读模式默认开启，只预览不领取；关闭只读后才会实际领取城市地产收益。",
        "note_en": "Read-only is on by default and only previews income. Turn it off to actually claim estate rewards.",
    },
    "AutoLoginTask": {
        "summary_zh": "检测到游戏登录界面时自动点击屏幕。",
        "summary_en": "Automatically clicks the screen when the game login screen is detected.",
        "fields": (
            _field(
                "Match Threshold", "登录界面识别阈值", "Login screen threshold", minimum=0, maximum=1,
                tip_zh="识别登录界面的图像匹配阈值。",
                tip_en="Image-match threshold for detecting the login screen.",
            ),
            _field(
                "Click Cooldown (s)", "点击冷却（秒）", "Click cooldown (s)", kind="int",
                minimum=0, maximum=60, step=1, decimals=0,
                tip_zh="两次自动点击之间的最短间隔时长。",
                tip_en="Minimum interval between automatic clicks.",
            ),
        ),
        "note_zh": "只在前台游戏窗口识别并点击登录按钮；游戏不在前台时不会操作。",
        "note_en": "Only recognizes and clicks the login button while the game is in the foreground. It does nothing when the game is in the background.",
    },
    "AutoRedeemCodeTask": {
        "summary_zh": "从游戏内打开兑换码界面，自动输入并提交在线、内置和自定义兑换码。",
        "summary_en": "Opens the in-game redemption dialog and submits online, built-in, and custom codes.",
        "fields": (
            _field(
                "Fetch Online Codes", "联网获取兑换码", "Fetch online codes", kind="bool",
                tip_zh="联网获取在线兑换码列表。",
                tip_en="Fetch the online redemption code list.",
            ),
            _field(
                "Custom Codes", "补充兑换码", "Custom codes", kind="text",
                tip_zh="在线和内置列表之外需要额外兑换的兑换码。",
                tip_en="Extra redemption codes to use in addition to the online and built-in lists.",
            ),
        ),
        "note_zh": "需要简体中文界面、16:9 前台游戏窗口并手动启动。只有游戏明确显示可识别的成功提示时才记为成功，其余结果会如实报告；奖励通过游戏内邮件发放。",
        "note_en": "Requires the Simplified Chinese UI, a 16:9 foreground game window, and a manual start. A result is successful only when the game shows a recognized success message; other outcomes are reported as-is. Rewards arrive by in-game mail.",
    },
    "TaskProfileTask": {
        "summary_zh": "实验功能。按顺序运行已有任务，沿用各任务的领奖和消耗设置。",
        "summary_en": "Experimental. Runs tasks in order with their current reward and spending settings.",
        "fields": (
            _field(
                "Selected Profile", "选择方案", "Active plan", kind="enum",
                tip_zh="选择要执行或恢复的方案。",
                tip_en="The plan to start or resume.",
                options=(("A", "方案 A", "Plan A"), ("B", "方案 B", "Plan B")),
            ),
            _field(
                "Plan A", "方案 A 顺序", "Plan A sequence", kind="text",
                tip_zh="用英文逗号分隔方案 A 的任务名，如 estate,daily。",
                tip_en="Comma-separated task names for plan A, for example estate,daily.",
            ),
            _field(
                "Plan B", "方案 B 顺序", "Plan B sequence", kind="text",
                tip_zh="用英文逗号分隔方案 B 的任务名，如 training,redvine。",
                tip_en="Comma-separated task names for plan B, for example training,redvine.",
            ),
            _field(
                "Profile Action", "方案操作", "Run action", kind="enum",
                tip_zh="确认并跳过仅用于已手动核对结果的中断步骤。",
                tip_en="Confirm and skip only after manually checking the interrupted step.",
                options=(
                    ("Off", "关闭", "Off"), ("Start", "开始", "Start"), ("Resume", "继续", "Resume"),
                    ("Confirm and Skip", "确认并跳过", "Confirm and skip"),
                ),
            ),
            _field(
                "Profile Repeat", "方案重复次数", "Plan repeat count", kind="int",
                minimum=1, maximum=99, step=1, decimals=0,
                tip_zh="整个方案连续执行的次数。",
                tip_en="Number of times to run the whole plan.",
            ),
            _field(
                "Profile Interval (s)", "循环间隔（秒）", "Cycle interval (s)", kind="int",
                minimum=0, maximum=86400, step=1, decimals=0,
                tip_zh="两轮方案之间等待的秒数。",
                tip_en="Seconds to wait between completed plan cycles.",
            ),
            _field(
                "Profile Cooldown (s)", "步骤冷却（秒）", "Step cooldown (s)", kind="int",
                minimum=0, maximum=86400, step=1, decimals=0,
                tip_zh="同一轮内两个步骤之间等待的秒数。",
                tip_en="Seconds to wait between steps in one cycle.",
            ),
            _field(
                "Profile Weekdays", "执行日（1–7）", "Run weekdays (1–7)", kind="text",
                tip_zh="可填 1–7 表示周一至周日，用英文逗号分隔，留空表示每天。",
                tip_en="Optional comma-separated weekdays 1–7 (Monday–Sunday); empty runs every day.",
            ),
            _field(
                "Selected Named Profile", "命名方案", "Named profile", kind="text",
                tip_zh="填写要执行的已保存命名方案，留空则按方案 A 或 B 执行。",
                tip_en="Name of a saved profile to run instead of Plan A or B; empty uses the legacy plan.",
            ),
            _field(
                "Allow Task Spending", "允许消耗资源", "Allow task spending", kind="bool",
                tip_zh="关闭时方案只运行可强制零消耗的步骤，恢复中断也绝不重新授权消耗。",
                tip_en="When off, only steps that can be forced to consume nothing run, and resuming never grants spending.",
            ),
        ),
        "note_zh": "支持 estate、daily、training，redvine 或 coffee 只能放在最后；命名方案与日常队列可保存、应用并导出导入。",
        "note_en": "Use estate, daily or training, optionally ending with redvine or coffee; named profiles and the daily queue can be saved, applied and exported.",
    },
    "AutoSkipStoryTask": {
        "summary_zh": "自动推进剧情对话；开启「跳过剧情」后改为跳过已遇到的剧情。",
        "summary_en": "Advances story dialogue automatically; enable “Skip story” to skip scenes you encounter instead.",
        "fields": (
            _field(
                "Skip Story", "跳过剧情", "Skip story", kind="bool",
                tip_zh="跳过遇到的剧情。",
                tip_en="Skip story scenes encountered.",
            ),
            _field(
                "Match Threshold", "跳过按钮识别阈值", "Skip button threshold", minimum=0, maximum=1,
                tip_zh="识别跳过剧情按钮的图像匹配阈值。",
                tip_en="Image-match threshold for detecting the skip-story button.",
            ),
            _field(
                "Click Cooldown (s)", "点击冷却（秒）", "Click cooldown (s)",
                minimum=0, maximum=60, step=0.1, decimals=1,
                tip_zh="两次自动点击之间的最短间隔时长。",
                tip_en="Minimum interval between automatic clicks.",
            ),
            _field(
                "Option Handling", "选项处理", "Option handling", kind="enum",
                options=(
                    ("Auto Pick First", "自动选择第一项", "Auto pick first"),
                    ("Unique Only", "仅自动选择唯一选项", "Auto pick a unique option only"),
                    ("Pause on Options", "出现选项时暂停", "Pause when options appear"),
                ),
                tip_zh="剧情选项的处理方式，默认只自动选择唯一选项。",
                tip_en="How story options are handled; by default only a single option is chosen automatically.",
            ),
        ),
        "note_zh": "默认只推进对话，不点跳过；剧情出现选项时默认暂停交给你决定，只有唯一选项才会自动选择。开启「跳过剧情」后会确认没有奖励、支付或消耗风险文案的跳过提示，并跳过遇到的剧情。",
        "note_en": "By default this task only advances dialogue and never clicks Skip. When story options appear it pauses for you by default and only picks a single available option automatically. With “Skip story” enabled it confirms skip prompts without reward, payment, or consumption warnings and skips scenes you encounter.",
    },
}

TRAINING_SUMMARY_ZH = "选择并挑战历练副本，通关后领取计划中的奖励；启动前需选好副本分类和具体副本。"
TRAINING_SUMMARY_EN = "Selects and clears a training dungeon, then claims its planned rewards. Choose a category and a specific dungeon before starting."


class CompactTaskSettings(QWidget):
    """A compact, directly editable view over a built-in task's config."""

    value_changed = Signal()

    def __init__(self, task, schema: dict, parent=None):
        super().__init__(parent)
        # QScrollArea enables the widget background; the kit QSS makes only
        # scrollContents transparent inside a scroll area, like ConfigForm.
        self.setObjectName("scrollContents")
        self._task = task
        self._schema = schema
        self.summary = schema["summary_zh"] if self._is_zh() else schema["summary_en"]
        self._loading = True
        self.is_empty = False
        self.config_widgets: list[QWidget] = []
        self.controls: dict[str, QWidget] = {}
        self._field_specs = {spec["key"]: spec for spec in schema["fields"]}
        self._dependency_notes: dict[str, QLabel] = {}
        self._help_cues: dict[str, HelpCue] = {}
        self._build_ui()
        self._loading = False
        self.update_config()

    def _make_dependency_note(self, spec: dict, parent: QWidget, layout: QHBoxLayout) -> None:
        if spec.get("requires") is None:
            return
        note = Label("", "secondary", parent, word_wrap=True)
        note.setObjectName(self._object_name(spec["key"]) + "Dependency")
        note.setTextFormat(Qt.TextFormat.PlainText)
        note.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        note.hide()
        layout.addWidget(note)
        self._dependency_notes[spec["key"]] = note

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)
        form = QFormLayout()
        form.setContentsMargins(6, 8, 6, 8)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        root.addLayout(form)
        self.form_layout = form

        for spec in self._schema["fields"]:
            key = spec["key"]
            kind = spec["kind"]
            if kind == "bool" and spec.get("widget") == "switch":
                # Sub-feature toggles mirror the kit Switch used by the
                # framework's trigger enable control in the task header.
                title = QLabel(self._label(spec), self)
                title.setObjectName(self._object_name(key) + "Label")
                widget = Switch(parent=self)
                widget.setObjectName(self._object_name(key))
                widget.setAccessibleName(self._label(spec))
                widget.toggled.connect(
                    lambda checked, key=key: self._commit(key, bool(checked))
                )
                title_row = QWidget(self)
                title_row.setObjectName(self._object_name(key) + "LabelRow")
                title_layout = QHBoxLayout(title_row)
                title_layout.setContentsMargins(0, 0, 0, 0)
                title_layout.setSpacing(5)
                title_layout.addWidget(title)
                self._make_dependency_note(spec, title_row, title_layout)
                tip = self._help_text(spec)
                cue = HelpCue(title_row)
                cue.setObjectName(self._object_name(key) + "Help")
                cue.setToolTip(tip)
                cue.setAccessibleName(tip)
                cue.setVisible(bool(tip))
                title_layout.addWidget(cue)
                title_layout.addStretch(1)
                cue.bind(title_row, title, widget)
                title.setBuddy(widget)
                form.addRow(title_row, widget)
                self.controls[key] = widget
                self._help_cues[key] = cue
                continue
            if kind == "bool":
                widget = QCheckBox(self._label(spec), self)
                widget.setObjectName(self._object_name(key))
                widget.setAccessibleName(self._label(spec))
                tip = self._help_text(spec)
                widget.toggled.connect(
                    lambda checked, key=key: self._commit(key, bool(checked))
                )
                row = QWidget(self)
                row.setObjectName(self._object_name(key) + "Row")
                row_layout = QHBoxLayout(row)
                row_layout.setContentsMargins(0, 0, 0, 0)
                row_layout.setSpacing(5)
                row_layout.addWidget(widget)
                self._make_dependency_note(spec, row, row_layout)
                cue = HelpCue(row)
                cue.setObjectName(self._object_name(key) + "Help")
                cue.setToolTip(tip)
                cue.setAccessibleName(tip)
                cue.setVisible(bool(tip))
                row_layout.addWidget(cue)
                row_layout.addStretch(1)
                cue.bind(row, widget)
                form.addRow(row)
                self._help_cues[key] = cue
            else:
                title = QLabel(self._label(spec), self)
                title.setObjectName(self._object_name(key) + "Label")
                tip = self._help_text(spec)
                if kind == "enum":
                    widget = ComboBox(parent=self)
                    for value, zh, en in spec["options"]:
                        widget.addItem(zh if self._is_zh() else en, value)
                    widget.currentIndexChanged.connect(
                        lambda _index, key=key, widget=widget: self._commit(
                            key, widget.currentData()
                        )
                    )
                elif kind == "text":
                    widget = QLineEdit(self)
                    widget.editingFinished.connect(
                        lambda key=key, widget=widget: self._commit_text(key, widget)
                    )
                else:
                    widget = NumberBox(
                        self._number(spec, spec["minimum"]),
                        spec["minimum"],
                        spec["maximum"],
                        spec["step"],
                        spec["decimals"],
                        self,
                    )
                    widget.valueChanged.connect(
                        lambda value, key=key, spec=spec: self._commit(
                            key, int(value) if spec["kind"] == "int" else float(value)
                        )
                    )
                widget.setObjectName(self._object_name(key))
                widget.setAccessibleName(self._label(spec))
                title_row = QWidget(self)
                title_row.setObjectName(self._object_name(key) + "LabelRow")
                title_layout = QHBoxLayout(title_row)
                title_layout.setContentsMargins(0, 0, 0, 0)
                title_layout.setSpacing(5)
                title_layout.addWidget(title)
                self._make_dependency_note(spec, title_row, title_layout)
                cue = HelpCue(title_row)
                cue.setObjectName(self._object_name(key) + "Help")
                cue.setToolTip(tip)
                cue.setAccessibleName(tip)
                cue.setVisible(bool(tip))
                title_layout.addWidget(cue)
                title_layout.addStretch(1)
                cue.bind(title_row, title, widget)
                title.setBuddy(widget)
                form.addRow(title_row, widget)
                self._help_cues[key] = cue
            self.controls[key] = widget

        note = self._schema["note_zh"] if self._is_zh() else self._schema["note_en"]
        self.note_label = Label(note, "secondary", self, word_wrap=True)
        self.note_label.setObjectName("compactTaskSettingsNote")
        root.addWidget(self.note_label)
        self.note_label.hide()
        if "Reward Claim Limit" in self.controls:
            self.pending_button = Button(parent=self)
            self.pending_button.setObjectName("activityPendingReview")
            self.pending_button.clicked.connect(self._review_claims)
            root.addWidget(self.pending_button)
        if type(self._task).__name__ == "TaskProfileTask":
            transfer = QWidget(self)
            transfer_layout = QHBoxLayout(transfer)
            transfer_layout.setContentsMargins(0, 0, 0, 0)
            self.export_button = Button(parent=self)
            self.export_button.setObjectName("profileExport")
            self.export_button.setText(_tr("导出方案…", "Export profiles…"))
            self.export_button.clicked.connect(self._export_profiles)
            self.import_button = Button(parent=self)
            self.import_button.setObjectName("profileImport")
            self.import_button.setText(_tr("导入方案…", "Import profiles…"))
            self.import_button.clicked.connect(self._import_profiles)
            self.save_profile_button = Button(parent=self)
            self.save_profile_button.setObjectName("profileSaveNamed")
            self.save_profile_button.setText(_tr("保存命名方案…", "Save named profile…"))
            self.save_profile_button.clicked.connect(self._save_named_profile)
            self.apply_profile_button = Button(parent=self)
            self.apply_profile_button.setObjectName("profileApplyNamed")
            self.apply_profile_button.setText(_tr("应用命名方案…", "Apply named profile…"))
            self.apply_profile_button.clicked.connect(self._apply_named_profile)
            self.delete_profile_button = Button(parent=self)
            self.delete_profile_button.setObjectName("profileDeleteNamed")
            self.delete_profile_button.setText(_tr("删除命名方案…", "Delete named profile…"))
            self.delete_profile_button.clicked.connect(self._delete_named_profile)
            transfer_layout.addWidget(self.export_button)
            transfer_layout.addWidget(self.import_button)
            transfer_layout.addWidget(self.save_profile_button)
            transfer_layout.addWidget(self.apply_profile_button)
            transfer_layout.addWidget(self.delete_profile_button)
            root.addWidget(transfer)
        root.addStretch(1)

    def _refresh_claims(self):
        from src.pending_charges import default_ledger
        from src.pending_entry import pending_summary

        snapshot = default_ledger().snapshot()
        summary = pending_summary(snapshot)
        text = _tr(summary.zh, summary.en)
        self.pending_button.setText(text)
        self.pending_button.setAccessibleName(text)

    def _review_claims(self):
        from src.pending_review_ui import open_pending_review

        open_pending_review(self)
        self._refresh_claims()

    def _export_profiles(self):
        path, _ = QFileDialog.getSaveFileName(
            self, _tr("导出任务方案", "Export task profiles"), "ok-spa-profiles.json",
            "JSON (*.json)")
        if not path:
            return
        try:
            text = self._task.export_profiles_text()
            with open(path, "w", encoding="utf-8") as stream:
                stream.write(text)
        except Exception as exc:
            QMessageBox.warning(self, _tr("导出失败", "Export failed"), str(exc))

    def _import_profiles(self):
        path, _ = QFileDialog.getOpenFileName(
            self, _tr("导入任务方案", "Import task profiles"), "",
            "JSON (*.json)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as stream:
                text = stream.read()
            self._task.apply_import(text)
        except Exception as exc:
            QMessageBox.warning(self, _tr("导入失败", "Import failed"), str(exc))
            return
        self.update_config()
        self.value_changed.emit()

    def _save_named_profile(self):
        name, accepted = QInputDialog.getText(
            self, _tr("保存命名方案", "Save named profile"),
            _tr("方案名称（1–32 字）：", "Profile name (1-32 characters):"),
        )
        if not accepted or not str(name).strip():
            return
        from src.task_profiles import ProfileError

        legacy = self._task.config.get("Selected Profile", "A")
        plan_text = self._task.config.get("Plan " + str(legacy), "estate")
        try:
            try:
                self._task.save_named_profile(name, plan_text=plan_text)
            except ProfileError as exc:
                if "already exists" not in str(exc):
                    raise
                if QMessageBox.question(
                    self, _tr("覆盖命名方案", "Overwrite named profile"),
                    _tr("同名方案已存在，是否覆盖？", "A profile with this name exists. Overwrite it?"),
                ) != QMessageBox.StandardButton.Yes:
                    return
                self._task.save_named_profile(name, plan_text=plan_text, overwrite=True)
        except Exception as exc:
            QMessageBox.warning(self, _tr("保存失败", "Save failed"), str(exc))
            return
        self.update_config()
        self.value_changed.emit()

    def _apply_named_profile(self):
        try:
            names = self._task.named_profile_names()
        except Exception as exc:
            QMessageBox.warning(self, _tr("读取方案失败", "Load profiles failed"), str(exc))
            return
        if not names:
            QMessageBox.information(
                self, _tr("应用命名方案", "Apply named profile"),
                _tr("还没有已保存的命名方案。", "No saved named profiles yet."),
            )
            return
        selected = self._task.config.get("Selected Named Profile", "")
        index = names.index(selected) if selected in names else 0
        name, accepted = QInputDialog.getItem(
            self, _tr("应用命名方案", "Apply named profile"),
            _tr("选择方案：", "Choose a profile:"), names, index, False,
        )
        if not accepted or not name:
            return
        try:
            self._task.apply_named_profile(name)
        except Exception as exc:
            QMessageBox.warning(self, _tr("应用失败", "Apply failed"), str(exc))
            return
        self.update_config()
        self.value_changed.emit()

    def _delete_named_profile(self):
        try:
            names = self._task.named_profile_names()
        except Exception as exc:
            QMessageBox.warning(self, _tr("读取方案失败", "Load profiles failed"), str(exc))
            return
        if not names:
            return
        name, accepted = QInputDialog.getItem(
            self, _tr("删除命名方案", "Delete named profile"),
            _tr("选择要删除的方案：", "Choose a profile to delete:"), names, 0, False,
        )
        if not accepted or not name:
            return
        if QMessageBox.question(
            self, _tr("删除命名方案", "Delete named profile"),
            _tr(f"删除方案「{name}」？", f"Delete profile “{name}”?", f"刪除方案「{name}」？"),
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            self._task.delete_named_profile(name)
        except Exception as exc:
            QMessageBox.warning(self, _tr("删除失败", "Delete failed"), str(exc))
            return
        self.update_config()
        self.value_changed.emit()

    def showEvent(self, event):
        super().showEvent(event)
        if hasattr(self, "pending_button"):
            self._refresh_claims()

    @staticmethod
    def _object_name(key: str) -> str:
        return "taskSetting_" + "".join(char.lower() if char.isalnum() else "_" for char in key)

    @staticmethod
    def _is_zh() -> bool:
        return _tr("", "en") == ""

    def _label(self, spec: dict) -> str:
        return spec["zh"] if self._is_zh() else spec["en"]

    def _help_text(self, spec: dict) -> str:
        return spec["tip_zh"] if self._is_zh() else spec["tip_en"]

    def _disabled_reason(self, spec: dict) -> str:
        return spec["disabled_zh"] if self._is_zh() else spec["disabled_en"]

    def _requirement_met(self, spec: dict) -> bool:
        requirement = spec.get("requires")
        if requirement is None:
            return True
        key, expected = requirement
        return self._config_value(key) == expected

    def _sync_dependencies(self) -> None:
        """Project declarative field requirements onto the live controls."""
        for key, note in self._dependency_notes.items():
            spec = self._field_specs[key]
            widget = self.controls[key]
            cue = self._help_cues[key]
            title = self._label(spec)
            tip = self._help_text(spec)
            available = self._requirement_met(spec)
            widget.setEnabled(available)
            if available:
                note.clear()
                note.setAccessibleName("")
                note.hide()
                widget.setToolTip("")
                widget.setAccessibleName(title)
                cue.setToolTip(tip)
                cue.setAccessibleName(tip)
                continue
            reason = self._disabled_reason(spec)
            note.setText(reason)
            note.setAccessibleName(reason)
            note.show()
            widget.setToolTip(reason)
            widget.setAccessibleName(f"{title} — {reason}")
            help_text = merge_help(reason, tip)
            cue.setToolTip(help_text)
            cue.setAccessibleName(help_text)

    @staticmethod
    def _number(spec: dict, value) -> int | float:
        try:
            number = float(value)
        except (TypeError, ValueError):
            number = spec["minimum"]
        if spec["kind"] == "int":
            return int(round(number))
        return number

    def _config_value(self, key: str, fallback=None):
        config = getattr(self._task, "config", {}) or {}
        if key in config:
            return config[key]
        defaults = getattr(self._task, "default_config", {}) or {}
        return defaults.get(key, fallback)

    def update_config(self) -> None:
        """Reload all controls from the task config after a Reset."""
        if hasattr(self, "pending_button"):
            self._refresh_claims()
        was_loading = self._loading
        self._loading = True
        try:
            for spec in self._schema["fields"]:
                key = spec["key"]
                widget = self.controls[key]
                value = self._config_value(key)
                blocker = QSignalBlocker(widget)
                try:
                    if spec["kind"] == "bool":
                        widget.setChecked(bool(value))
                    elif spec["kind"] == "enum":
                        index = widget.findData(value)
                        if index < 0:
                            widget.addItem(str(value), value)
                            index = widget.count() - 1
                        widget.setCurrentIndex(index)
                    elif spec["kind"] == "text":
                        widget.setText("" if value is None else str(value))
                    else:
                        widget.setValue(self._number(spec, value))
                finally:
                    del blocker
        finally:
            self._loading = was_loading
        self._sync_dependencies()

    def _commit(self, key: str, value) -> None:
        if self._loading:
            return
        spec = self._field_specs[key]
        if not self._requirement_met(spec):
            # Disabled controls are not user-editable. If Qt code changes one
            # programmatically anyway, restore it from the saved config
            # instead of writing the dependent preference behind the user's back.
            self.update_config()
            return
        config = self._task.config
        if key in config and config[key] == value:
            return
        config[key] = value
        self._sync_dependencies()
        self.value_changed.emit()

    def _commit_text(self, key: str, widget: QLineEdit) -> None:
        if self._loading:
            return
        candidate = widget.text().strip()
        validator = getattr(self._task, "validate_config", None)
        if not candidate or (callable(validator) and validator(key, candidate)):
            blocker = QSignalBlocker(widget)
            try:
                current = self._config_value(key, "")
                widget.setText("" if current is None else str(current))
            finally:
                del blocker
            return
        self._commit(key, candidate)

class TrainingTaskSettings(QWidget):
    """Adapter around the same compact training control used by Daily Tasks."""

    value_changed = Signal()

    def __init__(self, task, parent=None):
        super().__init__(parent)
        self.setObjectName("scrollContents")
        self._task = task
        self.summary = TRAINING_SUMMARY_ZH if _tr("", "en") == "" else TRAINING_SUMMARY_EN
        self.is_empty = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.options = DailyTrainingOptions(task.config, self)
        self.options.set_editing_enabled(True)
        self.options.value_changed.connect(self.value_changed.emit)
        layout.addWidget(self.options)
        layout.addStretch(1)
        self.config_widgets = [self.options]

    def update_config(self) -> None:
        self.options.set_config(self._task.config)


def create_task_settings_panel(task, parent=None) -> QWidget | None:
    """Return a focused editor for a known built-in task, or None to keep ConfigForm."""
    if task is None:
        return None
    class_name = type(task).__name__
    if class_name == "AutoTrainingTask":
        return TrainingTaskSettings(task, parent)
    schema = TASK_SETTINGS.get(class_name)
    if schema is None:
        return None
    return CompactTaskSettings(task, schema, parent)
