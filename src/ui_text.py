"""Small shared helpers for inline bilingual UI copy.

The ok-script views translate task/config strings through Qt's catalog.  Custom
widgets sometimes need a short inline choice between Simplified Chinese,
Traditional Chinese (Taiwan) and English before a catalog entry exists; keep
that decision in one place.

Traditional Chinese copy for the existing ``tr(zh, en)`` call sites lives in
:mod:`src.ui_text_zh_tw`, keyed by the ``(zh, en)`` pair so call sites do not
need a third argument.  A pair missing from that table falls back to the
Simplified Chinese text, which stays readable for Traditional Chinese users
instead of switching the whole widget to English.
"""
from __future__ import annotations


def uses_simplified_chinese(locale) -> bool:
    """Return whether a QLocale selects Simplified Chinese UI text."""
    from PySide6.QtCore import QLocale

    if not isinstance(locale, QLocale):
        return False
    return locale.language() == QLocale.Language.Chinese and locale.script() in (
        QLocale.Script.SimplifiedHanScript,
        QLocale.Script.AnyScript,
    )


def uses_traditional_chinese(locale) -> bool:
    """Return whether a QLocale selects Traditional Chinese UI text.

    The script decides, not the territory: ok-script's built-in
    ``CHINESE_TRADITIONAL`` locale is ``QLocale(Chinese,
    TraditionalChineseScript)`` with no explicit territory, and zh_TW,
    zh_HK and zh_MO all share the Traditional Han script.
    """
    from PySide6.QtCore import QLocale

    if not isinstance(locale, QLocale):
        return False
    return (
        locale.language() == QLocale.Language.Chinese
        and locale.script() == QLocale.Script.TraditionalHanScript
    )


def _configured_locale():
    from ok.ui.qt.common.config import cfg

    return cfg.language.value


def uses_simplified_chinese_ui() -> bool:
    """Whether the configured interface language is Simplified Chinese."""
    return uses_simplified_chinese(_configured_locale())


def uses_traditional_chinese_ui() -> bool:
    """Whether the configured interface language is Traditional Chinese."""
    return uses_traditional_chinese(_configured_locale())


def ui_language() -> str:
    """Return ``zh_CN``, ``zh_TW`` or ``en`` for the configured UI language."""
    locale = _configured_locale()
    if uses_simplified_chinese(locale):
        return "zh_CN"
    if uses_traditional_chinese(locale):
        return "zh_TW"
    return "en"


def traditional_chinese_text(zh: str, en: str) -> str:
    """Return the Taiwan Traditional Chinese form of an inline string pair.

    Falls back to the Simplified Chinese text when the pair is not in the
    central table yet.
    """
    from src.ui_text_zh_tw import ZH_TW_TEXT

    return ZH_TW_TEXT.get((zh, en), zh)


def tr(zh: str, en: str, zh_tw: str | None = None) -> str:
    """Pick Simplified Chinese, Traditional Chinese or English UI copy.

    ``zh_tw`` is only needed for sentences assembled at runtime (f-strings),
    whose finished text cannot be a key in the central table; static pairs
    are looked up by ``(zh, en)`` instead.
    """
    language = ui_language()
    if language == "zh_CN":
        return zh
    if language == "zh_TW":
        return zh_tw if zh_tw is not None else traditional_chinese_text(zh, en)
    return en
