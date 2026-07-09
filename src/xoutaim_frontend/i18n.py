#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/08 09:41:58.707051
Revised: 2026/07/09 08:49:16.215673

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

from translations import TRANSLATIONS

_log = logging.getLogger(__name__)

LANG_KEY = "xoutaim.lang"
DEFAULT_LANG = "en"

# code -> native name (never translated: each language names itself)
LANGUAGES = {
    "en": "English",
    "gl": "Galego",
    "pt": "Português",
    "es": "Español",
    "eo": "Esperanto",
}

_FLAGS_DIR = Path(__file__).parent / "assets" / "flags"


def get_lang(page: ft.Page) -> str:
    return getattr(page, "_xoutaim_lang", DEFAULT_LANG)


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


def apply_lang(page: ft.Page, code: str, user_id: int | None = None, save: bool = True) -> None:
    page._xoutaim_lang = code if code in LANGUAGES else DEFAULT_LANG
    if save:
        try:
            page.client_storage.set(_storage_key(user_id), page._xoutaim_lang)
        except Exception:
            # language still applies this session; it just won't persist
            _log.warning("could not save language preference", exc_info=True)


def load_saved_lang(page: ft.Page, user_id: int | None = None) -> str:
    try:
        code = page.client_storage.get(_storage_key(user_id)) or DEFAULT_LANG
    except Exception:
        _log.warning("could not read saved language — using default", exc_info=True)
        code = DEFAULT_LANG
    apply_lang(page, code, save=False)
    return get_lang(page)


@cache
def _flag_b64(code: str) -> str | None:
    try:
        return base64.b64encode((_FLAGS_DIR / f"{code}.png").read_bytes()).decode()
    except OSError:
        return None


def flag_image(code: str, height: int = 22) -> ft.Control:
    """Small rounded flag of a language; falls back to the code as text."""
    b64 = _flag_b64(code)
    if b64:
        return ft.Image(
            src_base64=b64,
            width=round(height * 1.5),
            height=height,
            fit=ft.ImageFit.COVER,
            border_radius=3,
        )
    return ft.Text(code.upper(), size=max(10, height - 8), weight=ft.FontWeight.BOLD)
