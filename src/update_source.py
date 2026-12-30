"""Manual update-source preference, forced routing and readable diagnostics.

The default (``auto``) keeps pyappify's existing automatic choice: a saved
MirrorChyan CD-KEY prefers MirrorChyan with GitHub as fallback; without one
MirrorChyan is never tried and GitHub (or the next configured source) is used.

A manual choice (``github`` or ``mirrorchyan``) is persisted in its own config
file (``configs/update_source.json``) instead of pyappify's legacy
``update-settings.json`` value, because pyappify keeps trying the other
configured sources after the selected one fails.  Forcing a source here must
not silently fall back, so the preference is applied in
:func:`order_update_sources` and checked again before version listing,
package planning and downloading.

Diagnostics only keep source types and sanitized failure text.  CD-KEY values,
header credentials and URL query strings are never stored, logged or shown.
"""
from __future__ import annotations

import contextlib
import contextvars
import re
import threading
import urllib.parse

from ok import Logger

logger = Logger.get_logger(__name__)

SOURCE_AUTO = 'auto'
SOURCE_GITHUB = 'github'
SOURCE_HTTP = 'http'
SOURCE_MIRRORCHYAN = 'mirrorchyan'
PREFERENCE_CHOICES = (SOURCE_AUTO, SOURCE_GITHUB, SOURCE_MIRRORCHYAN)

# Stored in its own file (configs/update_source.json) so the preference lives
# only on the App update card, next to the existing GitHub mirror field.
STORAGE_NAME = 'update_source'
STORAGE_KEY = 'source'

_storage = None
_last_flow = None
_last_lock = threading.Lock()
_active_flow = contextvars.ContextVar('ok_spa_update_source_flow', default=None)

_MIRRORCHYAN_REASONS = {
    1001: ('MirrorChyan 请求参数无效', 'MirrorChyan rejected the request parameters'),
    7001: ('MirrorChyan CD-KEY 已过期', 'MirrorChyan CD-KEY has expired'),
    7002: ('MirrorChyan CD-KEY 无效', 'MirrorChyan CD-KEY is invalid'),
    7003: ('MirrorChyan CD-KEY 今日下载次数已达上限', "MirrorChyan CD-KEY reached today's download limit"),
    7004: ('MirrorChyan CD-KEY 不适用于此应用', 'MirrorChyan CD-KEY is not for this app'),
    7005: ('MirrorChyan CD-KEY 已被封禁', 'MirrorChyan CD-KEY is blocked'),
    8001: ('MirrorChyan 没有适用于当前系统或通道的更新包', 'MirrorChyan has no package for this system or channel'),
    8002: ('MirrorChyan 请求的 os 无效', 'MirrorChyan rejected os'),
    8003: ('MirrorChyan 请求的 arch 无效', 'MirrorChyan rejected arch'),
    8004: ('MirrorChyan 请求的 channel 无效', 'MirrorChyan rejected channel'),
    8009: ('测试 CD-KEY 不能下载此更新包', 'A test CD-KEY cannot download this package'),
}

_NETWORK_TOKENS = (
    'getaddrinfo', 'name or service not known', 'temporary failure in name resolution',
    'nodename nor servname', 'failed to establish', 'connection refused',
    'connection reset', 'connection aborted', 'timed out', 'timeout',
    'network is unreachable', 'no route to host', 'remote end closed',
)


def _tr(zh, en, zh_tw=None):
    from src.ui_text import tr

    return tr(zh, en, zh_tw)


def _settings():
    global _storage
    if _storage is None:
        from ok.util.config import Config
        _storage = Config(STORAGE_NAME, {STORAGE_KEY: SOURCE_AUTO})
    return _storage


def saved_preference() -> str:
    """Return the persisted preference, defaulting safely to Auto."""
    try:
        raw = _settings().get(STORAGE_KEY)
    except Exception as error:
        logger.debug(f'could not read update source preference: {error}')
        return SOURCE_AUTO
    value = str(raw or '').strip().lower()
    return value if value in PREFERENCE_CHOICES else SOURCE_AUTO


