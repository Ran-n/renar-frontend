#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 13:04:37.629898
Revised: 2026/12/23 18:36:06.634787

The account's theme on this device: a built-in theme picked on one device shows on the
account's others. The picker saves each pick on the server (views/profile/profile_view.py);
this applies it at sign-in and at every answer about the account (main.py). A theme the user
built stays on the device it was built on, and a device showing one keeps it.
"""

import logging

import flet as ft

from .themes import DEFAULT_THEME, THEMES, apply_theme, get_custom_theme, get_theme, theme_was_chosen

_log = logging.getLogger(__name__)


async def apply_account_theme(page: ft.Page, user: dict) -> None:
    """Show and keep ``user``'s theme when this device has another built-in one."""
    name = user.get("theme")  # never logged: nothing of the account's answer is
    if name is None or get_custom_theme(page) is not None:
        return
    # until a theme is picked the device shows the default, or follows the OS on the welcome tour: not a choice
    shown = get_theme(page) if theme_was_chosen(page) else DEFAULT_THEME
    if name == shown:
        return
    if name not in THEMES:
        _log.warning("the account's theme is not one this version has — keeping this device's")
        return
    if THEMES[name].get("premium") and not user.get("is_premium"):
        _log.info("the account's theme needs premium, which has ended — keeping this device's")
        return
    await apply_theme(page, name)
    page.update()  # the settings check repaints only when the account's settings changed since the last one
