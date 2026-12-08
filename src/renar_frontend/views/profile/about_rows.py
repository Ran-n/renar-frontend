#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 17:46:34.624363
Revised: 2026/11/30 08:43:39.464731

Profile → About rows that show Breren, the author and the license: the Breren logo
in the brightness of the active theme, the author's contact, and the `mailto:`
links. Only public links are shown here; the repositories are private.
"""

import base64
import logging
from functools import cache
from pathlib import Path

import flet as ft

from branding import follow_theme
from branding.themes import is_light_theme
from licenses import app_license_name

_log = logging.getLogger(__name__)

_ASSETS = Path(__file__).resolve().parent.parent.parent / "assets"

AUTHOR_NAME = "Ran#"
AUTHOR_EMAIL = "ran.hash@proton.me"
BREREN_URL = "https://breren.com"
BREREN_SITE = "breren.com"
LOGO_SIZE = 40  # the rule's 40 to 56 px range; the simplified square mark is never used


def author_mailto() -> str:
    return f"mailto:{AUTHOR_EMAIL}"


def problem_mailto(version: str) -> str:
    return f"mailto:{AUTHOR_EMAIL}?subject=Renar%20{version}%20problem"


@cache  # read once: the views are built on the UI loop
def _svg_data(name: str) -> str | None:
    try:
        return base64.b64encode((_ASSETS / name).read_bytes()).decode()
    except OSError:
        _log.error("Breren logo asset missing: %s", name, exc_info=True)
        return None


def _mark_for(page: ft.Page) -> str | None:
    """The copy of the mark for the theme's brightness. flutter_svg ignores the file's
    media query, so the dark-background copy is picked on a dark theme, the light one on a light theme."""
    return _svg_data("breren-logo-light.svg" if is_light_theme(page) else "breren-logo-dark.svg")


def breren_logo(page: ft.Page) -> ft.Control:
    """The original Breren mark at LOGO_SIZE, following the theme when it changes."""
    data = _mark_for(page)
    if data is None:
        return ft.Icon(ft.Icons.BROKEN_IMAGE_OUTLINED, size=LOGO_SIZE)
    logo = ft.Image(src=data, width=LOGO_SIZE, height=LOGO_SIZE, fit=ft.BoxFit.CONTAIN)
    follow_theme(page, logo, _mark_for)
    return logo


def license_title(_) -> str:
    """The License row's title, "PayBack License (PBL) v2.0", read from the app's LICENSE."""
    try:
        return app_license_name()
    except (OSError, ValueError, KeyError, TypeError):
        _log.error("the app's license can't be read; the License row shows a plain title", exc_info=True)
        return _("License")