def save_preference(value) -> str:
    """Persist ``auto`` / ``github`` / ``mirrorchyan`` and clear stale status."""
    text = str(value or '').strip().lower() or SOURCE_AUTO
    if text not in PREFERENCE_CHOICES:
        raise ValueError(f'Unknown update source preference: {value!r}')
    config = _settings()
    if config.get(STORAGE_KEY) != text:
        config[STORAGE_KEY] = text
    clear_last_flow()
    return text


def clear_last_flow() -> None:
    global _last_flow
    with _last_lock:
        _last_flow = None


def validate_preference(value, sources, has_cdk) -> str:
    """Validate an explicit choice against the configured sources and CD-KEY."""
    text = str(value or '').strip().lower() or SOURCE_AUTO
    if text not in PREFERENCE_CHOICES:
        raise ValueError(f'Unknown update source preference: {value!r}')
    available = [str(source).strip().lower() for source in (sources or [])]
    if text == SOURCE_GITHUB and available and SOURCE_GITHUB not in available:
        raise ValueError(_tr(
            '当前版本未配置 GitHub 更新源，无法强制选择 GitHub。',
            'GitHub is not a configured update source in this build.',
        ))
    if text == SOURCE_MIRRORCHYAN:
        if available and SOURCE_MIRRORCHYAN not in available:
            raise ValueError(_tr(
                '当前版本未配置 MirrorChyan 更新源，无法选择 MirrorChyan。',
                'MirrorChyan is not a configured update source in this build.',
            ))
        if not has_cdk:
            raise ValueError(no_cdk_error())
    return text


def no_cdk_error() -> str:
    return _tr(
        'MirrorChyan 需要有效的 CD-KEY；请先保存 CD-KEY，或切回“自动”/选择 GitHub。',
        'MirrorChyan needs a valid CD-KEY. Save a CD-KEY first, or switch back to Auto / choose GitHub.',
    )


def source_unavailable_error(source) -> str:
    label = source_label(source)
    return _tr(
        f'当前版本未配置 {label} 更新源，无法使用 {label}。',
        f'{label} is not a configured update source in this build.', f"目前版本未設定 {label} 更新來源，無法使用 {label}。",
    )


def source_label(source) -> str:
    source = str(source or '').strip().lower()
    if source == SOURCE_AUTO:
        return _tr('自动', 'Auto')
    if source == SOURCE_GITHUB:
        return 'GitHub'
    if source == SOURCE_MIRRORCHYAN:
        return 'MirrorChyan'
    if source == SOURCE_HTTP:
        return _tr('下载服务器', 'Download server')
    return source or _tr('未知', 'unknown')


def _sanitize_text(text, app_dir=None) -> str:
    """Remove CD-KEYs, query strings and credential headers from error text."""
    value = str(text or '')
    try:
        from pyappify import package_update

        cdk = package_update._cdk(app_dir) if app_dir is not None else ''
    except Exception:
        cdk = ''
    if cdk:
        value = value.replace(cdk, '***')
    value = re.sub(r'(?i)([?&]cdk=)[^&\s]+', r'\1***', value)
    value = re.sub(r'(?is)\bheaders?\s*[:=]\s*\{[^}]*\}', 'headers: ***', value)
    value = re.sub(
        r'''(?i)['"]?\b(authorization|proxy-authorization|cookie|set-cookie|x-api-key)['"]?\s*[:=]\s*.*?(?='''
        r'''(?:['"]?\b(?:authorization|proxy-authorization|cookie|set-cookie|x-api-key)['"]?\s*[:=])|\r?\n|$)''',
        r'\1: *** ',
        value,
    )

    def strip_url(match):
        url = match.group(0)
        try:
            parts = urllib.parse.urlsplit(url)
            return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, '', ''))
        except Exception:
            return '[url]'

    value = re.sub(r'https?://[^\s;)\]}]+', strip_url, value)
    return value.strip()


