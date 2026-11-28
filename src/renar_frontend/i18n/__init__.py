#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/08 09:41:58.707051
Revised: 2026/11/25 09:21:19.094581

UI languages. English is the default; translation tables live in
translations.py and use the English source string as the key, so an
untranslated (or brand-new) string simply shows in English.

Usage in a view:

    from i18n import tr
    _ = tr(page)
    ft.Text(_("Library"))
    _('Delete "{title}"?').format(title=item["title"])
"""

import base64
import logging
from collections.abc import Callable
from functools import cache
from pathlib import Path

import flet as ft

from i18n.translations import TRANSLATIONS

_log = logging.getLogger(__name__)

LANG_KEY = "renar.lang"
DEFAULT_LANG = "en"

# code -> native name (never translated: each language names itself)
LANGUAGES = {
    "en": "English",
    "gl": "Galego",
    "pt": "Português",
    "es": "Español",
    "eo": "Esperanto",
}

_FLAGS_DIR = Path(__file__).parent.parent / "assets" / "flags"


def get_lang(page: ft.Page) -> str:
    return getattr(page, "_renar_lang", DEFAULT_LANG)


def get_show_original_titles(page: ft.Page) -> bool:
    return getattr(page, "_renar_show_original_titles", False)


def set_show_original_titles(page: ft.Page, value: bool) -> None:
    page._renar_show_original_titles = value


def tr(page: ft.Page) -> Callable[[str], str]:
    """Translate function bound to the page's current language."""
    table = TRANSLATIONS.get(get_lang(page)) or {}

    def _(text: str) -> str:
        return table.get(text, text)

    return _


def _storage_key(user_id: int | None) -> str:
    # each account gets its own slot; the bare key is only for the
    # pre-login screens, where there's no account yet to scope it to
    return f"{LANG_KEY}.{user_id}" if user_id is not None else LANG_KEY


async def apply_lang(page: ft.Page, code: str, user_id: int | None = None, save: bool = True) -> None:
    page._renar_lang = code if code in LANGUAGES else DEFAULT_LANG
    if save:
        try:
            prefs = ft.SharedPreferences()
            await prefs.set(_storage_key(user_id), page._renar_lang)
            if user_id is not None:
                # also mirror to the bare pre-login slot, so the login screen
                # (which has no account to scope to) shows the language last
                # used instead of whatever was picked before the first login
                await prefs.set(LANG_KEY, page._renar_lang)
        except Exception:
            # language still applies this session; it just won't persist
            _log.warning("could not save language preference", exc_info=True)


async def load_saved_lang(page: ft.Page, user_id: int | None = None) -> str:
    try:
        code = await ft.SharedPreferences().get(_storage_key(user_id)) or DEFAULT_LANG
    except Exception:
        _log.warning("could not read saved language — using default", exc_info=True)
        code = DEFAULT_LANG
    await apply_lang(page, code, save=False)
    return get_lang(page)


@cache
def _flag_b64(code: str) -> str | None:
    try:
        return base64.b64encode((_FLAGS_DIR / f"{code}.png").read_bytes()).decode()
    except OSError:
        _log.warning("no flag image for the language %s: showing its code", code, exc_info=True)
        return None


def flag_image(code: str, height: int = 22) -> ft.Control:
    """Small rounded flag of a language; falls back to the code as text."""
    b64 = _flag_b64(code)
    if b64:
        return ft.Image(
            src=b64,
            width=round(height * 1.5),
            height=height,
            fit=ft.BoxFit.COVER,
            border_radius=3,
        )
    return ft.Text(code.upper(), size=max(10, height - 8), weight=ft.FontWeight.BOLD)
