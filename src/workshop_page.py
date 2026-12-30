"""Workshop page and UI-independent catalog/community controller.

The page browses an explicitly configured workshop service, validates
downloads, and delegates install/update/uninstall to the public ok-script
3.0.31 plugin entry points (through :mod:`src.workshop_install`).  Optional
workshop accounts provide likes, favorites, subscriptions, ratings, comments
and submissions; all write actions are confirmed and failures keep existing
state.  There is no built-in service address.
"""

from __future__ import annotations

import gettext
import logging
import os
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QSizePolicy, QTextBrowser, QTextEdit,
    QVBoxLayout, QWidget,
)

from ok.ui.qt.kit import Button, Card, Label
from ok.ui.qt.widget.CustomTab import CustomTab

from src.ui_text import (
    traditional_chinese_text,
    uses_simplified_chinese_ui,
    uses_traditional_chinese_ui,
)
from src.axis import model as axis_model
from src.workshop_client import (
    Client, NotFoundError, PLUGIN_KIND, Work, WorkshopError, parse_share_code,
)
from src.workshop_install import (
    WorkshopInstaller, github_import_assets, github_import_plugin, import_local_plugin,
)
from src.workshop_axis import KIND as AXIS_KIND, SCHEMA as AXIS_SCHEMA, save as save_axis_payload

logger = logging.getLogger(__name__)

ENV_ORIGIN = "OK_SPA_WORKSHOP_URL"
_I18N_DIR = Path(__file__).resolve().parent.parent / "i18n"


@lru_cache(maxsize=8)
def _load_catalog(locale: str, mtime_ns: int, size: int):
    del mtime_ns, size
    path = _I18N_DIR / locale / "LC_MESSAGES" / "ok.mo"
    with path.open("rb") as stream:
        return gettext.GNUTranslations(stream)


def _catalog_text(locale: str, msgid: str) -> str:
    path = _I18N_DIR / locale / "LC_MESSAGES" / "ok.mo"
    try:
        stat = path.stat()
        catalog = _load_catalog(locale, stat.st_mtime_ns, stat.st_size)
        return catalog.gettext(msgid)
    except (OSError, EOFError, ValueError):
        return msgid


def _tr(zh: str, en: str, zh_tw: str | None = None) -> str:
    if uses_traditional_chinese_ui():
        if zh_tw is not None:
            return zh_tw
        translated = _catalog_text("zh_TW", zh)
        if translated and translated != zh:
            return translated
        return traditional_chinese_text(zh, en)
    locale = "zh_CN" if uses_simplified_chinese_ui() else "en_US"
    translated = _catalog_text(locale, zh)
    if locale == "zh_CN":
        return translated if translated and any("\u4e00" <= char <= "\u9fff" for char in translated) else zh
    if translated and translated != zh:
        return translated
    return en


def configured_origin() -> str:
    """Return the explicitly configured workshop origin, or '' if unset.

    There is deliberately no built-in default endpoint.  Users who self-host
    a workshop service set ``OK_SPA_WORKSHOP_URL`` (HTTPS or loopback HTTP).
    """
    return os.environ.get(ENV_ORIGIN, "").strip()


def _status_label(status: str) -> str:
    return {
        "published": _tr("已发布", "Published"),
        "pending": _tr("审核中", "Pending review"),
        "withdrawn": _tr("已下架", "Withdrawn"),
        "rejected": _tr("未通过审核", "Rejected"),
    }.get(status, status)


def _kind_label(kind: str, schema: int) -> str:
    if (kind, schema) == (PLUGIN_KIND, 1):
        return _tr("插件", "Plugin")
    if (kind, schema) == (AXIS_KIND, AXIS_SCHEMA):
        return _tr("战斗轴（只读数据）", "Battle axis (read-only data)")
    return f"{kind}/{schema}"


def _config_version() -> str:
    try:
        from src.config import version
        return str(version)
    except Exception:  # pragma: no cover - the app always has configuration
        return ""


class WorkshopController:
    """UI-independent workshop state; synchronous and safe to test directly."""

    def __init__(self, *, client: Client | None = None, installer: WorkshopInstaller | None = None,
                 app_version: str | None = None, github_session=None, axis_store=None):
        self.client = client
        self.installer = installer
        self.github_session = github_session
        self.axis_store = axis_store
        if app_version is None:
            app_version = getattr(client, "app_version", None) or getattr(installer, "app_version", None)
        self.app_version = str(app_version) if app_version else _config_version()
        self.items: tuple[Work, ...] = ()
        self.loaded = False
        self.stale = False
        self.error = ""
        self.login = ""
        self.meta_info: dict = {}
        self.comments: dict[int, tuple] = {}
        self.detail_versions: dict[int, tuple[Work, ...]] = {}
        self._installed: dict[str, dict] = {}
        self._updates: dict[str, Work] = {}
        self._pending: dict[str, dict] = {}

    @property
    def origin(self) -> str:
        return getattr(self.client, "origin", "") or ""

    # -- installed state ---------------------------------------------------
    def installed_entries(self) -> dict[str, dict]:
        return dict(self._installed)

    def pending_changes(self) -> dict[str, dict]:
        return dict(self._pending)

    def installed_entry(self, namespace: str | None) -> dict | None:
        return self._installed.get(namespace) if namespace else None

    def update_candidate(self, namespace: str | None) -> Work | None:
        return self._updates.get(namespace) if namespace else None

    def refresh_installed(self) -> dict[str, dict]:
        if self.installer is None:
            self._installed = {}
            self._updates = {}
            self._pending = {}
            return {}
        try:
            self._installed = self.installer.installed_entries()
            self._pending = self.installer.pending_changes()
            works = [work for work in self.items if work.is_plugin and work.status == "published"]
            self._updates = self.installer.update_candidates(works) if works else {}
        except Exception as error:  # a broken import folder must not blank the catalog
            logger.warning("Could not read installed workshop plugins: %s", error)
            self._installed = {}
            self._updates = {}
            self._pending = {}
        return dict(self._installed)

    # -- catalog -----------------------------------------------------------
    def _require_client(self) -> Client:
        if self.client is None:
            raise WorkshopError(_tr(
                "未配置工坊服务地址。请把环境变量 OK_SPA_WORKSHOP_URL 设置为你信任的 HTTPS 服务或本机回环地址。",
                "No workshop service is configured. Set OK_SPA_WORKSHOP_URL to a trusted HTTPS service or a loopback address.",
            ))
        return self.client

    def refresh(self, tab: str = "all") -> tuple[tuple[Work, ...], str]:
        client = self._require_client()
        try:
            items, login = client.listing(tab)
        except WorkshopError as error:
            self.stale = bool(self.items)
            self.error = str(error)
            raise
        self.items = items
        self.login = login
        self.loaded = True
        self.stale = False
        self.error = ""
        try:
            self.meta_info = client.meta()
        except WorkshopError:
            # Older compatible services may not advertise capabilities.
            self.meta_info = {}
        self.refresh_installed()
        return items, login

    def lookup_work(self, share_code_or_text) -> Work:
        client = self._require_client()
        number = parse_share_code(share_code_or_text)
        if number is None:
            raise WorkshopError(_tr("分享码格式无效，应为 SP-数字。", "Invalid share code; expected SP-123."))
        published, versions = client.detail_for_published(number)
        self.detail_versions[number] = versions
        return published

    def load_detail(self, number: int | str) -> tuple[Work, ...]:
        client = self._require_client()
        versions = client.detail(number)
        self.detail_versions[int(number) if isinstance(number, int) else int(str(number))] = versions
        return versions

    # -- axis data works (read-only preview / save-as) ---------------------
    def preview(self, work: Work) -> str:
        """Download and render the read-only preview of a data work."""
        client = self._require_client()
        return client.preview(work)

    def save_axis(self, work: Work) -> str:
        """Download again, re-validate and save the axis as a new entry."""
        client = self._require_client()
        payload = client.data(work)
        return save_axis_payload(payload, store=self.axis_store)

    # -- account and community actions ------------------------------------
    def sign_in(self, username: str, password: str, *, register: bool = False,
                remember: bool = True) -> dict:
        client = self._require_client()
        if register:
            user = client.register(username, password, remember=remember)
        else:
            user = client.login(username, password, remember=remember)
        self.login = str(user.get("login") or "")
        return user

    def sign_out(self) -> dict:
        client = self._require_client()
        result = client.logout()
        self.login = ""
        return result

    def vote(self, work: Work, key: str, value: int) -> Work:
        client = self._require_client()
        updated = client.vote(work, key, value)
        self._replace_work(updated)
        return updated

    def _replace_work(self, updated: Work) -> None:
        self.items = tuple(
            updated if item.number == updated.number and item.revision == updated.revision else item
            for item in self.items
        )
        for number, versions in list(self.detail_versions.items()):
            if number == updated.number:
                self.detail_versions[number] = tuple(
                    updated if item.revision == updated.revision else item for item in versions
                )

    def load_comments(self, number: int):
        client = self._require_client()
        items = client.comments(number)
        self.comments[int(number)] = tuple(items)
        return items

    def add_comment(self, number: int, body: str):
        client = self._require_client()
        created = client.comment(number, body)
        self.comments[int(number)] = tuple(client.comments(number))
        return created

    def delete_comment(self, number: int, comment_id: int):
        client = self._require_client()
        client.delete_comment(comment_id)
        self.comments[int(number)] = tuple(client.comments(number))
        return True

    def report(self, target_type: str, target_id: int, reason: str) -> dict:
        return self._require_client().report(target_type, target_id, reason)

    def author(self, login: str):
        return self._require_client().author(login)

    def submit(self, metadata: dict, content: bytes, *, cover: bytes | None = None,
               cover_type: str = "") -> Work:
        return self._require_client().submit(metadata, content, cover=cover, cover_type=cover_type)

    # -- actions -----------------------------------------------------------
    def install(self, work: Work, *, auto_update_consent: bool = False) -> dict:
        if self.installer is None or self.client is None:
            raise WorkshopError(_tr("工坊安装功能不可用。", "Workshop installation is unavailable."))
        result = self.installer.install(self.client, work, auto_update_consent=auto_update_consent)
        self.refresh_installed()
        return result

    def update(self, work: Work) -> dict:
        if self.installer is None or self.client is None:
            raise WorkshopError(_tr("工坊更新功能不可用。", "Workshop updates are unavailable."))
        result = self.installer.update(self.client, work)
        self.refresh_installed()
        return result

    def delete(self, namespace: str) -> dict:
        if self.installer is None:
            raise WorkshopError(_tr("插件安装功能不可用。", "Plugin installation is unavailable."))
        result = self.installer.delete(namespace)
        self.refresh_installed()
        return result

    def import_local(self, path) -> dict:
        if self.installer is not None:
            result = self.installer.import_local(path)
            self.refresh_installed()
            return result
        return import_local_plugin(path)

    # -- automatic updates -------------------------------------------------
    def pending_auto_updates(self) -> dict[str, Work]:
        """Consented automatic updates that could run right now."""
        if self.installer is None:
            return {}
        works = [work for work in self.items if work.is_plugin and work.status == "published"]
        if not works:
            return {}
        try:
            return self.installer.auto_updates(works)
        except Exception as error:  # a broken import folder must not break refresh
            logger.warning("Could not compute automatic updates: %s", error)
            return {}

    def apply_auto_updates(self) -> list[dict]:
        """Apply consented automatic updates and refresh the installed state."""
        if self.installer is None or self.client is None:
            return []
        works = [work for work in self.items if work.is_plugin and work.status == "published"]
        if not works:
            return []
        results = self.installer.apply_auto_updates(self.client, works)
        if results:
            self.refresh_installed()
        return list(results)

    # -- GitHub manual import ----------------------------------------------
    def github_assets(self, repository: str) -> tuple[str, list[dict]]:
        full, assets = github_import_assets(repository, session=self.github_session)
        return full, list(assets)

    def import_github(self, asset: dict, *, repository: str | None = None) -> dict:
        base = self.installer.import_base if self.installer is not None else None
        result = github_import_plugin(
            asset, session=self.github_session,
            import_base=str(base) if base is not None else None,
            repository=repository,
        )
        if self.installer is not None:
            self.refresh_installed()
        return result