def _readable_reason(source, raw) -> str:
    text = str(raw or '').strip()
    if not text:
        return _tr('未知错误', 'unknown error')
    low = text.lower()
    if source == SOURCE_MIRRORCHYAN:
        match = re.search(r'MirrorChyan error (\d+)', text)
        if match:
            code = int(match.group(1))
            reason = _MIRRORCHYAN_REASONS.get(code)
            if reason:
                return _tr(reason[0], reason[1])
        if 'cannot reach mirrorchyan' in low:
            detail = text.split(':', 1)[1].strip() if ':' in text else ''
            if detail:
                return _tr(f'无法连接 MirrorChyan（{detail}）', f'cannot reach MirrorChyan ({detail})', f"無法連線 MirrorChyan（{detail}）")
            return _tr('无法连接 MirrorChyan', 'cannot reach MirrorChyan')
        if 'mirrorchyan answered http' in low:
            return text.replace('MirrorChyan answered', _tr('MirrorChyan 返回', 'MirrorChyan answered'), 1)
        if 'mirrorchyan returned no version' in low:
            return _tr('MirrorChyan 未返回版本信息', 'MirrorChyan returned no version')
    if source == SOURCE_GITHUB:
        match = re.search(r'HTTP[^\d]{0,10}(\d{3})', text)
        if match:
            return _tr(f'GitHub 返回 HTTP {match.group(1)}', f'GitHub returned HTTP {match.group(1)}', f"GitHub 返回 HTTP {match.group(1)}")
        if 'does not match its sha256' in low:
            return _tr('下载文件校验失败', 'the downloaded file failed checksum verification')
        if any(token in low for token in _NETWORK_TOKENS):
            return _tr('无法连接 GitHub', 'cannot reach GitHub')
    if source == SOURCE_HTTP:
        if any(token in low for token in _NETWORK_TOKENS):
            return _tr('无法连接下载服务器', 'cannot reach the download server')
    if any(token in low for token in _NETWORK_TOKENS):
        return _tr('网络连接失败', 'network connection failed')
    if len(text) > 200:
        return text[:197] + '...'
    return text


def sanitize_error_text(text, app_dir=None) -> str:
    return _sanitize_text(text, app_dir)


def failure_text(flow, raw_error) -> str:
    return _failure_text(flow, raw_error)


def readable_reason(source, raw) -> str:
    return _readable_reason(source, raw)


def _raw_error_detail(raw) -> str:
    text = str(raw or '').strip()
    match = (
        re.match(r'No update source answered \((.*)\)$', text, re.S)
        or re.match(r'No update package for .*? \((.*)\)$', text, re.S)
    )
    if match:
        text = match.group(1).strip()
    return text or 'unknown error'


def _readable_detail(raw) -> str:
    text = _raw_error_detail(raw)
    parts = []
    for token in (part.strip() for part in text.split(';')):
        if not token:
            continue
        match = re.match(r'(mirrorchyan|github|http):\s*(.*)$', token, re.S)
        if match:
            parts.append(f"{source_label(match.group(1))}: {_readable_reason(match.group(1), match.group(2))}")
        elif token == 'no source':
            parts.append(_tr('没有可用的更新源', 'no update source'))
        else:
            parts.append(token)
    return '; '.join(parts) if parts else _tr('未知错误', 'unknown error')


def _new_flow(operation, app_dir=None, preference=None, has_cdk=None):
    preference = saved_preference() if preference is None else preference
    if has_cdk is None:
        try:
            from pyappify import package_update
            has_cdk = bool(package_update._cdk(app_dir)) if app_dir is not None else False
        except Exception:
            has_cdk = False
    return {
        'operation': operation,
        'app_dir': app_dir,
        'preference': preference,
        'has_cdk': bool(has_cdk),
        'attempts': [],
        'ordered': [],
        'plan_sources': [],
        'result_source': None,
        'fallback_from': None,
        'error': None,
    }


def record_attempt(flow, source, error=None) -> None:
    if flow is None:
        return
    flow['attempts'].append({
        'source': source,
        'ok': error is None,
        'error': None if error is None else _sanitize_text(
            _attempt_error_text(source, error), flow.get('app_dir')),
    })


