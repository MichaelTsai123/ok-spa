"""Project-owned copy for ok-script's built-in settings views.

Task names and descriptions already have their own catalog.  The application
shell around them - Settings, Basic Options, Game Launch, App Launcher and the
Notification page - is owned by ok-script, so its English strings cannot be
edited in this repository's PO files.  This focused translator fills that gap
without changing config keys or stored values.

The interaction picker in the connection popover is the one exception that is
translated for every language: ok-script has no catalog entry for the
project-owned ``CursorSyncBackground`` backend, so its card would show only
the class name.  Those labels are project copy, Simplified or Traditional
Chinese for the matching UI and English for all other languages (ok-script
falls back to English as well).
"""

from __future__ import annotations

from PySide6.QtCore import QCoreApplication, QTranslator

from src.ui_text import uses_simplified_chinese_ui, uses_traditional_chinese_ui

# Static controls on settings_page.py.  The first block is its own QTranslator
# context; the remaining entries use ok-script's ``app`` context.
_SETTING_TAB_ZH = {
    "Use system setting": "跟随系统",
    "Light": "浅色",
    "Dark": "深色",
    "Application Theme": "应用主题",
    "Change the appearance of the application": "调整应用的外观",
    "Mica": "云母",
    "Acrylic": "亚克力",
    "None": "无",
    "Window Material": "窗口材质",
    "Mica tints the window with your wallpaper, Acrylic blurs what is behind it": (
        "云母会用壁纸为窗口着色，亚克力会模糊窗口后方的画面"
    ),
    "Language": "界面语言",
    "Set your preferred language": "选择你偏好的界面语言",
    "App Config": "应用设置",
}

_SETTING_TAB_TW = {
    'Use system setting': '跟隨系統',
    'Light': '淺色',
    'Dark': '深色',
    'Application Theme': '應用程式主題',
    'Change the appearance of the application': '調整應用程式的外觀',
    'Mica': '雲母',
    'Acrylic': '亞克力',
    'None': '無',
    'Window Material': '視窗材質',
    'Mica tints the window with your wallpaper, Acrylic blurs what is behind it': '雲母會用桌布為視窗著色，亞克力會模糊視窗後方的畫面',
    'Language': '介面語言',
    'Set your preferred language': '選擇你偏好的介面語言',
    'App Config': '應用程式設定',
}

_CONFIG_CARD_ZH = {
    "Reset Config": "恢复默认",
}

_CONFIG_CARD_TW = {
    'Reset Config': '還原預設值',
}

_LINKS_BAR_ZH = {
    "Download": "下载",
    "FAQ": "常见问题",
    "Share": "分享链接",
    "Sponsor": "赞助",
    "Share Link copied to clipboard": "分享链接已复制到剪贴板",
}

_LINKS_BAR_TW = {
    'Download': '下載',
    'FAQ': '常見問題',
    'Share': '分享連結',
    'Sponsor': '贊助',
    'Share Link copied to clipboard': '分享連結已複製到剪貼簿',
}