class _JobSignals(QObject):
    done = Signal(object, object, str)


class _Job(QRunnable):
    def __init__(self, tag, operation, signals: _JobSignals):
        super().__init__()
        self.tag = tag
        self.operation = operation
        self.signals = signals
        self.setAutoDelete(True)

    def run(self):
        try:
            result = self.operation()
        except Exception as error:  # delivered to the UI thread for display
            tag_result, failure = None, str(error) or error.__class__.__name__
        else:
            tag_result, failure = result, ""
        try:
            self.signals.done.emit(self.tag, tag_result, failure)
        except RuntimeError:
            pass


class _LoginDialog(QDialog):
    """Small sign-in/register dialog; passwords stay only in this field."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_tr("登录工坊账号", "Sign in to the workshop"))
        layout = QFormLayout(self)
        self.username_edit = QLineEdit(self)
        self.username_edit.setObjectName("workshopLoginUsername")
        self.username_edit.setMaxLength(24)
        self.password_edit = QLineEdit(self)
        self.password_edit.setObjectName("workshopLoginPassword")
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setMaxLength(128)
        self.register_check = QCheckBox(_tr("注册新账号", "Register a new account"), self)
        self.register_check.setObjectName("workshopLoginRegister")
        layout.addRow(_tr("用户名", "Username"), self.username_edit)
        layout.addRow(_tr("密码", "Password"), self.password_edit)
        layout.addRow("", self.register_check)
        note = Label(
            _tr("登录令牌只用于当前工坊服务；Windows 上使用当前用户 DPAPI 加密保存。",
                "The session token is only used for this workshop service; on Windows it is "
                "encrypted with current-user DPAPI."),
            "secondary", self, word_wrap=True,
        )
        layout.addRow(note)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def values(self) -> tuple[str, str, bool]:
        return (
            self.username_edit.text().strip(),
            self.password_edit.text(),
            self.register_check.isChecked(),
        )


class _SubmitDialog(QDialog):
    """Metadata form for an uploaded plugin archive or axis JSON file."""

    def __init__(self, parent=None, path: str = ""):
        super().__init__(parent)
        self.setWindowTitle(_tr("投稿到工坊", "Submit to workshop"))
        self.path = path
        suffix = Path(path).suffix.lower() if path else ""
        self.kind = "plugin" if suffix in (".zip", ".okscript") else "axis"
        layout = QFormLayout(self)
        layout.addRow(_tr("文件", "File"), Label(Path(path).name if path else "-", "body", self))
        layout.addRow(_tr("类型", "Kind"),
                      Label(_tr("插件", "Plugin") if self.kind == "plugin" else _tr("战斗轴数据", "Axis data"),
                            "secondary", self))
        self.slug_edit = QLineEdit(self)
        self.slug_edit.setObjectName("workshopSubmitSlug")
        self.slug_edit.setPlaceholderText(_tr("插件可用清单 file_name；留空自动生成",
                                             "Plugin manifest file_name; blank to auto-generate"))
        self.title_edit = QLineEdit(self)
        self.title_edit.setObjectName("workshopSubmitTitle")
        self.title_edit.setMaxLength(48)
        self.version_edit = QLineEdit("1.0.0", self)
        self.version_edit.setObjectName("workshopSubmitVersion")
        self.version_edit.setMaxLength(22)
        self.minimum_edit = QLineEdit("1.0.0", self)
        self.minimum_edit.setObjectName("workshopSubmitMinimum")
        self.minimum_edit.setMaxLength(22)
        self.category_edit = QLineEdit("utility", self)
        self.category_edit.setObjectName("workshopSubmitCategory")
        self.category_edit.setMaxLength(12)
        self.tags_edit = QLineEdit(self)
        self.tags_edit.setObjectName("workshopSubmitTags")
        self.tags_edit.setPlaceholderText(_tr("用逗号分隔，最多 8 个", "Comma separated, up to 8"))
        self.license_box = QComboBox(self)
        self.license_box.setObjectName("workshopSubmitLicense")
        for item in ("AGPL-3.0-or-later", "GPL-3.0-or-later", "LGPL-3.0-or-later",
                     "Apache-2.0", "MIT", "BSD-2-Clause", "BSD-3-Clause", "MPL-2.0",
                     "ISC", "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0"):
            self.license_box.addItem(item, item)
        self.description_edit = QTextEdit(self)
        self.description_edit.setObjectName("workshopSubmitDescription")
        self.description_edit.setMaximumHeight(80)
        self.notes_edit = QTextEdit(self)
        self.notes_edit.setObjectName("workshopSubmitNotes")
        self.notes_edit.setMaximumHeight(60)
        layout.addRow(_tr("作品 ID（可留空）", "Work ID (optional)"), self.slug_edit)
        layout.addRow(_tr("标题", "Title"), self.title_edit)
        layout.addRow(_tr("版本", "Version"), self.version_edit)
        layout.addRow(_tr("最低助手版本", "Minimum app version"), self.minimum_edit)
        layout.addRow(_tr("分类", "Category"), self.category_edit)
        layout.addRow(_tr("标签", "Tags"), self.tags_edit)
        layout.addRow(_tr("许可证", "License"), self.license_box)
        layout.addRow(_tr("说明", "Description"), self.description_edit)
        layout.addRow(_tr("更新说明", "Update notes"), self.notes_edit)
        note = Label(
            _tr("投稿会先进入待审核状态，通过后公开显示；请勿上传个人配置、账号信息或未授权内容。",
                "Submissions enter review and become public after approval; do not upload personal "
                "configs, account data or unauthorised content."),
            "secondary", self, word_wrap=True,
        )
        layout.addRow(note)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def metadata(self) -> dict:
        tags = [part.strip() for part in self.tags_edit.text().replace("，", ",").split(",")
                if part.strip()]
        return {
            "kind": self.kind,
            "schema": 1,
            "slug": self.slug_edit.text().strip(),
            "title": self.title_edit.text().strip(),
            "description": self.description_edit.toPlainText().strip(),
            "category": self.category_edit.text().strip(),
            "version": self.version_edit.text().strip(),
            "minimum": self.minimum_edit.text().strip(),
            "tags": tags,
            "notes": self.notes_edit.toPlainText().strip(),
            "license": self.license_box.currentData() or "AGPL-3.0-or-later",
        }


class WorkshopPage(CustomTab):
    """Workshop browser, installer, optional account and submission UI."""

    name = _tr("创意工坊", "Workshop")

    def __init__(
        self, *args, client=None, installer=None, origin: str | None = None,
        auto_refresh: bool = True, refresh_interval_ms: int = 30 * 60 * 1000,
        github_session=None, axis_store=None, **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self._busy = None
        self._current_work: Work | None = None
        self._config_error = ""
        self._github_repository = ""
        self._github_assets: list[dict] = []
        self._auto_timer: QTimer | None = None
        if client is None and origin is None:
            origin = configured_origin()
        if client is None and origin:
            try:
                client = Client(origin)
            except ValueError as error:
                self._config_error = str(error)
                client = None
        if installer is None and client is not None:
            try:
                installer = WorkshopInstaller(client.origin, app_version=client.app_version)
            except Exception as error:  # pragma: no cover - config invariant
                logger.warning("workshop installer unavailable: %s", error)
                installer = None
        if axis_store is None:
            axis_store = axis_model.Store()
        self.axis_store = axis_store
        self.controller = WorkshopController(
            client=client, installer=installer, github_session=github_session, axis_store=axis_store,
        )
        self._signals = _JobSignals(self)
        self._signals.done.connect(self._on_job_done)
        self.controller.refresh_installed()
        self._build_ui()
        self._refresh_installed_view()
        self._update_origin_label()
        self._update_account_view()
        self._refresh_comments_view(None)
        self._update_buttons()
        if auto_refresh and self.controller.client is not None:
            QTimer.singleShot(0, self.refresh_catalog)
        if auto_refresh and self.controller.client is not None and refresh_interval_ms > 0:
            self._auto_timer = QTimer(self)
            self._auto_timer.setInterval(int(refresh_interval_ms))
            self._auto_timer.timeout.connect(self._on_auto_timer)
            self._auto_timer.start()

    @property
    def client(self):
        return self.controller.client

    @property
    def installer(self):
        return self.controller.installer

    # -- layout ------------------------------------------------------------
    def _build_ui(self) -> None:
        self.content = QWidget(self.view)
        self.content.setObjectName("workshopContent")
        self.content.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.vBoxLayout.addWidget(self.content, 1)
        root = QVBoxLayout(self.content)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        intro = Label(
            _tr(
                "这里只浏览工坊服务公开的插件目录：下载后校验大小、SHA-256、插件 ID、版本与入口，"
                "再经 ok-script 公共插件入口安装、更新或删除，重启后生效。"
                "自动更新只在安装时明确勾选同意后，适用于同一工坊安装、同一分享码的已发布兼容更高版本；"
                "手动导入（本地 ZIP 或 GitHub）的插件不会被自动更新接管。"
                "战斗轴数据（kind=axis）只做只读预览，确认后另存到「打轴」为新条目："
                "不会执行、不会覆盖同名轴、不会改动正在使用的轴，也不会发送键鼠；数据作品不会作为插件安装。"
                "本页不登录、不收藏、不上传，也不内置任何服务地址。",
                "Browse only the public plugin catalog of a configured workshop service: downloads are "
                "checked for size, SHA-256, plugin id, version and entries, then installed, updated or "
                "removed through ok-script's public plugin entry points; changes take effect after a "
                "restart. Automatic updates run only after explicit consent at install time and apply "
                "only to published compatible higher versions of the same share code installed from the "
                "same workshop; manually imported plugins (local ZIP or GitHub) are never taken over. "
                "Battle axis data (kind=axis) is only shown in a read-only preview and, after "
                "confirmation, saved as a new Axis entry: nothing is executed, existing axes are never "
                "overwritten, the active axis is not changed and no input is sent; data works are never "
                "installed as plugins. "
                "Optional workshop accounts enable likes, favorites, subscriptions, ratings and comments; "
                "signed-in authors can upload plugins or axis JSON files (submissions enter review first). "
                "Service addresses are never built in; account tokens are kept in memory or protected "
                "local storage and are never shown in the UI.",
            ),
            "secondary", self.content, word_wrap=True,
        )
        intro.setObjectName("workshopIntro")
        root.addWidget(intro)

        origin_text = self._origin_text()
        self.origin_label = Label(origin_text, "secondary", self.content, word_wrap=True)
        self.origin_label.setObjectName("workshopOrigin")
        root.addWidget(self.origin_label)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.refresh_button = Button(_tr("刷新目录", "Refresh"), variant="secondary", size="small", parent=self.content)
        self.refresh_button.setObjectName("workshopRefresh")
        self.refresh_button.clicked.connect(self.refresh_catalog)
        self.search_edit = QLineEdit(self.content)
        self.search_edit.setObjectName("workshopSearch")
        self.search_edit.setPlaceholderText(_tr("搜索名称、作者、标签或分享码", "Search name, author, tag or share code"))
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.returnPressed.connect(self._on_find_clicked)
        self.search_edit.textChanged.connect(self._on_filter_changed)
        self.find_button = Button(_tr("查找分享码", "Find code"), variant="secondary", size="small", parent=self.content)
        self.find_button.setObjectName("workshopFind")
        self.find_button.clicked.connect(self._on_find_clicked)
        self.category_box = QComboBox(self.content)
        self.category_box.setObjectName("workshopCategory")
        self.category_box.currentIndexChanged.connect(self._on_filter_changed)
        self.sort_box = QComboBox(self.content)
        self.sort_box.setObjectName("workshopSort")
        for value, zh, en in (
            ("updated", "最近更新", "Recently updated"),
            ("downloads", "下载最多", "Most downloaded"),
            ("rating", "评分最高", "Top rated"),
            ("stars", "星标最多", "Most starred"),
            ("name", "按名称", "By name"),
        ):
            self.sort_box.addItem(_tr(zh, en), value)
        self.sort_box.currentIndexChanged.connect(self._on_filter_changed)
        for widget in (self.refresh_button, self.search_edit, self.find_button, self.category_box, self.sort_box):
            toolbar.addWidget(widget, 1 if widget is self.search_edit else 0)
        root.addLayout(toolbar)

        account_row = QHBoxLayout()
        account_row.setSpacing(8)
        self.account_label = Label("", "secondary", self.content, word_wrap=True)
        self.account_label.setObjectName("workshopAccount")
        self.login_button = Button(_tr("登录 / 注册…", "Sign in / register…"), variant="secondary",
                                   size="small", parent=self.content)
        self.login_button.setObjectName("workshopLogin")
        self.login_button.clicked.connect(self._on_login_clicked)
        self.logout_button = Button(_tr("退出登录", "Sign out"), variant="subtle", size="small",
                                    parent=self.content)
        self.logout_button.setObjectName("workshopLogout")
        self.logout_button.clicked.connect(self._on_logout_clicked)
        self.submit_button = Button(_tr("投稿 / 上传…", "Submit / upload…"), variant="secondary",
                                    size="small", parent=self.content)
        self.submit_button.setObjectName("workshopSubmit")
        self.submit_button.clicked.connect(self._on_submit_clicked)
        account_row.addWidget(self.account_label, 1)
        account_row.addWidget(self.login_button)
        account_row.addWidget(self.logout_button)
        account_row.addWidget(self.submit_button)
        root.addLayout(account_row)

        self.status_label = Label("", "secondary", self.content, word_wrap=True)
        self.status_label.setObjectName("workshopStatus")
        self.status_label.setText(_tr("尚未加载目录。", "Catalog not loaded yet."))
        root.addWidget(self.status_label)

        self.restart_label = Label("", "body", self.content, word_wrap=True)
        self.restart_label.setObjectName("workshopRestart")
        self.restart_label.setVisible(False)
        root.addWidget(self.restart_label)

        columns = QHBoxLayout()
        columns.setSpacing(10)
        left = Card(self.content)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(12, 10, 12, 10)
        left_layout.setSpacing(8)
        catalog_title = Label(_tr("公开目录", "Public catalog"), "body", left)
        catalog_title.setObjectName("workshopCatalogTitle")
        left_layout.addWidget(catalog_title)
        self.list_widget = QListWidget(left)
        self.list_widget.setObjectName("workshopList")
        self.list_widget.setMinimumHeight(220)
        self.list_widget.currentRowChanged.connect(self._on_selection_changed)
        left_layout.addWidget(self.list_widget, 1)
        columns.addWidget(left, 2)

        right = Card(self.content)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(12, 10, 12, 10)
        right_layout.setSpacing(8)
        detail_title = Label(_tr("作品详情", "Work details"), "body", right)
        detail_title.setObjectName("workshopDetailTitle")
        right_layout.addWidget(detail_title)
        self.detail_view = QTextBrowser(right)
        self.detail_view.setObjectName("workshopDetail")
        self.detail_view.setReadOnly(True)
        self.detail_view.setOpenLinks(False)
        self.detail_view.setOpenExternalLinks(False)
        self.detail_view.setMinimumHeight(200)
        self.detail_view.setPlainText(_tr("选择一件作品查看详情。", "Select a work to view details."))
        right_layout.addWidget(self.detail_view, 1)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.detail_button = Button(_tr("查看全部版本", "All versions"), variant="secondary", size="small", parent=right)
        self.detail_button.setObjectName("workshopDetailButton")
        self.detail_button.clicked.connect(self._on_detail_clicked)
        self.install_button = Button(_tr("安装", "Install"), variant="primary", size="small", parent=right)
        self.install_button.setObjectName("workshopInstall")
        self.install_button.clicked.connect(self._on_install_clicked)
        self.preview_button = Button(_tr("只读预览", "Preview (read-only)"), variant="secondary", size="small",
                                     parent=right)
        self.preview_button.setObjectName("workshopPreview")
        self.preview_button.setToolTip(_tr(
            "仅对支持的数据作品（战斗轴 kind=axis）可用：先下载校验，再显示只读预览；不执行、不发送键鼠。",
            "Available for supported data works (battle axis kind=axis): downloads and verifies, then shows a "
            "read-only preview; nothing runs and no input is sent.",
        ))
        self.preview_button.clicked.connect(self._on_preview_clicked)
        actions.addWidget(self.preview_button)
        actions.addWidget(self.detail_button)
        actions.addWidget(self.install_button)
        right_layout.addLayout(actions)

        social = QHBoxLayout()
        social.setSpacing(6)
        self.author_button = Button(_tr("作者信息", "Author"), variant="subtle", size="small", parent=right)
        self.author_button.setObjectName("workshopAuthor")
        self.author_button.clicked.connect(self._on_author_clicked)
        self.like_button = Button(_tr("点赞", "Like"), variant="secondary", size="small", parent=right)
        self.like_button.setObjectName("workshopLike")
        self.like_button.clicked.connect(self._on_like_clicked)
        self.save_button = Button(_tr("收藏", "Favorite"), variant="secondary", size="small", parent=right)
        self.save_button.setObjectName("workshopSave")
        self.save_button.clicked.connect(self._on_save_clicked)
        self.follow_button = Button(_tr("订阅", "Subscribe"), variant="secondary", size="small", parent=right)
        self.follow_button.setObjectName("workshopFollow")
        self.follow_button.clicked.connect(self._on_follow_clicked)
        self.rate_button = Button(_tr("评分", "Rate"), variant="secondary", size="small", parent=right)
        self.rate_button.setObjectName("workshopRate")
        self.rate_button.clicked.connect(self._on_rate_clicked)
        for widget in (self.author_button, self.like_button, self.save_button,
                       self.follow_button, self.rate_button):
            social.addWidget(widget)
        right_layout.addLayout(social)

        self.comments_list = QListWidget(right)
        self.comments_list.setObjectName("workshopComments")
        self.comments_list.setMaximumHeight(90)
        self.comments_list.currentRowChanged.connect(lambda _row: self._update_buttons())
        right_layout.addWidget(self.comments_list)
        comment_row = QHBoxLayout()
        comment_row.setSpacing(6)
        self.comment_edit = QLineEdit(right)
        self.comment_edit.setObjectName("workshopCommentEdit")
        self.comment_edit.setPlaceholderText(_tr("写评论（最多 500 字）…", "Write a comment (up to 500 characters)…"))
        self.comment_edit.setMaxLength(500)
        self.comment_post_button = Button(_tr("发表评论", "Post comment"), variant="secondary",
                                          size="small", parent=right)
        self.comment_post_button.setObjectName("workshopCommentPost")
        self.comment_post_button.clicked.connect(self._on_comment_post_clicked)
        self.comment_refresh_button = Button(_tr("加载评论", "Load comments"), variant="subtle",
                                             size="small", parent=right)
        self.comment_refresh_button.setObjectName("workshopCommentsRefresh")
        self.comment_refresh_button.clicked.connect(self._on_comments_refresh_clicked)
        self.comment_delete_button = Button(_tr("删除所选", "Delete selected"), variant="subtle",
                                            size="small", parent=right)
        self.comment_delete_button.setObjectName("workshopCommentDelete")
        self.comment_delete_button.clicked.connect(self._on_comment_delete_clicked)
        comment_row.addWidget(self.comment_edit, 1)
        comment_row.addWidget(self.comment_post_button)
        comment_row.addWidget(self.comment_refresh_button)
        comment_row.addWidget(self.comment_delete_button)
        right_layout.addLayout(comment_row)
        columns.addWidget(right, 3)
        root.addLayout(columns, 1)

        installed_card = Card(self.content)
        installed_layout = QVBoxLayout(installed_card)
        installed_layout.setContentsMargins(12, 10, 12, 10)
        installed_layout.setSpacing(8)
        installed_title = Label(_tr("本工坊安装的插件（重启后生效）", "Plugins installed from this workshop (restart to apply)"),
                                "body", installed_card)
        installed_title.setObjectName("workshopInstalledTitle")
        installed_layout.addWidget(installed_title)
        self.installed_list = QListWidget(installed_card)
        self.installed_list.setObjectName("workshopInstalledList")
        self.installed_list.setMaximumHeight(120)
        self.installed_list.currentRowChanged.connect(lambda _row: self._update_buttons())
        installed_layout.addWidget(self.installed_list)
        import_row = QHBoxLayout()
        import_row.setSpacing(8)
        self.uninstall_button = Button(_tr("卸载所选插件", "Uninstall selected"), variant="subtle", size="small",
                                       parent=installed_card)
        self.uninstall_button.setObjectName("workshopUninstall")
        self.uninstall_button.clicked.connect(self._on_uninstall_clicked)
        self.local_import_button = Button(_tr("导入本地 ZIP…", "Import local ZIP…"), variant="secondary", size="small",
                                          parent=installed_card)
        self.local_import_button.setObjectName("workshopImportLocal")
        self.local_import_button.clicked.connect(self._on_import_clicked)
        self.github_button = Button(_tr("从 GitHub 导入…", "Import from GitHub…"), variant="secondary", size="small",
                                    parent=installed_card)
        self.github_button.setObjectName("workshopImportGitHub")
        self.github_button.setToolTip(_tr(
            "经 ok-script 公共 GitHub 接口读取仓库发布资产，下载后做清单/入口校验并经风险确认再安装；"
            "按手动导入记录，不会被工坊自动更新接管，也不会替换同名已安装插件。",
            "Reads repository release assets through ok-script's public GitHub helpers, validates the "
            "manifest and entries, and installs after a risk confirmation; recorded as a manual import "
            "that workshop automatic updates never take over and that never replaces an existing plugin.",
        ))
        self.github_button.clicked.connect(self._on_github_clicked)
        import_row.addWidget(self.uninstall_button)
        import_row.addStretch(1)
        import_row.addWidget(self.local_import_button)
        import_row.addWidget(self.github_button)
        installed_layout.addLayout(import_row)
        root.addWidget(installed_card)

    def _origin_text(self) -> str:
        if self.controller.client is not None:
            text = _tr("工坊服务：{origin}", "Workshop service: {origin}").format(origin=self.controller.origin)
            meta = self.controller.meta_info
            if meta:
                version = meta.get("service_version", "?")
                caps = meta.get("capabilities") or {}
                names = [
                    name for name in ("auth", "vote", "comments", "rating", "submit")
                    if isinstance(caps, dict) and caps.get(name)
                ]
                if names:
                    text += "  ·  " + _tr("服务 v{version}（支持：{caps}）",
                                         "service v{version} (supports: {caps})").format(
                        version=version, caps=", ".join(names))
                else:
                    text += "  ·  " + _tr("服务 v{version}", "service v{version}").format(version=version)
            return text
        if self._config_error:
            return _tr("工坊服务地址无效：{reason}", "Invalid workshop service address: {reason}").format(
                reason=self._config_error,
            )
        return _tr("未配置工坊服务：设置环境变量 OK_SPA_WORKSHOP_URL 后可浏览目录，本地导入仍可用。",
                   "No workshop service configured: set OK_SPA_WORKSHOP_URL to browse the catalog; "
                   "local import still works.")

    def _update_origin_label(self) -> None:
        if hasattr(self, "origin_label"):
            self.origin_label.setText(self._origin_text())

    def _update_account_view(self) -> None:
        if not hasattr(self, "account_label"):
            return
        client = self.controller.client
        if client is None:
            text = _tr("未配置工坊服务，账号与投稿不可用。",
                       "No workshop service configured; accounts and submissions are unavailable.")
        elif self.controller.login:
            text = _tr("已登录工坊账号：@{login}", "Signed in as @{login}").format(login=self.controller.login)
        elif getattr(client, "is_authenticated", False):
            text = _tr("已保存登录状态（刷新目录后确认账号）。",
                       "Saved session loaded (refresh the catalog to confirm the account).")
        else:
            text = _tr("未登录（可浏览公开目录；登录后可点赞、收藏、订阅、评分、评论和投稿）。",
                       "Not signed in (browse publicly; sign in for likes, favorites, subscriptions, "
                       "ratings, comments and submissions).")
        self.account_label.setText(text)

    # -- small UI helpers --------------------------------------------------
    def _set_status(self, text: str, *, error: bool = False) -> None:
        self.status_label.setText(text)
        self.status_label.setProperty("workshopError", bool(error))

    def _show_restart(self, text: str) -> None:
        self.restart_label.setText(text)
        self.restart_label.setVisible(True)
        self.restart_label.setProperty("workshopRestart", True)

    def _set_busy_ui(self, busy: bool) -> None:
        configured = self.controller.client is not None
        self.refresh_button.setEnabled(not busy and configured)
        self.find_button.setEnabled(not busy and configured)
        self.local_import_button.setEnabled(not busy)
        self.github_button.setEnabled(not busy)
        self.login_button.setEnabled(not busy and configured)
        self.logout_button.setEnabled(not busy and configured and bool(self.controller.login))
        self.submit_button.setEnabled(not busy and configured)
        self.comment_post_button.setEnabled(not busy and configured)
        self.comment_refresh_button.setEnabled(not busy and configured)
        self.comment_delete_button.setEnabled(not busy and configured)
        self._update_buttons()

    def _start_job(self, tag, operation) -> bool:
        if self._busy is not None:
            return False
        self._busy = tag
        self._set_busy_ui(True)
        QThreadPool.globalInstance().start(_Job(tag, operation, self._signals))
        return True

    def wait_idle(self, timeout: float = 10.0) -> bool:
        """Process Qt events until the running job (if any) reports back."""
        import time
        from PySide6.QtWidgets import QApplication
        deadline = time.monotonic() + timeout
        app = QApplication.instance()
        while self._busy is not None and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.005)
        app.processEvents()
        return self._busy is None

    # -- catalog -----------------------------------------------------------
    def refresh_catalog(self) -> bool:
        if self.controller.client is None:
            text = _tr(
                "未配置工坊服务地址。请把环境变量 OK_SPA_WORKSHOP_URL 设置为你信任的 HTTPS 服务或本机回环地址。",
                "No workshop service is configured. Set OK_SPA_WORKSHOP_URL to a trusted HTTPS service or a loopback address.",
            )
            if self._config_error:
                text = _tr("工坊服务地址无效：{reason}", "Invalid workshop service address: {reason}").format(
                    reason=self._config_error,
                )
            self._set_status(text, error=True)
            return False
        return self._start_job(("refresh",), lambda: self.controller.refresh("all"))

    def _on_auto_timer(self) -> None:
        """Periodic catalog refresh; applies consented automatic updates."""
        if self._busy is None:
            self.refresh_catalog()

    def _on_filter_changed(self, *_args) -> None:
        self._refresh_categories()
        self._populate_list()

    def _refresh_categories(self) -> None:
        categories = sorted({work.category for work in self.controller.items})
        current = self.category_box.currentData() or ""
        existing = [self.category_box.itemData(index) for index in range(self.category_box.count())]
        wanted = [""] + categories
        if existing == wanted:
            return
        self.category_box.blockSignals(True)
        self.category_box.clear()
        self.category_box.addItem(_tr("全部分类", "All categories"), "")
        for category in categories:
            self.category_box.addItem(category, category)
        index = self.category_box.findData(current)
        self.category_box.setCurrentIndex(max(index, 0))
        self.category_box.blockSignals(False)

    def _visible_items(self) -> list[Work]:
        query = self.search_edit.text().strip()
        if parse_share_code(query) is not None:
            query = ""
        category = self.category_box.currentData() or ""
        sort = self.sort_box.currentData() or "updated"
        items = [work for work in self.controller.items if work.matches(query, category)]
        if sort == "downloads":
            items.sort(key=lambda work: (-work.downloads, work.name.casefold()))
        elif sort == "rating":
            items.sort(key=lambda work: (-work.rating, -work.ratings, work.name.casefold()))
        elif sort == "stars":
            items.sort(key=lambda work: (-work.stars, -work.rating, work.name.casefold()))
        elif sort == "name":
            items.sort(key=lambda work: work.name.casefold())
        else:
            items.sort(key=lambda work: (-work.updated, work.name.casefold()))
        return items

    def _populate_list(self) -> None:
        previous = self._current_work
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        selected_row = -1
        for work in self._visible_items():
            suffix = ""
            if self.controller.installed_entry(work.id) is not None:
                if work.id in self.controller.pending_changes():
                    suffix = _tr("  ·  等待重启", "  ·  restart pending")
                else:
                    suffix = _tr("  ·  已安装", "  ·  installed")
            elif not work.is_plugin:
                if self._supports_preview(work):
                    suffix = _tr("  ·  战斗轴数据", "  ·  axis data")
                else:
                    suffix = _tr("  ·  暂不支持", "  ·  unsupported")
            label = f"{work.name}  ·  v{work.version}  ·  @{work.author}{suffix}"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, work)
            self.list_widget.addItem(item)
            if previous is not None and work.number == previous.number and work.revision == previous.revision:
                selected_row = self.list_widget.count() - 1
        self.list_widget.blockSignals(False)
        if selected_row >= 0:
            self.list_widget.setCurrentRow(selected_row)
            self._current_work = previous
        elif previous is not None and previous.number not in {
            work.number for work in self.controller.items
        }:
            self._current_work = None
            self.list_widget.clearSelection()
            self.detail_view.setPlainText(_tr("选择一件作品查看详情。", "Select a work to view details."))
        elif previous is not None and self.list_widget.currentRow() < 0:
            # The selected work was filtered out; keep its detail visible only
            # while the filter is empty (e.g. right after a share-code lookup).
            if not self.search_edit.text().strip() and not (self.category_box.currentData() or ""):
                self._select_in_list(previous)
            else:
                self._current_work = None
                self.detail_view.setPlainText(_tr("选择一件作品查看详情。", "Select a work to view details."))
        elif previous is None and self.list_widget.count() and self.list_widget.currentRow() < 0:
            self._current_work = None
        self._update_buttons()

    def _select_in_list(self, work: Work) -> bool:
        self.list_widget.blockSignals(True)
        self.list_widget.clearSelection()
        found = False
        for row in range(self.list_widget.count()):
            candidate = self.list_widget.item(row).data(Qt.ItemDataRole.UserRole)
            if candidate is not None and candidate.number == work.number and candidate.revision == work.revision:
                self.list_widget.setCurrentRow(row)
                found = True
                break
        self.list_widget.blockSignals(False)
        self._current_work = work
        return found

    def _on_selection_changed(self, row: int) -> None:
        item = self.list_widget.item(row) if row >= 0 else None
        work = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        self._current_work = work if isinstance(work, Work) else None
        if self._current_work is None:
            self.detail_view.setPlainText(_tr("选择一件作品查看详情。", "Select a work to view details."))
        else:
            self._show_detail(self._current_work)
        self._refresh_comments_view(self._current_work.number if self._current_work else None)
        self._update_buttons()

    def _detail_text(self, work: Work, versions=None) -> str:
        lines = [
            f"{work.name}  ({work.id})",
            _tr("类型：{kind}", "Type: {kind}").format(kind=_kind_label(work.kind, work.schema)),
            _tr("分享码：{code}    作者：@{author}", "Share code: {code}    Author: @{author}").format(
                code=work.code, author=work.author),
            _tr("版本：v{version}    大小：{size} 字节    下载：{downloads}",
                "Version: v{version}    Size: {size} bytes    Downloads: {downloads}").format(
                version=work.version, size=work.size, downloads=work.downloads),
            _tr("状态：{status}    最低助手版本：v{minimum}",
                "Status: {status}    Minimum app version: v{minimum}").format(
                status=_status_label(work.status), minimum=work.minimum),
            f"SHA-256: {work.sha256}",
            _tr("标签：{tags}", "Tags: {tags}").format(tags=", ".join(work.tags) or "-"),
            "",
            _tr("说明：", "Description:"),
            work.description or "-",
        ]
        if work.license:
            lines.insert(6, _tr("许可证：{license}", "License: {license}").format(license=work.license))
        if work.likes or work.ratings:
            lines.append(_tr("点赞：{likes}    评分：{rating:.1f}（{ratings} 人）",
                             "Likes: {likes}    Rating: {rating:.1f} ({ratings} ratings)").format(
                likes=work.likes, rating=work.rating, ratings=work.ratings))
        if work.notes:
            lines += ["", _tr("更新说明：", "Update notes:"), work.notes]
        if work.reason:
            lines += ["", _tr("审核说明：", "Review note:"), work.reason]
        if versions:
            lines += ["", _tr("全部版本：", "All versions:")]
            for version in versions:
                marker = _tr("  （当前列表版本）", "  (listed version)") if version.revision == work.revision else ""
                lines.append(
                    f"  v{version.version}  ·  {_status_label(version.status)}  ·  {version.size} bytes  ·  "
                    f"SHA-256 {version.sha256[:12]}…{marker}"
                )
        return "\n".join(lines)

    def _show_detail(self, work: Work) -> None:
        versions = self.controller.detail_versions.get(work.number)
        self.detail_view.setPlainText(self._detail_text(work, versions))

    def _refresh_comments_view(self, number) -> None:
        if not hasattr(self, "comments_list"):
            return
        self.comments_list.blockSignals(True)
        self.comments_list.clear()
        items = self.controller.comments.get(number, ()) if number is not None else ()
        for comment in items:
            prefix = f"@{comment.author}" + (_tr("（我）", " (me)") if comment.mine else "")
            item = QListWidgetItem(f"{prefix}: {comment.body}")
            item.setData(Qt.ItemDataRole.UserRole, comment)
            self.comments_list.addItem(item)
        if not items:
            placeholder = QListWidgetItem(
                _tr("暂无评论。点击“加载评论”或登录后发表评论。",
                    "No comments yet. Load comments or sign in to post one."),
            )
            placeholder.setFlags(Qt.ItemFlag.NoItemFlags)
            self.comments_list.addItem(placeholder)
        self.comments_list.blockSignals(False)
        self._update_buttons()

    def _selected_comment(self):
        item = self.comments_list.currentItem() if hasattr(self, "comments_list") else None
        if item is None:
            return None
        data = item.data(Qt.ItemDataRole.UserRole)
        return data if hasattr(data, "id") else None

    def _show_author_dialog(self, profile) -> None:
        QMessageBox.information(
            self,
            _tr("作者信息：@{login}", "Author: @{login}").format(login=profile.login),
            _tr(
                "作者：@{login}（{display}）\n加入时间：{joined}\n公开作品：{published} / 总作品：{total}\n\n{bio}",
                "Author: @{login} ({display})\nJoined: {joined}\nPublished works: {published} / total: {total}\n\n{bio}",
            ).format(
                login=profile.login,
                display=profile.display_name or profile.login,
                joined=profile.joined,
                published=profile.published_count,
                total=profile.works_count,
                bio=profile.bio or "-",
            ),
        )

    def _on_detail_clicked(self) -> None:
        work = self._current_work
        if work is None or self.controller.client is None or self._busy is not None:
            return
        self._start_job(("detail", work.number), lambda: self.controller.load_detail(work.number))

    def _on_find_clicked(self) -> None:
        self.find_share_code()

    def find_share_code(self, text: str | None = None) -> bool:
        value = self.search_edit.text() if text is None else text
        number = parse_share_code(value)
        if number is None:
            self._set_status(_tr("分享码格式无效，应为 SP-数字，例如 SP-17。", "Invalid share code; expected SP-123."),
                             error=True)
            return False
        if self.controller.client is None or self._busy is not None:
            if self.controller.client is None:
                self._set_status(_tr("未配置工坊服务，无法查找分享码。", "No workshop service configured."), error=True)
            return False
        return self._start_job(("lookup", number), lambda: self.controller.lookup_work(number))

    # -- action state ------------------------------------------------------
    def _supports_preview(self, work: Work) -> bool:
        """Whether the client knows this data kind/schema (preview handler exists)."""
        client = self.controller.client
        supports = getattr(client, "supports_preview", None)
        return isinstance(work, Work) and callable(supports) and bool(supports(work))

    def _can_preview(self, work: Work) -> bool:
        """Whether the work can be previewed and saved right now."""
        return (
            self._supports_preview(work)
            and work.status == "published"
            and work.is_compatible(self.controller.app_version)
        )

    def _action(self, work: Work | None):
        """Return (state, button_label, enabled, update_candidate)."""
        if work is None:
            return ("none", _tr("安装", "Install"), False, None)
        entry = self.controller.installed_entry(work.id)
        if entry is not None:
            if entry.get("managed"):
                if work.id in self.controller.pending_changes():
                    return ("pending", _tr("等待重启完成", "Restart pending"), False, None)
                candidate = self.controller.update_candidate(work.id)
                if candidate is not None and candidate.number == work.number:
                    return ("update",
                            _tr("更新到 v{v}", "Update to v{v}").format(v=candidate.version), True, candidate)
                return ("installed",
                        _tr("已安装 v{v}", "Installed v{v}").format(v=entry.get("version") or "?"), False, None)
            return ("foreign", _tr("已安装（不由本工坊管理）", "Installed (not managed here)"), False, None)
        if not work.is_plugin:
            if self._supports_preview(work):
                if work.status != "published":
                    return ("unavailable", _status_label(work.status), False, None)
                if not work.is_compatible(self.controller.app_version):
                    return ("needs_update",
                            _tr("需要助手 v{minimum} 或更高", "Requires app v{minimum} or newer").format(
                                minimum=work.minimum),
                            False, None)
                return ("preview", _tr("另存到打轴…", "Save to Axis…"), True, None)
            return ("unsupported", _tr("暂不支持该作品类型", "Unsupported work type"), False, None)
        if work.status != "published":
            return ("unavailable", _status_label(work.status), False, None)
        if not work.is_compatible(self.controller.app_version):
            return ("needs_update",
                    _tr("需要助手 v{minimum} 或更高", "Requires app v{minimum} or newer").format(minimum=work.minimum),
                    False, None)
        return ("install", _tr("安装", "Install"), True, None)

    def _selected_installed_namespace(self) -> str | None:
        item = self.installed_list.currentItem()
        if item is None:
            return None
        namespace = item.data(Qt.ItemDataRole.UserRole)
        return namespace if isinstance(namespace, str) else None

    def _update_buttons(self) -> None:
        work = self._current_work
        _state, label, enabled, _candidate = self._action(work)
        self.install_button.setText(label)
        self.install_button.setEnabled(enabled and self._busy is None)
        self.preview_button.setEnabled(self._can_preview(work) and self._busy is None)
        self.detail_button.setEnabled(work is not None and self.controller.client is not None and self._busy is None)
        namespace = self._selected_installed_namespace()
        entry = self.controller.installed_entry(namespace)
        can_remove = bool(entry and entry.get("managed") and namespace not in self.controller.pending_changes())
        self.uninstall_button.setEnabled(can_remove and self._busy is None)
        self.github_button.setEnabled(self._busy is None)
        self.local_import_button.setEnabled(self._busy is None)
        configured = self.controller.client is not None
        self.refresh_button.setEnabled(self._busy is None and configured)
        self.find_button.setEnabled(self._busy is None and configured)
        self.login_button.setEnabled(self._busy is None and configured)
        self.logout_button.setEnabled(self._busy is None and configured and bool(self.controller.login))
        self.submit_button.setEnabled(self._busy is None and configured)
        busy = self._busy is not None
        if hasattr(self, "author_button"):
            self.author_button.setEnabled(work is not None and configured and not busy)
            for button in (self.like_button, self.save_button, self.follow_button, self.rate_button):
                button.setEnabled(work is not None and configured and not busy)
            if work is not None:
                like_text = (
                    _tr("已点赞 ({n})", "Liked ({n})") if work.liked
                    else _tr("点赞 ({n})", "Like ({n})")
                ).format(n=work.likes)
                self.like_button.setText(like_text)
                self.save_button.setText(_tr("已收藏", "Favorited") if work.saved else _tr("收藏", "Favorite"))
                self.follow_button.setText(_tr("已订阅", "Subscribed") if work.follow else _tr("订阅", "Subscribe"))
                self.rate_button.setText(
                    _tr("我的评分：{n}", "My rating: {n}").format(n=work.my_rating)
                    if work.my_rating else _tr("评分", "Rate")
                )
            else:
                self.like_button.setText(_tr("点赞", "Like"))
                self.save_button.setText(_tr("收藏", "Favorite"))
                self.follow_button.setText(_tr("订阅", "Subscribe"))
                self.rate_button.setText(_tr("评分", "Rate"))
            self.comment_post_button.setEnabled(work is not None and configured and not busy)
            self.comment_refresh_button.setEnabled(work is not None and configured and not busy)
            selected = self._selected_comment()
            self.comment_delete_button.setEnabled(
                work is not None and configured and not busy and selected is not None and bool(selected.mine),
            )

    def _refresh_installed_view(self) -> None:
        self.installed_list.blockSignals(True)
        previous = self._selected_installed_namespace()
        self.installed_list.clear()
        installed = self.controller.installed_entries()
        pending = self.controller.pending_changes()
        managed = [
            (name, entry) for name, entry in installed.items()
            if entry.get("managed")
        ]
        managed.sort(key=lambda pair: str(pair[1].get("script_name") or pair[0]).casefold())
        selected_row = -1
        for name, entry in managed:
            text = f"{entry.get('script_name') or name}  v{entry.get('version') or '?'}  [{name}]"
            operation = pending.get(name)
            if operation is not None:
                text += ("  ·  " + _tr("删除将在重启后生效", "deletion pending restart")
                         if operation.get("action") == "delete" else "  ·  " + _tr("更新将在重启后生效", "update pending restart"))
            else:
                candidate = self.controller.update_candidate(name)
                if candidate is not None:
                    text += "  ·  " + _tr("可更新到 v{v}", "update to v{v} available").format(v=candidate.version)
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.installed_list.addItem(item)
            if name == previous:
                selected_row = self.installed_list.count() - 1
        if not managed:
            placeholder = QListWidgetItem(_tr("暂无本工坊安装的插件", "No plugins installed from this workshop"))
            placeholder.setFlags(Qt.ItemFlag.NoItemFlags)
            self.installed_list.addItem(placeholder)
        self.installed_list.blockSignals(False)
        if selected_row >= 0:
            self.installed_list.setCurrentRow(selected_row)
        self._update_buttons()

    # -- confirmations -----------------------------------------------------
    def _install_prompt(self, work: Work) -> tuple[QMessageBox, QCheckBox]:
        """Build the install confirmation box and its consent checkbox.

        The checkbox is unchecked by default so automatic updates are never
        enabled silently.
        """
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(_tr("安装工坊插件", "Install workshop plugin"))
        box.setText(_tr(
            "将安装「{name}」 v{version}。安装后，助手将信任并可能加载其中的 Python 插件代码，"
            "请只安装你信任来源的作品。确认安装？",
            "This will install '{name}' v{version}. Its plugin Python code will then be trusted and may be "
            "loaded by the app; only install works from sources you trust. Continue?",
        ).format(name=work.name, version=work.version))
        checkbox = QCheckBox(_tr(
            "同意自动更新此插件（仅同一工坊、同一分享码的已发布兼容更高版本）",
            "Allow automatic updates for this plugin (only published compatible higher versions of the "
            "same share code from the same workshop)",
        ), box)
        checkbox.setObjectName("workshopAutoUpdateConsent")
        checkbox.setChecked(False)
        box.setCheckBox(checkbox)
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        return box, checkbox

    def _confirm_install(self, work: Work) -> tuple[bool, bool]:
        """Ask for install confirmation and the explicit automatic-update consent.

        Returns ``(approved, auto_update_consent)``.
        """
        box, checkbox = self._install_prompt(work)
        try:
            approved = box.exec() == QMessageBox.StandardButton.Yes
            return approved, bool(approved and checkbox.isChecked())
        finally:
            box.deleteLater()

    def _confirm_github_import(self, repository: str, asset: dict) -> bool:
        return self._ask(
            _tr("从 GitHub 导入插件", "Import plugin from GitHub"),
            _tr(
                "将从 GitHub 仓库 {repository} 下载发布资产「{asset}」并按手动导入安装。"
                "手动导入不会被工坊自动更新接管，也不会替换同名已安装插件；"
                "请确认来源可信，安装后助手会加载其中的 Python 代码。确认导入？",
                "The release asset '{asset}' will be downloaded from GitHub repository {repository} and "
                "installed as a manual import. Manual imports are never taken over by workshop automatic "
                "updates and never replace an already installed plugin with the same name; make sure the "
                "source is trusted, because the app will load its Python code after installation. Continue?",
            ).format(repository=repository, asset=str(asset.get("name", ""))),
        )

    def _confirm_update(self, work: Work, candidate: Work, installed_version: str) -> bool:
        return self._ask(
            _tr("更新工坊插件", "Update workshop plugin"),
            _tr(
                "「{name}」将从已安装的 v{old} 更新到 v{new}。更新会在重启后生效；"
                "只有同一工坊、同一分享码的更高版本才会自动更新。确认更新？",
                "'{name}' will be updated from the installed v{old} to v{new}. The update takes effect after a "
                "restart; only higher versions of the same share code from the same workshop can auto-update. Continue?",
            ).format(name=work.name, old=installed_version, new=candidate.version),
        )

    def _confirm_uninstall(self, namespace: str, script_name: str) -> bool:
        return self._ask(
            _tr("卸载工坊插件", "Uninstall workshop plugin"),
            _tr(
                "将卸载「{name}」[{namespace}]。删除会在重启后生效；卸载后将不再自动更新。确认卸载？",
                "Uninstall '{name}' [{namespace}]. The deletion takes effect after a restart, and automatic "
                "updates stop. Continue?",
            ).format(name=script_name, namespace=namespace),
        )

    def _confirm_import(self, path: str) -> bool:
        return self._ask(
            _tr("导入本地插件包", "Import local plugin package"),
            _tr(
                "将导入本地插件包「{name}」。手动导入的插件不会被工坊自动更新接管；"
                "请确认来源可信，安装后助手会加载其中的 Python 代码。确认导入？",
                "Import the local plugin package '{name}'. A manually imported plugin is never taken over by "
                "workshop automatic updates; make sure the source is trusted, because the app will load its "
                "Python code after installation. Continue?",
            ).format(name=Path(path).name),
        )

    def _ask(self, title: str, text: str) -> bool:
        answer = QMessageBox.question(
            self, title, text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    # -- user actions ------------------------------------------------------
    def install_work(self, work: Work, *, confirmed: bool = False,
                     auto_update_consent: bool | None = None) -> bool:
        if self._busy is not None or self.controller.client is None or self.controller.installer is None:
            return False
        state, _label, enabled, _candidate = self._action(work)
        if state != "install" or not enabled:
            return False
        if not confirmed:
            approved, consent = self._confirm_install(work)
            if not approved:
                return False
            if auto_update_consent is None:
                auto_update_consent = consent
        elif auto_update_consent is None:
            auto_update_consent = False
        consent_flag = bool(auto_update_consent)
        return self._start_job(
            ("install", work.number),
            lambda: self.controller.install(work, auto_update_consent=consent_flag),
        )

    def update_work(self, work: Work, candidate: Work, *, confirmed: bool = False) -> bool:
        if self._busy is not None or self.controller.client is None or self.controller.installer is None:
            return False
        entry = self.controller.installed_entry(work.id)
        if entry is None or candidate is None or candidate.number != work.number:
            return False
        if not confirmed and not self._confirm_update(work, candidate, str(entry.get("version") or "?")):
            return False
        return self._start_job(("update", work.number), lambda: self.controller.update(candidate))

    def uninstall(self, namespace: str, *, confirmed: bool = False) -> bool:
        if self._busy is not None or self.controller.installer is None:
            return False
        entry = self.controller.installed_entry(namespace)
        if entry is None or not entry.get("managed") or namespace in self.controller.pending_changes():
            return False
        if not confirmed and not self._confirm_uninstall(namespace, str(entry.get("script_name") or namespace)):
            return False
        return self._start_job(("delete", namespace), lambda: self.controller.delete(namespace))

    def import_local_path(self, path: str, *, confirmed: bool = False) -> bool:
        if self._busy is not None:
            return False
        if not confirmed and not self._confirm_import(path):
            return False
        return self._start_job(("import", str(path)), lambda: self.controller.import_local(path))

    # -- account actions ---------------------------------------------------
    def _prompt_login(self):
        dialog = _LoginDialog(self)
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:
                return dialog.values()
            return None
        finally:
            dialog.deleteLater()

    def _on_login_clicked(self) -> None:
        value = self._prompt_login()
        if value:
            self.login_account(value[0], value[1], register=value[2])

    def login_account(self, username: str, password: str, *, register: bool = False,
                      remember: bool = True) -> bool:
        if self._busy is not None or self.controller.client is None:
            return False
        if not username.strip() or not password:
            self._set_status(_tr("请输入用户名和密码。", "Please enter a username and password."), error=True)
            return False
        return self._start_job(
            ("login", bool(register)),
            lambda: self.controller.sign_in(username.strip(), password,
                                            register=register, remember=remember),
        )

    def _on_logout_clicked(self) -> None:
        self.logout_account()

    def logout_account(self) -> bool:
        if self._busy is not None or self.controller.client is None:
            return False
        return self._start_job(("logout",), self.controller.sign_out)

    # -- community actions -------------------------------------------------
    def _require_account(self, action_text: str) -> bool:
        client = self.controller.client
        if client is None:
            self._set_status(_tr("未配置工坊服务，无法{action}。", "No workshop service configured; cannot {action}.")
                             .format(action=action_text), error=True)
            return False
        if not getattr(client, "is_authenticated", False):
            self._set_status(_tr("请先登录工坊账号后再{action}。", "Please sign in to the workshop before {action}.")
                             .format(action=action_text), error=True)
            return False
        return True

    def vote_work(self, work: Work | None, key: str, value: int) -> bool:
        if self._busy is not None or work is None:
            return False
        if not self._require_account(_tr("进行此操作", "doing that")):
            return False
        if key not in ("like", "save", "follow", "star") or type(value) is not int:
            return False
        return self._start_job(
            ("vote", work.number, key),
            lambda: self.controller.vote(work, key, value),
        )

    def _toggle_vote(self, key: str) -> bool:
        work = self._current_work
        if work is None:
            return False
        if key == "like":
            value = 0 if work.liked else 1
            action = _tr("点赞作品", "liking")
        elif key == "save":
            value = 0 if work.saved else 1
            action = _tr("收藏作品", "favoriting")
        elif key == "follow":
            value = 0 if work.follow else 1
            action = _tr("订阅作者", "subscribing")
        else:
            return False
        if self._busy is not None:
            return False
        if not self._require_account(action):
            return False
        return self.vote_work(work, key, value)

    def _on_like_clicked(self) -> None:
        self._toggle_vote("like")

    def _on_save_clicked(self) -> None:
        self._toggle_vote("save")

    def _on_follow_clicked(self) -> None:
        self._toggle_vote("follow")

    def _prompt_rating(self, work: Work):
        value, ok = QInputDialog.getInt(
            self,
            _tr("给作品评分", "Rate this work"),
            _tr("评分（0 清除，1–5 星）：", "Rating (0 to clear, 1–5 stars):"),
            int(work.my_rating or 5), 0, 5, 1,
        )
        return int(value) if ok else None

    def _on_rate_clicked(self) -> None:
        work = self._current_work
        if work is None or self._busy is not None:
            return
        if not self._require_account(_tr("评价作品", "rating")):
            return
        value = self._prompt_rating(work)
        if value is not None:
            self.vote_work(work, "star", int(value))

    def _on_author_clicked(self) -> None:
        work = self._current_work
        if work is None or self.controller.client is None or self._busy is not None:
            return
        self._start_job(("author", work.author), lambda: self.controller.author(work.author))

    def _on_comments_refresh_clicked(self) -> None:
        work = self._current_work
        if work is None or self.controller.client is None or self._busy is not None:
            return
        self._start_job(("comments", work.number), lambda: self.controller.load_comments(work.number))

    def post_comment(self, body: str | None = None) -> bool:
        work = self._current_work
        if work is None or self._busy is not None:
            return False
        if not self._require_account(_tr("评论", "commenting")):
            return False
        value = self.comment_edit.text().strip() if body is None else str(body).strip()
        if not value:
            self._set_status(_tr("评论内容不能为空。", "Comment cannot be empty."), error=True)
            return False
        return self._start_job(
            ("comment", work.number),
            lambda: self.controller.add_comment(work.number, value),
        )

    def _on_comment_post_clicked(self) -> None:
        self.post_comment()

    def delete_selected_comment(self) -> bool:
        work = self._current_work
        comment = self._selected_comment()
        if work is None or comment is None or self._busy is not None:
            return False
        if not self._require_account(_tr("删除这条评论", "deleting this comment")):
            return False
        if not comment.mine:
            self._set_status(_tr("只能删除自己的评论。", "You can only delete your own comments."), error=True)
            return False
        if not self._ask(_tr("删除评论", "Delete comment"),
                         _tr("删除这条评论？", "Delete this comment?")):
            return False
        return self._start_job(
            ("delete_comment", work.number, comment.id),
            lambda: self.controller.delete_comment(work.number, comment.id),
        )

    def _on_comment_delete_clicked(self) -> None:
        self.delete_selected_comment()

    # -- submissions -------------------------------------------------------
    def _prompt_submit(self):
        path, _selected = QFileDialog.getOpenFileName(
            self,
            _tr("选择要投稿的作品文件", "Choose a work file to submit"),
            "",
            _tr("作品文件 (*.zip *.okscript *.json)", "Work files (*.zip *.okscript *.json)"),
        )
        if not path:
            return None
        dialog = _SubmitDialog(self, path)
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:
                return dialog.metadata(), path
            return None
        finally:
            dialog.deleteLater()

    def _on_submit_clicked(self) -> None:
        if self._busy is not None or self.controller.client is None:
            return
        value = self._prompt_submit()
        if value:
            self.submit_path(value[0], value[1])

    def _confirm_submit(self, metadata: dict, path: str) -> bool:
        return self._ask(
            _tr("投稿到创意工坊", "Submit to workshop"),
            _tr(
                "将提交「{title}」v{version}（{name}）到工坊。投稿会先进入待审核状态，"
                "审核通过后公开显示；请确认内容不含个人配置、账号信息或未授权代码。确认投稿？",
                "Submit '{title}' v{version} ({name}) to the workshop. It enters review first and "
                "becomes public after approval; make sure it contains no personal configs, account "
                "data or unauthorised code. Continue?",
            ).format(title=str(metadata.get("title", "")), version=str(metadata.get("version", "")),
                     name=Path(path).name),
        )

    def submit_path(self, metadata: dict, path: str, *, confirmed: bool = False) -> bool:
        if self._busy is not None or self.controller.client is None:
            return False
        if not self._require_account(_tr("投稿", "submitting")):
            return False
        source = Path(path)
        try:
            if not source.is_file():
                raise OSError("文件不存在")
            if source.stat().st_size > 8 * 1024 * 1024:
                raise OSError("文件超过 8 MiB")
        except OSError as error:
            self._set_status(_tr("无法读取投稿文件：{reason}", "Cannot read submission file: {reason}").format(
                reason=error), error=True)
            return False
        if not confirmed and not self._confirm_submit(metadata, path):
            self._set_status(_tr("已取消投稿。", "Submission cancelled."))
            return False
        payload = dict(metadata)
        return self._start_job(
            ("submit", source.name),
            lambda: self.controller.submit(payload, source.read_bytes()),
        )

    # -- axis data works (read-only preview / save-as) ---------------------
    def preview_work(self, work: Work) -> bool:
        if self._busy is not None or work is None or not self._can_preview(work):
            return False
        return self._start_job(("preview", work.number, work.revision),
                               lambda: self.controller.preview(work))

    def _on_preview_clicked(self) -> None:
        work = self._current_work
        if work is not None:
            self.preview_work(work)

    def _preview_document(self, work: Work, text: str) -> str:
        return (
            self._detail_text(work).rstrip() + "\n\n"
            + _tr("—— 只读预览（不会执行、不会发送键鼠）——",
                  "— Read-only preview (nothing runs, no input is sent) —")
            + "\n" + text
        )

    def _show_preview_dialog(self, work: Work, text: str) -> bool:
        """Show the read-only preview; True only when the user chose to save."""
        dialog = QDialog(self)
        dialog.setWindowTitle(_tr("只读预览：{name}", "Read-only preview: {name}").format(name=work.name))
        dialog.resize(680, 520)
        layout = QVBoxLayout(dialog)
        browser = QTextBrowser(dialog)
        browser.setObjectName("workshopPreviewText")
        browser.setPlainText(text)
        browser.setReadOnly(True)
        browser.setOpenLinks(False)
        browser.setOpenExternalLinks(False)
        layout.addWidget(browser, 1)
        buttons = QDialogButtonBox(dialog)
        save_button = buttons.addButton(_tr("另存到打轴…", "Save to Axis…"),
                                        QDialogButtonBox.ButtonRole.AcceptRole)
        save_button.setObjectName("workshopPreviewSave")
        save_button.setEnabled(self._can_preview(work))
        close_button = buttons.addButton(_tr("关闭", "Close"), QDialogButtonBox.ButtonRole.RejectRole)
        close_button.setObjectName("workshopPreviewClose")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        try:
            accepted = dialog.exec() == QDialog.DialogCode.Accepted
            can_save = save_button.isEnabled()
        finally:
            dialog.deleteLater()
        return bool(accepted and can_save)

    def _confirm_save_axis(self, work: Work) -> bool:
        return self._ask(
            _tr("另存战斗轴", "Save battle axis"),
            _tr(
                "将把「{name}」的战斗轴另存到「打轴」为新条目。若已有同名轴会自动改名，不会覆盖；"
                "不会改动正在使用的轴，也不会开始战斗或发送键鼠。确认另存？",
                "The battle axis '{name}' will be saved as a new entry in Axis. An existing axis with the "
                "same name is kept (the new one is renamed); the active axis is not changed and no battle "
                "or input starts. Continue?",
            ).format(name=work.name),
        )

    def save_axis_work(self, work: Work, *, confirmed: bool = False) -> bool:
        if self._busy is not None or work is None or not self._can_preview(work):
            return False
        if not confirmed and not self._confirm_save_axis(work):
            self._set_status(_tr("已取消另存；没有改动任何轴。", "Save cancelled; no axis was changed."))
            return False
        return self._start_job(("save_axis", work.number, work.revision),
                               lambda: self.controller.save_axis(work))

    def _refresh_axis_pages(self) -> int:
        """Reload open Axis pages that show the same axis folder, if any."""
        from PySide6.QtWidgets import QApplication
        try:
            from src.axis.page import AxisPage
        except Exception as error:  # pragma: no cover - Axis page is optional
            logger.warning("Axis page is unavailable for refresh: %s", error)
            return 0
        folder = Path(self.axis_store.folder)
        refreshed = 0
        for widget in QApplication.allWidgets():
            if not isinstance(widget, AxisPage):
                continue
            try:
                if Path(widget.store.folder) != folder:
                    continue
                widget.reload()
                refreshed += 1
            except Exception as error:  # a broken page must not hide the save result
                logger.warning("Could not refresh the Axis page: %s", error)
        return refreshed

    def _on_install_clicked(self) -> None:
        work = self._current_work
        if work is None:
            return
        state, _label, enabled, candidate = self._action(work)
        if not enabled:
            return
        if state == "update" and candidate is not None:
            self.update_work(work, candidate)
        elif state == "install":
            self.install_work(work)
        elif state == "preview":
            self.save_axis_work(work)

    def _on_uninstall_clicked(self) -> None:
        namespace = self._selected_installed_namespace()
        if namespace:
            self.uninstall(namespace)

    def _on_import_clicked(self) -> None:
        path, _selected = QFileDialog.getOpenFileName(
            self, _tr("选择本地插件包", "Choose a local plugin package"), "",
            _tr("插件包 (*.zip *.okscript)", "Plugin package (*.zip *.okscript)"),
        )
        if path:
            self.import_local_path(path)

    def _prompt_github_repository(self) -> str | None:
        text, ok = QInputDialog.getText(
            self,
            _tr("从 GitHub 导入插件", "Import plugin from GitHub"),
            _tr("GitHub 仓库（owner/repository 或 https://github.com/owner/repository）：",
                "GitHub repository (owner/repository or https://github.com/owner/repository):"),
        )
        text = text.strip() if ok else ""
        return text or None

    def _choose_github_asset(self, repository: str, assets: list[dict]) -> dict | None:
        """Pick one release asset; a single asset needs no picker."""
        if not assets:
            return None
        if len(assets) == 1:
            return assets[0]
        names = [str(asset.get("name", "")) for asset in assets]
        name, ok = QInputDialog.getItem(
            self, _tr("选择 GitHub 发布资产", "Choose a GitHub release asset"),
            _tr("仓库 {repository} 的插件发布资产：", "Plugin release assets of {repository}:").format(
                repository=repository),
            names, 0, False,
        )
        if not ok or name not in names:
            return None
        return assets[names.index(name)]

    def github_import(self, repository: str | None = None) -> bool:
        """Start the GitHub manual import flow (prompts are patchable in tests)."""
        if self._busy is not None:
            return False
        value = self._prompt_github_repository() if repository is None else repository
        if not value:
            self._set_status(_tr("已取消 GitHub 导入。", "GitHub import cancelled."))
            return False
        return self._start_job(("github_assets",), lambda: self.controller.github_assets(value))

    def _on_github_clicked(self) -> None:
        self.github_import()

    # -- job completion ----------------------------------------------------
    def _activate_installed(self, result: dict) -> str:
        """Load a newly installed plugin via the public task manager entry.

        Only runs inside a real running ok app after the explicit install
        confirmation; staged updates/deletions always require a restart.
        """
        if result.get("restart_required"):
            return ""
        folder = result.get("folder")
        if not folder:
            return ""
        try:
            from ok import og
            if getattr(og, "app", None) is None:
                return ""
            manager = getattr(og, "task_manager", None)
            loader = getattr(manager, "load_import_folder", None)
            if callable(loader):
                loader(folder)
                return _tr("已安装并加载。", "Installed and loaded.")
        except Exception as error:
            logger.warning("Workshop plugin activation failed: %s", error)
            return _tr("已安装；插件未能立即加载，请重启后在插件页检查。",
                       "Installed; immediate loading failed. Restart and check the Plugins page.")
        return ""

    def _on_job_done(self, tag, result, error: str) -> None:
        self._busy = None
        self._set_busy_ui(False)
        kind = tag[0] if isinstance(tag, tuple) and tag else ""
        if kind == "refresh":
            if error:
                if self.controller.items:
                    text = _tr("无法连接工坊，已保留上次加载的目录。", "Cannot reach the workshop; showing the last loaded catalog.")
                    text += f"（{error}）" if "（" not in error else f" ({error})"
                else:
                    text = _tr("无法连接工坊：{reason}", "Cannot reach the workshop: {reason}").format(reason=error)
                self._set_status(text, error=True)
            else:
                self._refresh_categories()
                self._populate_list()
                self._refresh_installed_view()
                self._update_origin_label()
                self._update_account_view()
                count = len(self.controller.items)
                self._set_status(_tr("已加载 {count} 件公开作品。", "Loaded {count} public works.").format(count=count))
                if self.controller.pending_auto_updates():
                    if self._start_job(("auto_update",), self.controller.apply_auto_updates):
                        return
        elif kind == "lookup":
            if error:
                self._set_status(_tr("查找失败：{reason}", "Lookup failed: {reason}").format(reason=error), error=True)
            else:
                work: Work = result
                self._current_work = work
                self._select_in_list(work)
                self._show_detail(work)
                self._update_buttons()
                self._set_status(_tr("已找到「{name}」 v{version}（{code}）。",
                                     "Found '{name}' v{version} ({code}).").format(
                    name=work.name, version=work.version, code=work.code))
        elif kind == "detail":
            number = tag[1] if len(tag) > 1 else None
            if error:
                self._set_status(_tr("加载详情失败：{reason}", "Could not load details: {reason}").format(reason=error),
                                 error=True)
            else:
                work = self._current_work
                if work is not None and work.number == number:
                    self._show_detail(work)
                self._set_status(_tr("已加载全部版本（{count} 个）。", "Loaded all versions ({count}).").format(
                    count=len(result)))
        elif kind == "github_assets":
            if error:
                self._set_status(_tr("读取 GitHub 发布资产失败：{reason}",
                                     "Could not read GitHub release assets: {reason}").format(reason=error),
                                 error=True)
            else:
                repository, assets = result
                self._github_repository = repository
                self._github_assets = list(assets)
                asset = self._choose_github_asset(repository, self._github_assets)
                if asset is None or not self._confirm_github_import(repository, asset):
                    self._set_status(_tr("已取消 GitHub 导入。", "GitHub import cancelled."))
                else:
                    self._start_job(
                        ("github_import", str(asset.get("name", ""))),
                        lambda: self.controller.import_github(asset, repository=repository),
                    )
        elif kind == "preview":
            number = tag[1] if len(tag) > 1 else None
            work = next((item for item in self.controller.items if item.number == number), None)
            if error:
                self._set_status(_tr("预览失败：{reason}", "Preview failed: {reason}").format(reason=error), error=True)
            elif work is None:
                self._set_status(_tr("该作品已不在当前目录中，未显示预览。",
                                     "This work is no longer in the catalog; no preview was shown."), error=True)
            else:
                document = self._preview_document(work, str(result))
                if self._show_preview_dialog(work, document):
                    self.save_axis_work(work)
                else:
                    self._set_status(_tr("已显示只读预览；未保存任何轴。", "Read-only preview shown; no axis was saved."))
        elif kind == "save_axis":
            if error:
                self._set_status(_tr("另存失败：{reason}；已有的轴没有改动。",
                                     "Save failed: {reason}; existing axes were not changed.").format(reason=error),
                                 error=True)
            else:
                name = str(result or "")
                self._refresh_axis_pages()
                self._set_status(_tr("已另存为「{name}」，到「打轴」里选用。正在使用的轴没有改动。",
                                     "Saved as '{name}'; pick it in Axis. The active axis was not changed.").format(
                    name=name))
        elif kind == "login":
            if error:
                self._set_status(_tr("登录失败：{reason}", "Sign-in failed: {reason}").format(reason=error), error=True)
            else:
                self._update_account_view()
                login = str((result or {}).get("login") or self.controller.login)
                self._set_status(_tr("已登录工坊账号 @{login}。", "Signed in as @{login}.").format(login=login))
        elif kind == "logout":
            self._update_account_view()
            if error:
                self._set_status(_tr("已清除本地登录状态。", "Local session cleared."))
            else:
                self._set_status(_tr("已退出工坊账号。", "Signed out of the workshop account."))
        elif kind == "vote":
            if error:
                self._set_status(_tr("操作失败：{reason}", "Action failed: {reason}").format(reason=error), error=True)
            else:
                updated = result
                if isinstance(updated, Work) and self._current_work is not None \
                        and self._current_work.number == updated.number:
                    self._current_work = updated
                    self._show_detail(updated)
                self._populate_list()
                self._update_buttons()
                self._set_status(_tr("已更新作品状态。", "Work state updated."))
        elif kind == "comments":
            number = tag[1] if len(tag) > 1 else None
            if error:
                self._set_status(_tr("加载评论失败：{reason}", "Could not load comments: {reason}").format(reason=error),
                                 error=True)
            else:
                work = self._current_work
                self._refresh_comments_view(work.number if work is not None else number)
                self._set_status(_tr("已加载评论（{count} 条）。", "Loaded comments ({count}).").format(
                    count=len(result or ())))
        elif kind == "comment":
            number = tag[1] if len(tag) > 1 else None
            if error:
                self._set_status(_tr("发表评论失败：{reason}", "Could not post comment: {reason}").format(reason=error),
                                 error=True)
            else:
                self.comment_edit.clear()
                work = self._current_work
                self._refresh_comments_view(work.number if work is not None else number)
                self._set_status(_tr("评论已发布。", "Comment posted."))
        elif kind == "delete_comment":
            number = tag[1] if len(tag) > 1 else None
            if error:
                self._set_status(_tr("删除评论失败：{reason}", "Could not delete comment: {reason}").format(reason=error),
                                 error=True)
            else:
                self._refresh_comments_view(number)
                self._set_status(_tr("评论已删除。", "Comment deleted."))
        elif kind == "author":
            if error:
                self._set_status(_tr("读取作者信息失败：{reason}", "Could not load author: {reason}").format(reason=error),
                                 error=True)
            else:
                profile = result
                self._show_author_dialog(profile)
                self._set_status(_tr("作者：@{login}，公开作品 {count} 件。",
                                     "Author @{login}, {count} published works.").format(
                    login=profile.login, count=profile.published_count))
        elif kind == "submit":
            if error:
                self._set_status(_tr("投稿失败：{reason}", "Submission failed: {reason}").format(reason=error), error=True)
            else:
                work = result
                self._set_status(_tr(
                    "已提交「{name}」 v{version}（{code}，状态：{status}）。审核通过后公开显示。",
                    "Submitted '{name}' v{version} ({code}, status: {status}). It becomes public after review.",
                ).format(name=work.name, version=work.version, code=work.code,
                         status=_status_label(work.status)))
        elif kind in ("install", "update", "delete", "import", "github_import"):
            self._refresh_installed_view()
            self._populate_list()
            self._refresh_installed_view()
            if error:
                action = {
                    "install": _tr("安装", "Install"), "update": _tr("更新", "Update"),
                    "delete": _tr("卸载", "Uninstall"), "import": _tr("导入", "Import"),
                    "github_import": _tr("GitHub 导入", "GitHub import"),
                }[kind]
                self._set_status(_tr("{action}失败：{reason}", "{action} failed: {reason}").format(
                    action=action, reason=error), error=True)
                return
            if kind == "delete":
                self._show_restart(_tr("已排队卸载，重启 ok-spa 后生效；其后不再自动更新。",
                                       "Uninstall queued; restart ok-spa to apply. Automatic updates stop afterwards."))
                self._set_status(_tr("已排队卸载，重启后生效。", "Uninstall queued; restart to apply."))
                return
            restart = bool(result.get("restart_required"))
            if restart:
                if kind == "import":
                    text = _tr("本地插件包已排队替换已安装版本，重启后生效；不会被自动更新接管。",
                               "Local package queued to replace the installed version; restart to apply. "
                               "It will not be taken over by automatic updates.")
                elif kind == "github_import":
                    text = _tr("GitHub 插件已排队，重启后生效；不会被自动更新接管。",
                               "GitHub plugin queued; restart to apply. It will not be taken over by automatic updates.")
                else:
                    text = _tr("更新已排队，重启 ok-spa 后生效。", "Update queued; restart ok-spa to apply.")
                self._show_restart(text)
                self._set_status(text)
            elif kind == "import":
                activated = self._activate_installed(result)
                text = activated or _tr("已导入手动插件，重启后生效；不会被工坊自动更新接管。",
                                        "Manual plugin imported; restart to apply. It is not managed by workshop automatic updates.")
                self._set_status(text)
            elif kind == "github_import":
                activated = self._activate_installed(result)
                text = _tr("已从 GitHub 导入（手动插件）；不会被工坊自动更新接管。",
                           "Manual plugin imported from GitHub; it is not managed by workshop automatic updates.")
                self._set_status(text + activated if activated else text)
            else:
                activated = self._activate_installed(result)
                text = activated or _tr("已安装，重启后生效。", "Installed; restart to apply.")
                self._set_status(text)
            self._refresh_installed_view()
            self._populate_list()
            self._update_buttons()
        elif kind == "auto_update":
            self._refresh_installed_view()
            self._populate_list()
            if error:
                self._set_status(_tr("自动更新失败：{reason}", "Automatic update failed: {reason}").format(reason=error),
                                 error=True)
            else:
                results = result if isinstance(result, list) else []
                updated = [str(item.get("namespace", "")) for item in results if item.get("ok")]
                failed = [item for item in results if not item.get("ok")]
                names = ", ".join(updated)
                if updated:
                    self._show_restart(_tr("已自动更新 {names}，重启 ok-spa 后生效。",
                                           "Auto-updated {names}; restart ok-spa to apply.").format(names=names))
                if failed:
                    details = "; ".join(
                        _tr("{name}：{reason}", "{name}: {reason}").format(
                            name=item.get("namespace") or "?", reason=item.get("error") or "?")
                        for item in failed
                    )
                    self._set_status(_tr("自动更新失败（{details}）；已保留旧版本。",
                                         "Automatic update failed ({details}); the old version is kept.").format(
                        details=details), error=True)
                elif updated:
                    self._set_status(_tr("已自动更新 {names}，重启后生效。",
                                         "Auto-updated {names}; restart to apply.").format(names=names))
                else:
                    self._set_status(_tr("没有可自动更新的插件。", "No plugins to auto-update."))
            self._refresh_installed_view()
            self._populate_list()
        self._update_buttons()