def _attempt_error_text(source, error) -> str:
    text = str(error)
    code = getattr(error, 'code', None)
    if source == SOURCE_MIRRORCHYAN and isinstance(code, int):
        if not re.search(r'MirrorChyan error \d+', text):
            reason = _MIRRORCHYAN_REASONS.get(code)
            detail = _tr(reason[0], reason[1]) if reason else text
            return f'MirrorChyan error {code}: {detail}'
    return text


def _store_flow(flow) -> None:
    global _last_flow
    snapshot = dict(flow)
    snapshot['attempts'] = [dict(item) for item in flow.get('attempts') or []]
    snapshot['ordered'] = list(flow.get('ordered') or [])
    snapshot['plan_sources'] = list(flow.get('plan_sources') or [])
    with _last_lock:
        _last_flow = snapshot


def last_snapshot():
    with _last_lock:
        if _last_flow is None:
            return None
        snapshot = dict(_last_flow)
        snapshot['attempts'] = [dict(item) for item in _last_flow.get('attempts') or []]
        snapshot['ordered'] = list(_last_flow.get('ordered') or [])
        snapshot['plan_sources'] = list(_last_flow.get('plan_sources') or [])
        return snapshot


@contextlib.contextmanager
def tracked_flow(operation, *, app_dir=None, preference=None, has_cdk=None):
    """Track one update operation and publish its outcome for the About page."""
    flow = _new_flow(operation, app_dir, preference, has_cdk)
    token = _active_flow.set(flow)
    try:
        yield flow
    finally:
        _active_flow.reset(token)
        _store_flow(flow)


def _failure_text(flow, raw_error) -> str:
    preference = flow.get('preference') or SOURCE_AUTO
    app_dir = flow.get('app_dir')
    failures = [item for item in flow.get('attempts') or [] if not item.get('ok')]
    if failures:
        detail = '; '.join(
            f"{source_label(item['source'])}: {_readable_reason(item['source'], item.get('error'))}"
            for item in failures
        )
    else:
        if preference in (SOURCE_GITHUB, SOURCE_MIRRORCHYAN):
            if getattr(raw_error, 'code', None) is not None:
                raw = _attempt_error_text(preference, raw_error)
            else:
                raw = _raw_error_detail(_sanitize_text(str(raw_error), app_dir))
            raw = _sanitize_text(raw, app_dir)
            detail = _readable_reason(preference, raw)
        else:
            detail = _readable_detail(_sanitize_text(str(raw_error), app_dir))
    if preference in (SOURCE_GITHUB, SOURCE_MIRRORCHYAN):
        label = source_label(preference)
        return _tr(
            f'已强制使用 {label}，但更新失败：{detail}。未回退到其他源；请重试或切回“自动”。',
            f'{label} is selected, but the update failed: {detail}. No fallback was tried; retry or switch back to Auto.', f"已強制使用 {label}，但更新失敗：{detail}。未回退到其他源；請重試或切回「自動」。",
        )
    return _tr(
        f'自动选择更新源失败：{detail}。请检查网络后重试。',
        f'Automatic update source selection failed: {detail}. Check the connection and retry.', f"自動選擇更新來源失敗：{detail}。請檢查網路後重試。",
    )


def _successful_source(flow):
    successes = [item for item in flow.get('attempts') or [] if item.get('ok')]
    if successes:
        return successes[-1].get('source')
    return flow.get('result_source')