_APP_ZH = {
    # Option names, group headings and descriptions.
    "App Config": "应用设置",
    "Basic Options": "基础选项",
    "Notification": "通知",
    "Game Launch": "游戏启动",
    "App Launcher": "应用启动器",
    "Configure the app launcher": "配置应用启动器",
    "Game": "游戏",
    "Tasks": "任务",
    "Daily Tasks": "日常任务",
    "Application": "应用",
    "Shortcuts": "快捷方式",
    "Developer": "开发者",
    "Blur": "模糊",
    "Other": "其他",
    # Notification provider headings added by src.ui_polish.
    "System Tray": "系统托盘",
    "Bark": "Bark 推送",
    "Discord": "Discord 推送",
    "Telegram": "Telegram 推送",
    "WeCom": "企业微信",
    "QQ Bot": "QQ 机器人",
    "PushPlus": "PushPlus 推送",
    "ntfy": "ntfy 推送",
    "SMTP Email": "SMTP 邮件",
    "Desktop Clients (Unstable)": "桌面客户端（不稳定）",
    "Choose where notifications are delivered. Notifications always appear in the app; enable any additional providers you want to receive them.": (
        "选择通知的接收方式。应用内始终会显示通知；可按需开启其他接收渠道。"
    ),
    "Game Path": "游戏路径",
    "Auto Start When Game Window Is Ready": "游戏窗口就绪时自动启动",
    "Auto Start {app_name}": "随 {app_name} 自动启动",
    "Auto Update": "自动更新",
    "Launcher": "启动器",
    "Open Launcher": "打开启动器",
    "Start the launcher automatically when you sign in": "登录系统时自动启动启动器",
    "Choose how the launcher installs updates": "选择启动器安装更新的方式",
    "Open the app launcher to manage updates": "打开启动器以管理更新",
    "Manual Update": "手动更新",
    "Automatic Update(Release Only)": "自动更新（仅正式版）",
    "Automatic Update (Pre-release)": "自动更新（含预发布版）",
    # Screenshot privacy: project-owned option shown inside ok-script's page.
    "Screenshot Privacy": "截图隐私",
    # Game OCR language: project-owned option shown inside ok-script's page.
    "Game Language": "游戏语言",
    "Game Interface Language": "游戏界面语言",
    "Auto": "自动",
    "Simplified Chinese": "简体中文",
    "English": "英文",
    "Extra English OCR Terms": "补充英文 OCR 词条",
    "Language shown by the game interface for OCR recognition. Auto (default) keeps Simplified Chinese behavior and also translates recognized English OCR words; Simplified Chinese disables English OCR translation; English enables English OCR fallbacks for login, map travel, training lists and daily menus. English template areas without calibrated English screenshots still stop without sending input.": (
        "游戏界面显示语言（仅用于 OCR 识别）。自动（默认）保持简体中文行为，并额外把识别到的英文词条翻译成简中规范词；简体中文关闭英文 OCR 翻译；英文启用登录、地图传送、历练列表与日常菜单等英文 OCR 回退。尚未校准英文截图的模板流程仍会停止且不发送输入。"
    ),
    "Optional extra English OCR mappings, one per line as \"English text = Simplified Chinese canonical text\". They are merged after the built-in vocabulary and are useful for uncalibrated game prompts; no game input or settings are changed.": (
        "可选的补充英文 OCR 映射，每行一条，格式为“英文文本 = 简中规范文本”。在内置词表之后合并，适合尚未校准的游戏提示；不会更改游戏输入或设置。"
    ),

    "When enabled, the UID in auto-saved, click, manual, and MCP screenshots and in images sent by notifications is covered with solid black. Game recognition still uses the original image. Only a confirmed 16:9 view without dark edge bands uses the fixed UID box; other layouts are replaced with a blank placeholder so a shifted UID cannot leak. Template captures, logs, and reports are not masked; do not share unmasked template-capture images.": (
        "开启后，自动截图、点击截图、手动截图、MCP 截图以及通知外发的图片中的 UID 会用黑色纯色遮挡；游戏识别仍使用原始画面。仅当画面确认为 16:9 且四边没有暗色留边时，才按固定 UID 区域遮挡；其他布局会保存为空白占位图，避免 UID 偏移后漏遮。模板采集、日志和报告不会打码，请勿公开未打码的模板采集图片。"
    ),
    "Mask Private Info in Screenshots": "在截图中遮挡隐私信息",
    # Optional read-only task log overlay.
    "Log Overlay": "日志小窗",
    "Show Read-only Task Log Overlay (F8)": "显示只读任务日志小窗（F8）",
    "Off by default. When enabled, a read-only panel shows recent user-facing task log messages in a floating window over the game and ok-spa, so logs stay visible during one-click daily runs. It ignores mouse input and never takes focus. Press F8 to toggle it; while it is on, F8 is reserved by ok-spa. The panel hides when the game window is minimized or unavailable.": (
        "默认关闭。开启后在游戏与 ok-spa 窗口上方显示只读浮窗，展示最近的任务日志，一键日常运行时也能看到；鼠标点击会穿透，不会抢占焦点。按 F8 可切换，开启期间 F8 由 ok-spa 占用；游戏窗口最小化或不可用时自动隐藏。"
    ),
    # Basic options: groups and fields.
    "Auto Start Game When App Starts": "启动应用时自动启动游戏",
    "Exit App when Game Exits": "游戏退出时同时退出应用",
    "Auto Resize Game Window": "自动调整游戏窗口大小",
    "Mute Game while in Background": "游戏切到后台时静音",
    "Launch with DX11": "使用 DX11 启动游戏",
    "Start/Stop": "启动/停止",
    "HotKey": "快捷键",
    "Trigger Interval": "触发间隔",
    "Increase Delay between Trigger Tasks to Reduce CPU/GPU Usage(Milliseconds)": (
        "增加触发任务之间的间隔，以降低 CPU/GPU 占用（毫秒）"
    ),
    "Minimize Window to System Tray when Closing": "关闭窗口时最小化到系统托盘",
    "Kill Launcher After Start": "启动游戏后关闭启动器",
    "Create Start Menu Shortcut": "创建开始菜单快捷方式",
    "Create or update the Start Menu shortcut when the app starts": "应用启动时创建或更新开始菜单快捷方式",
    "Create Desktop Shortcut": "创建桌面快捷方式",
    "Create or update the Desktop shortcut when the app starts": "应用启动时创建或更新桌面快捷方式",
    "Enable MCP Server": "启用 MCP 服务器",
    "Allow local coding agents to control this app and run Python code": "允许本机编码代理控制此应用并运行 Python 代码",
    "Enable Blur": "启用模糊",
    "Blur Algorithm": "模糊算法",
    "Blur Interval": "模糊间隔",
    "Resize Game Window To": "调整游戏窗口为",
    "Only When Unsupported": "仅在不受支持时",
    "Size the game window is resized to and kept at after the game starts. The --resize command line argument overrides it": (
        "游戏启动后将窗口调整为并保持为该尺寸；--resize 命令行参数会覆盖此设置"
    ),
    "Blur Game UID etc to enhance OLED life": "模糊游戏 UID 等内容，延长 OLED 屏幕寿命",
    "Method used to obscure configured areas": "遮挡已配置区域的方式",
    "Seconds between processed overlay updates": "遮罩处理更新的间隔秒数",
    "None": "无",
    "Inpaint": "图像修复",
    # Notification providers and fields.
    "System Notification": "系统通知",
    "Show notifications using the Windows system tray": "通过 Windows 系统托盘显示通知",
    "Bark Notification": "Bark 通知",
    "Send notifications through the Bark iOS app": "通过 Bark iOS 应用发送通知",
    "Bark Server URL": "Bark 服务器地址",
    "Bark server URL; do not change unless needed": "Bark 服务器地址；非必要请勿修改",
    "Bark Device Key": "Bark 设备密钥",
    "Device key registered in the Bark app": "在 Bark 应用中注册的设备密钥",
    "Bark Group": "Bark 分组",
    "Notification group; leave empty to send without a group": "通知分组；留空则不分组发送",
    "Bark Icon": "Bark 图标",
    "Notification icon URL; leave empty to use the app default icon": "通知图标地址；留空则使用应用默认图标",
    "Bark Sound": "Bark 提示音",
    "Ringtone name; leave empty to use the app default": "提示音名称；留空则使用应用默认提示音",
    "Bark Level": "Bark 通知级别",
    "Normal: display immediately and wake the screen\nPassive: notification list only\nTime Sensitive: show during Focus\nCritical: sound even in silent mode": (
        "正常：立即显示并点亮屏幕\n被动：仅显示在通知列表中\n时效性：专注模式下仍显示\n紧急：静音模式下也会响铃"
    ),
    "Bark URL": "Bark 跳转链接",
    "Link to open when the notification is tapped": "点击通知时打开的链接",
    "Bark Archive": "Bark 历史记录",
    "Whether to save notifications in Bark history": "是否将通知保存到 Bark 历史记录",
    "Discord Notification": "Discord 通知",
    "Send notifications to a Discord webhook": "通过 Discord Webhook 发送通知",
    "Discord Webhook": "Discord Webhook 地址",
    "Discord channel webhook URL": "Discord 频道 Webhook 地址",
    "Telegram Notification": "Telegram 通知",
    "Send notifications through the Telegram Bot API": "通过 Telegram Bot API 发送通知",
    "Telegram Bot Token": "Telegram 机器人令牌",
    "Telegram bot token from BotFather": "从 BotFather 获取的 Telegram 机器人令牌",
    "Telegram Chat ID": "Telegram 会话 ID",
    "Telegram user, group, or channel chat ID": "Telegram 用户、群组或频道的会话 ID",
    "Enterprise WeChat Webhook Notification": "企业微信 Webhook 通知",
    "Send notifications through an Enterprise WeChat group bot": "通过企业微信群机器人发送通知",
    "Enterprise WeChat Webhook URL": "企业微信 Webhook 地址",
    "Enterprise WeChat group bot webhook URL": "企业微信群机器人 Webhook 地址",
    "QQ Bot API Notification": "QQ 机器人通知",
    "Send notifications through the QQ Guild Bot API": "通过 QQ 频道 Bot API 发送通知",
    "QQ Bot API App ID": "QQ 机器人 App ID",
    "QQ Bot application ID": "QQ 机器人应用 ID",
    "QQ Bot API Token": "QQ 机器人令牌",
    "QQ Bot application token": "QQ 机器人应用令牌",
    "QQ Bot API Channel ID": "QQ 频道 ID",
    "QQ channel ID to receive notifications": "接收通知的 QQ 频道 ID",
    "PushPlus Notification": "PushPlus 通知",
    "Send notifications through PushPlus (pushplus.plus)": "通过 PushPlus（pushplus.plus）发送通知",
    "PushPlus Token": "PushPlus 令牌",
    "User or message token from pushplus.plus": "pushplus.plus 的用户令牌或消息令牌",
    "PushPlus Topic": "PushPlus 群组编码",
    "Optional group code; leave empty to send only to yourself": "可选群组编码；留空则仅发送给自己",
    "ntfy Notification": "ntfy 通知",
    "Send notifications through ntfy (ntfy.sh or a self-hosted server)": "通过 ntfy（ntfy.sh 或自建服务器）发送通知",
    "ntfy Topic URL": "ntfy 主题地址",
    "Full topic URL, e.g. https://ntfy.sh/your-topic": "完整主题地址，例如 https://ntfy.sh/your-topic",
    "ntfy Access Token": "ntfy 访问令牌",
    "Optional access token; leave empty for public topics": "可选访问令牌；公开主题请留空",
    "SMTP Notification": "SMTP 邮件通知",
    "Send notifications through an SMTP email server": "通过 SMTP 邮件服务器发送通知",
    "SMTP Host": "SMTP 服务器",
    "SMTP server address (e.g. smtp.qq.com)": "SMTP 服务器地址（例如 smtp.qq.com）",
    "SMTP Port": "SMTP 端口",
    "SMTP server port (587 or 465)": "SMTP 服务器端口（587 或 465）",
    "SMTP Username": "SMTP 用户名",
    "Username for SMTP authentication (your own email address)": "用于 SMTP 验证的用户名（填写自己的邮箱地址）",
    "SMTP Password": "SMTP 密码",
    "Get an authorization code from your email settings": "在邮箱设置中获取的授权码",
    "SMTP Use TLS": "启用 SMTP TLS",
    "Enable TLS encryption (STARTTLS for 587, SMTPS for 465)": (
        "启用 TLS 加密（587 使用 STARTTLS，465 使用 SMTPS）"
    ),
    "SMTP Default Sender": "默认发件人",
    "Sender email address": "发件人邮箱地址",
    "SMTP Default Recipient": "默认收件人",
    "Recipient email address(es), comma-separated": "收件人邮箱地址（多个地址用逗号分隔）",
    "QQ Desktop Notification (Not Reliable)": "QQ 桌面通知（不稳定）",
    "Requires the local QQ client window to be open and running": "需要本地 QQ 客户端窗口已打开并运行",
    "QQ Desktop Nickname": "QQ 接收人昵称",
    "Exact QQ contact nickname": "QQ 联系人的完整昵称",
    "WeChat Desktop Notification (Not Reliable)": "微信桌面通知（不稳定）",
    "Requires the local WeChat client window to be open and running": "需要本地微信客户端窗口已打开并运行",
    "WeChat Desktop Nickname": "微信接收人昵称",
    "Exact WeChat contact nickname": "微信联系人的完整昵称",
    # Stored enum values and choice labels shown in dropdowns.
    "App Default": "应用默认",
    "Save": "保存",
    "Do Not Save": "不保存",
    "active": "正常",
    "passive": "被动",
    "timeSensitive": "时效性",
    "critical": "紧急",
}

_APP_TW = {
    'App Config': '應用程式設定',
    'Basic Options': '基本選項',
    'Notification': '通知',
    'Game Launch': '遊戲啟動',
    'App Launcher': '應用程式啟動器',
    'Configure the app launcher': '設定應用程式啟動器',
    'Game': '遊戲',
    'Tasks': '任務',
    'Daily Tasks': '日常任務',
    'Application': '應用程式',
    'Shortcuts': '捷徑',
    'Developer': '開發者',
    'Blur': '模糊',
    'Other': '其他',
    'System Tray': '系統匣',
    'Bark': 'Bark 推播',
    'Discord': 'Discord 推播',
    'Telegram': 'Telegram 推播',
    'WeCom': '企業微信',
    'QQ Bot': 'QQ 機器人',
    'PushPlus': 'PushPlus 推播',
    'ntfy': 'ntfy 推播',
    'SMTP Email': 'SMTP 電子郵件',
    'Desktop Clients (Unstable)': '桌面用戶端（不穩定）',
    'Choose where notifications are delivered. Notifications always appear in the app; enable any additional providers you want to receive them.': '選擇通知的接收方式。應用程式內始終會顯示通知；可依需求開啟其他接收方式。',
    'Game Path': '遊戲路徑',
    'Auto Start When Game Window Is Ready': '遊戲視窗就緒時自動啟動',
    'Auto Start {app_name}': '隨 {app_name} 一同自動啟動',
    'Auto Update': '自動更新',
    'Launcher': '啟動器',
    'Open Launcher': '開啟啟動器',
    'Start the launcher automatically when you sign in': '登入時自動啟動啟動器',
    'Choose how the launcher installs updates': '選擇啟動器安裝更新的方式',
    'Open the app launcher to manage updates': '開啟啟動器以管理更新',
    'Manual Update': '手動更新',
    'Automatic Update(Release Only)': '自動更新（僅正式版）',
    'Automatic Update (Pre-release)': '自動更新（含預先發行版）',
    'Screenshot Privacy': '截圖隱私',
    'Game Language': '遊戲語言',
    'Game Interface Language': '遊戲介面語言',
    'Auto': '自動',
    'Simplified Chinese': '簡體中文',
    'English': '英文',
    'Extra English OCR Terms': '補充英文 OCR 詞條',
    'Language shown by the game interface for OCR recognition. Auto (default) keeps Simplified Chinese behavior and also translates recognized English OCR words; Simplified Chinese disables English OCR translation; English enables English OCR fallbacks for login, map travel, training lists and daily menus. English template areas without calibrated English screenshots still stop without sending input.': '遊戲介面顯示語言（僅用於 OCR 辨識）。自動（預設）維持簡體中文行為，並額外將辨識到的英文詞條轉換為簡體中文標準詞彙；簡體中文會關閉英文 OCR 翻譯；英文會啟用登入、地圖傳送、歷練清單與日常選單等英文 OCR 備援。尚未以英文截圖校正的模板流程仍會停止，且不會傳送任何輸入。',
    'Optional extra English OCR mappings, one per line as "English text = Simplified Chinese canonical text". They are merged after the built-in vocabulary and are useful for uncalibrated game prompts; no game input or settings are changed.': '選用的補充英文 OCR 對應，每行一項，格式為「英文文字 = 簡體中文標準文字」。會在內建詞彙表之後合併，適合尚未校正的遊戲提示；不會更改遊戲輸入或設定。',
    'When enabled, the UID in auto-saved, click, manual, and MCP screenshots and in images sent by notifications is covered with solid black. Game recognition still uses the original image. Only a confirmed 16:9 view without dark edge bands uses the fixed UID box; other layouts are replaced with a blank placeholder so a shifted UID cannot leak. Template captures, logs, and reports are not masked; do not share unmasked template-capture images.': '開啟後，自動截圖、點選截圖、手動截圖、MCP 截圖以及透過通知傳送的圖片中，UID 會以純黑色遮蔽；遊戲辨識仍使用原始畫面。僅當畫面確認為 16:9 且四邊沒有暗色邊帶時，才依固定 UID 區域遮蔽；其他版面配置會改為儲存空白替代圖，避免 UID 位置偏移後外洩。模板擷取、記錄檔和報告不會遮蔽，請勿公開未遮蔽的模板擷取圖片。',
    'Mask Private Info in Screenshots': '在截圖中遮蔽隱私資訊',
    'Log Overlay': '日誌浮動視窗',
    'Show Read-only Task Log Overlay (F8)': '顯示唯讀任務日誌浮動視窗（F8）',
    'Off by default. When enabled, a read-only panel shows recent user-facing task log messages in a floating window over the game and ok-spa, so logs stay visible during one-click daily runs. It ignores mouse input and never takes focus. Press F8 to toggle it; while it is on, F8 is reserved by ok-spa. The panel hides when the game window is minimized or unavailable.': '預設關閉。開啟後，會在遊戲與 ok-spa 視窗上方顯示唯讀浮動視窗，呈現最近的任務日誌，讓一鍵日常執行時也能查看；滑鼠點擊會穿透，不會搶走焦點。按 F8 可切換顯示，開啟期間 F8 由 ok-spa 保留使用；遊戲視窗最小化或無法使用時會自動隱藏。',
    'Auto Start Game When App Starts': '啟動應用程式時自動啟動遊戲',
    'Exit App when Game Exits': '遊戲退出時同時退出應用程式',
    'Auto Resize Game Window': '自動調整遊戲視窗大小',
    'Mute Game while in Background': '遊戲切到背景時靜音',
    'Launch with DX11': '使用 DX11 啟動遊戲',
    'Start/Stop': '啟動/停止',
    'HotKey': '快捷鍵',
    'Trigger Interval': '觸發間隔',
    'Increase Delay between Trigger Tasks to Reduce CPU/GPU Usage(Milliseconds)': '增加觸發任務之間的間隔，以降低 CPU/GPU 使用量（毫秒）',
    'Minimize Window to System Tray when Closing': '關閉視窗時最小化至系統匣',
    'Kill Launcher After Start': '啟動遊戲後關閉啟動器',
    'Create Start Menu Shortcut': '建立開始選單捷徑',
    'Create or update the Start Menu shortcut when the app starts': '應用程式啟動時建立或更新開始選單捷徑',
    'Create Desktop Shortcut': '建立桌面捷徑',
    'Create or update the Desktop shortcut when the app starts': '應用程式啟動時建立或更新桌面捷徑',
    'Enable MCP Server': '啟用 MCP 伺服器',
    'Allow local coding agents to control this app and run Python code': '允許本機程式開發代理控制此應用程式並執行 Python 程式碼',
    'Enable Blur': '啟用模糊',
    'Blur Algorithm': '模糊演算法',
    'Blur Interval': '模糊間隔',
    'Resize Game Window To': '調整遊戲視窗大小為',
    'Only When Unsupported': '僅在不受支援時',
    'Size the game window is resized to and kept at after the game starts. The --resize command line argument overrides it': '遊戲啟動後，視窗會調整並維持為此尺寸；--resize 命令列參數會覆寫此設定',
    'Blur Game UID etc to enhance OLED life': '模糊遊戲 UID 等內容，延長 OLED 螢幕壽命',
    'Method used to obscure configured areas': '遮蔽已設定區域的方式',
    'Seconds between processed overlay updates': '每次遮罩更新處理之間的秒數',
    'None': '無',
    'Inpaint': '影像修復',
    'System Notification': '系統通知',
    'Show notifications using the Windows system tray': '透過 Windows 系統匣顯示通知',
    'Bark Notification': 'Bark 通知',
    'Send notifications through the Bark iOS app': '透過 Bark iOS 應用程式傳送通知',
    'Bark Server URL': 'Bark 伺服器網址',
    'Bark server URL; do not change unless needed': 'Bark 伺服器網址；非必要請勿修改',
    'Bark Device Key': 'Bark 裝置金鑰',
    'Device key registered in the Bark app': '在 Bark 應用程式中註冊的裝置金鑰',
    'Bark Group': 'Bark 群組',
    'Notification group; leave empty to send without a group': '通知群組；留空則不指定群組傳送',
    'Bark Icon': 'Bark 圖示',
    'Notification icon URL; leave empty to use the app default icon': '通知圖示網址；留空則使用應用程式預設圖示',
    'Bark Sound': 'Bark 提示音',
    'Ringtone name; leave empty to use the app default': '提示音名稱；留空則使用應用程式預設提示音',
    'Bark Level': 'Bark 通知等級',
    'Normal: display immediately and wake the screen\nPassive: notification list only\nTime Sensitive: show during Focus\nCritical: sound even in silent mode': '正常：立即顯示並點亮螢幕\\n被動：僅顯示在通知清單中\\n時效性：專注模式下仍顯示\\n緊急：靜音模式下也會響鈴',
    'Bark URL': 'Bark 開啟連結',
    'Link to open when the notification is tapped': '點選通知時開啟的連結',
    'Bark Archive': 'Bark 歷史紀錄',
    'Whether to save notifications in Bark history': '是否將通知儲存到 Bark 歷史紀錄',
    'Discord Notification': 'Discord 通知',
    'Send notifications to a Discord webhook': '透過 Discord Webhook 傳送通知',
    'Discord Webhook': 'Discord Webhook 網址',
    'Discord channel webhook URL': 'Discord 頻道 Webhook 網址',
    'Telegram Notification': 'Telegram 通知',
    'Send notifications through the Telegram Bot API': '透過 Telegram Bot API 傳送通知',
    'Telegram Bot Token': 'Telegram 機器人權杖',
    'Telegram bot token from BotFather': '從 BotFather 取得的 Telegram 機器人權杖',
    'Telegram Chat ID': 'Telegram 聊天室 ID',
    'Telegram user, group, or channel chat ID': 'Telegram 使用者、群組或頻道的聊天室 ID',
    'Enterprise WeChat Webhook Notification': '企業微信 Webhook 通知',
    'Send notifications through an Enterprise WeChat group bot': '透過企業微信群組機器人傳送通知',
    'Enterprise WeChat Webhook URL': '企業微信 Webhook 網址',
    'Enterprise WeChat group bot webhook URL': '企業微信群組機器人 Webhook 網址',
    'QQ Bot API Notification': 'QQ 機器人通知',
    'Send notifications through the QQ Guild Bot API': '透過 QQ 頻道 Bot API 傳送通知',
    'QQ Bot API App ID': 'QQ 機器人 App ID',
    'QQ Bot application ID': 'QQ 機器人應用程式 ID',
    'QQ Bot API Token': 'QQ 機器人權杖',
    'QQ Bot application token': 'QQ 機器人應用程式權杖',
    'QQ Bot API Channel ID': 'QQ 頻道 ID',
    'QQ channel ID to receive notifications': '接收通知的 QQ 頻道 ID',
    'PushPlus Notification': 'PushPlus 通知',
    'Send notifications through PushPlus (pushplus.plus)': '透過 PushPlus（pushplus.plus）傳送通知',
    'PushPlus Token': 'PushPlus 權杖',
    'User or message token from pushplus.plus': 'pushplus.plus 的使用者權杖或訊息權杖',
    'PushPlus Topic': 'PushPlus 群組代碼',
    'Optional group code; leave empty to send only to yourself': '選填群組代碼；留空則只傳送給自己',
    'ntfy Notification': 'ntfy 通知',
    'Send notifications through ntfy (ntfy.sh or a self-hosted server)': '透過 ntfy（ntfy.sh 或自行架設的伺服器）傳送通知',
    'ntfy Topic URL': 'ntfy 主題網址',
    'Full topic URL, e.g. https://ntfy.sh/your-topic': '完整主題網址，例如 https://ntfy.sh/your-topic',
    'ntfy Access Token': 'ntfy 存取權杖',
    'Optional access token; leave empty for public topics': '選填存取權杖；公開主題請留空',
    'SMTP Notification': 'SMTP 電子郵件通知',
    'Send notifications through an SMTP email server': '透過 SMTP 電子郵件伺服器傳送通知',
    'SMTP Host': 'SMTP 伺服器',
    'SMTP server address (e.g. smtp.qq.com)': 'SMTP 伺服器位址（例如 smtp.qq.com）',
    'SMTP Port': 'SMTP 連接埠',
    'SMTP server port (587 or 465)': 'SMTP 伺服器連接埠（587 或 465）',
    'SMTP Username': 'SMTP 使用者名稱',
    'Username for SMTP authentication (your own email address)': '用於 SMTP 驗證的使用者名稱（請填寫自己的電子郵件地址）',
    'SMTP Password': 'SMTP 密碼',
    'Get an authorization code from your email settings': '在電子郵件設定中取得的授權碼',
    'SMTP Use TLS': '啟用 SMTP TLS',
    'Enable TLS encryption (STARTTLS for 587, SMTPS for 465)': '啟用 TLS 加密（587 使用 STARTTLS，465 使用 SMTPS）',
    'SMTP Default Sender': '預設寄件者',
    'Sender email address': '寄件者電子郵件地址',
    'SMTP Default Recipient': '預設收件者',
    'Recipient email address(es), comma-separated': '收件者電子郵件地址（多個地址以逗號分隔）',
    'QQ Desktop Notification (Not Reliable)': 'QQ 桌面通知（不穩定）',
    'Requires the local QQ client window to be open and running': '需要本機 QQ 用戶端視窗已開啟並執行',
    'QQ Desktop Nickname': 'QQ 接收者暱稱',
    'Exact QQ contact nickname': 'QQ 聯絡人的完整暱稱',
    'WeChat Desktop Notification (Not Reliable)': '微信桌面通知（不穩定）',
    'Requires the local WeChat client window to be open and running': '需要本機微信用戶端視窗已開啟並執行',
    'WeChat Desktop Nickname': '微信接收者暱稱',
    'Exact WeChat contact nickname': '微信聯絡人的完整暱稱',
    'App Default': '依應用程式預設',
    'Save': '儲存',
    'Do Not Save': '不儲存',
    'active': '正常',
    'passive': '被動',
    'timeSensitive': '時效性',
    'critical': '緊急',
}