def status_text(info=None, snapshot=None) -> str:
    """Describe the effective source and why it is used (or why it failed)."""
    info = info or {}
    sources = [str(source).strip().lower() for source in (info.get('sources') or [])]
    has_cdk = bool(info.get('has_mirrorchyan_cdk'))
    preference = saved_preference()
    snap = last_snapshot() if snapshot is None else snapshot
    usable = (
        isinstance(snap, dict)
        and snap.get('preference') == preference
        and bool(snap.get('has_cdk')) == has_cdk
    )
    if not usable:
        snap = None

    if preference == SOURCE_MIRRORCHYAN and not has_cdk:
        return no_cdk_error()
    if preference == SOURCE_GITHUB and sources and SOURCE_GITHUB not in sources:
        return _tr(
            '已选择强制使用 GitHub，但当前版本未配置 GitHub 更新源。',
            'GitHub is selected, but this build has no GitHub update source configured.',
        )
    if preference == SOURCE_MIRRORCHYAN and sources and SOURCE_MIRRORCHYAN not in sources:
        return _tr(
            '已选择强制使用 MirrorChyan，但当前版本未配置 MirrorChyan 更新源。',
            'MirrorChyan is selected, but this build has no MirrorChyan update source configured.',
        )

    effective = _successful_source(snap) if snap else None
    if preference == SOURCE_AUTO:
        if not effective:
            if has_cdk and SOURCE_MIRRORCHYAN in sources:
                effective = SOURCE_MIRRORCHYAN
            elif SOURCE_GITHUB in sources:
                effective = SOURCE_GITHUB
            else:
                remaining = [source for source in sources if source != SOURCE_MIRRORCHYAN]
                effective = remaining[0] if remaining else None
    elif not effective:
        effective = preference

    if snap and snap.get('error'):
        return snap['error']
    if not effective:
        return _tr('尚未配置可用的更新源。', 'No update source is configured.')

    label = source_label(effective)
    failed = [item for item in (snap or {}).get('attempts') or [] if not item.get('ok')]
    fallback_from = snap.get('fallback_from') if snap else None
    if snap and preference == SOURCE_AUTO and not fallback_from and failed and failed[0].get('source') != effective:
        fallback_from = failed[0].get('source')
    if preference == SOURCE_AUTO and fallback_from and fallback_from != effective:
        from_label = source_label(fallback_from)
        reason = (
            _readable_reason(failed[0].get('source'), failed[0].get('error'))
            if failed else _tr(
                f'{from_label} 未提供可用的更新包',
                f'{from_label} did not provide a usable update package', f"{from_label} 未提供可用的更新包",
            )
        )
        return _tr(
            f'当前生效：{label}（自动回退：{source_label(fallback_from)} 失败：{reason}）',
            f'Effective source: {label} (Auto fallback: {source_label(fallback_from)} failed: {reason})', f"目前生效：{label}（自動回退：{source_label(fallback_from)} 失敗：{reason}）",
        )
    if preference in (SOURCE_GITHUB, SOURCE_MIRRORCHYAN):
        return _tr(f'当前生效：{label}（用户强制）', f'Effective source: {label} (selected by user)', f"目前生效：{label}（使用者選定）")
    if effective == SOURCE_MIRRORCHYAN:
        return _tr(
            '当前生效：MirrorChyan（自动：已保存 CD-KEY，优先使用 MirrorChyan）',
            'Effective source: MirrorChyan (Auto: CD-KEY saved, MirrorChyan preferred)',
        )
    if effective == SOURCE_GITHUB and not has_cdk:
        return _tr(
            '当前生效：GitHub（自动：未保存 CD-KEY，使用 GitHub）',
            'Effective source: GitHub (Auto: no CD-KEY saved, using GitHub)',
        )
    return _tr(f'当前生效：{label}（自动）', f'Effective source: {label} (Auto)', f"目前生效：{label}（自動）")


def order_update_sources(app_dir, sources):
    """Order update sources for the saved preference.

    Auto keeps the existing rule (CD-KEY: MirrorChyan then GitHub; no CD-KEY:
    GitHub then other sources, never MirrorChyan).  A forced choice returns
    only that source so pyappify cannot silently fall back to another one.
    """
    from pyappify import package_update

    sources = list(sources or [])
    preference = saved_preference()
    if preference == SOURCE_GITHUB:
        return [source for source in sources if source.get('type') == SOURCE_GITHUB]
    if preference == SOURCE_MIRRORCHYAN:
        return [source for source in sources if source.get('type') == SOURCE_MIRRORCHYAN]

    has_cdk = bool(package_update._cdk(app_dir))
    preferred = (
        (package_update.SOURCE_MIRRORCHYAN, package_update.SOURCE_GITHUB)
        if has_cdk else (package_update.SOURCE_GITHUB,)
    )
    ordered = [
        source for source_type in preferred
        for source in sources if source.get('type') == source_type
    ]
    for source in sources:
        if source.get('type') == package_update.SOURCE_MIRRORCHYAN:
            continue
        if not any(source is selected for selected in ordered):
            ordered.append(source)
    flow = _active_flow.get()
    if flow is not None:
        flow['ordered'] = [source.get('type') for source in ordered]
    return ordered


def _wrap_source_helper(package_update, name, source_type):
    original = getattr(package_update, name)
    if _is_wrapped(original):
        return

    def wrapper(*args, **kwargs):
        flow = _active_flow.get()
        try:
            result = original(*args, **kwargs)
        except InterruptedError:
            raise
        except Exception as error:
            record_attempt(flow, source_type, error)
            raise
        record_attempt(flow, source_type, None)
        return result

    wrapper._ok_spa_update_source_wrapper = source_type
    wrapper.__wrapped__ = original
    setattr(package_update, name, wrapper)


_routing_originals = {}
_routing_wrapped = False


def _is_wrapped(function) -> bool:
    return '_ok_spa_update_source_wrapper' in getattr(function, '__dict__', {})


def _safe_app_dir(package_update):
    try:
        return package_update.find_app_dir()
    except Exception:
        return None


def _module_has_cdk(package_update, app_dir):
    try:
        return bool(package_update._cdk(app_dir)) if app_dir is not None else False
    except Exception:
        return False