_TEXT_BY_CONTEXT = {
    "SettingTab": _SETTING_TAB_ZH,
    "ConfigCard": _CONFIG_CARD_ZH,
    "LinksBar": _LINKS_BAR_ZH,
    "app": _APP_ZH,
}

_TEXT_BY_CONTEXT_TW = {
    "SettingTab": _SETTING_TAB_TW,
    "ConfigCard": _CONFIG_CARD_TW,
    "LinksBar": _LINKS_BAR_TW,
    "app": _APP_TW,
}

#: ok-script's connection popover renders every interaction method as a card:
#: ``_t("SelectInteractionListView", name)`` is split on " - " into a title and
#: a description.  Project-owned backends are not in ok-script's catalog, so
#: their short label lives here.
_INTERACTION_LABELS = {
    "CursorSyncBackground": (
        "CursorSyncBackground - 后台，实验性，兼容性待确认",
        "CursorSyncBackground - Background, experimental, compatibility unconfirmed",
        "CursorSyncBackground - 背景，實驗性，相容性待確認",
    ),
}


def _interaction_label(source_text):
    """Return the ``title - description`` card label for a project interaction."""
    label = _INTERACTION_LABELS.get(source_text)
    if label is None:
        return None
    if uses_simplified_chinese_ui():
        return label[0]
    if uses_traditional_chinese_ui():
        return label[2]
    return label[1]