def install_update_source_routing(package_update) -> bool:
    """Wrap pyappify's listing/planning/download entry points once.

    The wrappers only add preference routing and diagnostics; the real work
    stays in pyappify.  They are marked so re-installation after a partial
    reset never nests wrappers.
    """
    global _routing_wrapped
    if _routing_wrapped:
        return True

    _wrap_source_helper(package_update, '_github_versions', SOURCE_GITHUB)
    _wrap_source_helper(package_update, '_http_versions', SOURCE_HTTP)
    _wrap_source_helper(package_update, '_mirrorchyan_versions', SOURCE_MIRRORCHYAN)

    original_get_version_list = package_update.get_version_list
    if not _is_wrapped(original_get_version_list):
        _routing_originals['get_version_list'] = original_get_version_list

        def get_version_list_with_source(*args, **kwargs):
            app_dir = _safe_app_dir(package_update)
            preference = saved_preference()
            has_cdk = _module_has_cdk(package_update, app_dir)
            if preference == SOURCE_MIRRORCHYAN and not has_cdk:
                message = no_cdk_error()
                with tracked_flow('check', app_dir=app_dir, preference=preference, has_cdk=False) as flow:
                    flow['error'] = message
                raise package_update.PackageUpdateError(message)
            with tracked_flow('check', app_dir=app_dir, preference=preference,
                              has_cdk=has_cdk) as flow:
                try:
                    result = original_get_version_list(*args, **kwargs)
                except InterruptedError:
                    raise
                except Exception as error:
                    message = _failure_text(flow, error)
                    flow['error'] = message
                    if isinstance(error, package_update.PackageUpdateError):
                        raise package_update.PackageUpdateError(message) from None
                    raise package_update.PackageUpdateError(message) from None
                flow['result_source'] = _successful_source(flow)
                return result

        get_version_list_with_source._ok_spa_update_source_wrapper = 'get_version_list'
        get_version_list_with_source.__wrapped__ = original_get_version_list
        package_update.get_version_list = get_version_list_with_source

    original_package_plan = package_update._package_plan
    if not _is_wrapped(original_package_plan):
        _routing_originals['_package_plan'] = original_package_plan

        def package_plan_with_source(app_dir, package, version, timeout):
            preference = saved_preference()
            if preference == SOURCE_MIRRORCHYAN and not _module_has_cdk(package_update, app_dir):
                raise package_update.PackageUpdateError(no_cdk_error())
            active = _active_flow.get()
            if active is not None:
                return _run_plan_with_flow(active, original_package_plan, app_dir, package, version, timeout, package_update)
            with tracked_flow('plan', app_dir=app_dir, preference=preference,
                              has_cdk=_module_has_cdk(package_update, app_dir)) as flow:
                try:
                    return _run_plan_with_flow(flow, original_package_plan, app_dir, package, version, timeout, package_update)
                except InterruptedError:
                    raise
                except Exception as error:
                    message = _failure_text(flow, error)
                    flow['error'] = message
                    if isinstance(error, package_update.PackageUpdateError):
                        raise package_update.PackageUpdateError(message) from None
                    raise package_update.PackageUpdateError(message) from None

        package_plan_with_source._ok_spa_update_source_wrapper = '_package_plan'
        package_plan_with_source.__wrapped__ = original_package_plan
        package_update._package_plan = package_plan_with_source

    original_update_to_version = package_update.update_to_version
    if not _is_wrapped(original_update_to_version):
        _routing_originals['update_to_version'] = original_update_to_version

        def update_to_version_with_source(version, *args, **kwargs):
            app_dir = _safe_app_dir(package_update)
            preference = saved_preference()
            has_cdk = _module_has_cdk(package_update, app_dir)
            if preference == SOURCE_MIRRORCHYAN and not has_cdk:
                message = no_cdk_error()
                with tracked_flow('update', app_dir=app_dir, preference=preference, has_cdk=False) as flow:
                    flow['error'] = message
                raise package_update.PackageUpdateError(message)
            with tracked_flow('update', app_dir=app_dir, preference=preference,
                              has_cdk=has_cdk) as flow:
                try:
                    result = original_update_to_version(version, *args, **kwargs)
                except InterruptedError:
                    raise
                except Exception as error:
                    message = _failure_text(flow, error)
                    flow['error'] = message
                    if isinstance(error, package_update.PackageUpdateError):
                        raise package_update.PackageUpdateError(message) from None
                    raise package_update.PackageUpdateError(message) from None
                flow['result_source'] = _successful_source(flow)
                return result

        update_to_version_with_source._ok_spa_update_source_wrapper = 'update_to_version'
        update_to_version_with_source.__wrapped__ = original_update_to_version
        package_update.update_to_version = update_to_version_with_source

    _routing_wrapped = True
    return True


def _run_plan_with_flow(flow, original_package_plan, app_dir, package, version, timeout, package_update):
    try:
        plan, notes = original_package_plan(app_dir, package, version, timeout)
    except Exception:
        raise
    plan_sources = []
    for item in plan or []:
        source = item[3] if len(item) > 3 else None
        if source and source not in plan_sources:
            plan_sources.append(source)
    flow['plan_sources'] = plan_sources
    if plan_sources:
        flow['result_source'] = plan_sources[0]
        ordered = flow.get('ordered') or []
        if flow.get('preference') == SOURCE_AUTO and ordered and plan_sources[0] != ordered[0]:
            flow['fallback_from'] = ordered[0]
    return plan, notes


def uninstall_update_source_routing(package_update=None) -> None:
    """Restore wrapped pyappify functions (used by tests after installation)."""
    global _routing_wrapped
    if package_update is None:
        from pyappify import package_update as module
        package_update = module
    for name in ('get_version_list', '_package_plan', 'update_to_version'):
        original = _routing_originals.pop(name, None)
        if original is not None and _is_wrapped(getattr(package_update, name, None)):
            setattr(package_update, name, original)
    for name in ('_github_versions', '_http_versions', '_mirrorchyan_versions'):
        current = getattr(package_update, name, None)
        if _is_wrapped(current):
            setattr(package_update, name, getattr(current, '__wrapped__', current))
    _routing_originals.clear()
    _routing_wrapped = False
    clear_last_flow()