class _AppUiTranslator(QTranslator):
    """Translate ok-script shell strings and the project interaction cards."""

    def translate(self, context, sourceText, disambiguation=None, n=-1):
        if context == "SelectInteractionListView":
            return _interaction_label(sourceText)
        if uses_simplified_chinese_ui():
            tables = _TEXT_BY_CONTEXT
        elif uses_traditional_chinese_ui():
            tables = _TEXT_BY_CONTEXT_TW
        else:
            return None
        text = tables.get(context, {}).get(sourceText)
        if not text and tables is _TEXT_BY_CONTEXT_TW:
            # A shell string added after the Traditional table was written
            # still reads better in Simplified Chinese than in English.
            text = _TEXT_BY_CONTEXT.get(context, {}).get(sourceText)
        return text if text and text != sourceText else None

    def isEmpty(self) -> bool:
        return False


_ui_translator: _AppUiTranslator | None = None
_ui_translator_app = None


def install_app_ui_i18n():
    """Install the settings translator once for the current QApplication."""
    global _ui_translator, _ui_translator_app
    app = QCoreApplication.instance()
    if app is None:
        return None
    if _ui_translator is not None and _ui_translator_app is app:
        return _ui_translator
    translator = _AppUiTranslator(app)
    app.installTranslator(translator)
    _ui_translator = translator
    _ui_translator_app = app
    return translator
