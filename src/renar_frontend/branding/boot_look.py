#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/02 22:47:35.711674
Revised: 2026/12/02 22:47:35.711674

What the phone's boot screen paints before Python runs, when nobody chose a theme on the device.

The boot screen (flutter_packages/flet_apk_installer, boot_screen.dart) reads the saved theme from SharedPreferences.
With none saved, the first screen still has a look of its own: signed out (or on the welcome tour) it follows the OS,
Gruvbox light or the dark default on the signed-out tonal surface; signed in it's the default theme. The boot screen
can't tell which from the theme keys, so the app records it here, under BOOT_FOLLOWS_OS_KEY, each time it changes. A
first launch has no record yet and is always signed out, so the boot screen's own default is "follows the OS".
"""

import logging

import flet as ft

_log = logging.getLogger(__name__)

# True: the first screen follows the OS (signed out, or the welcome tour); False: the default theme (signed in).
BOOT_FOLLOWS_OS_KEY = "renar.boot_follows_os"

# The platforms whose app has the boot screen; web, Windows and the other desktops paint their own splash.
_BOOT_SCREEN_PLATFORMS = (ft.PagePlatform.ANDROID, ft.PagePlatform.IOS)


def has_boot_screen(page: ft.Page) -> bool:
    """Whether `page` runs in an app that shows the boot screen (the Android and iOS builds, not a phone's browser)."""
    return not page.web and page.platform in _BOOT_SCREEN_PLATFORMS


def remember_boot_look(page: ft.Page, follows_os: bool) -> None:
    """Record for the next cold start whether its first screen follows the OS. Written once per change, off the
    caller's path: it's a round trip to the client, and a sync route handler calls this."""
    if not has_boot_screen(page) or getattr(page, "_renar_boot_follows_os", None) == follows_os:
        return
    page._renar_boot_follows_os = follows_os

    async def save() -> None:
        try:
            await ft.SharedPreferences().set(BOOT_FOLLOWS_OS_KEY, follows_os)
        except Exception:
            # The next boot screen may show the other look for a moment; the app itself is unaffected.
            _log.warning("could not record the boot screen's look", exc_info=True)

    page.run_task(save)


def signed_out_boot_looks() -> dict[bool, tuple[str, str | None]]:
    """{is_light: (background, accent)} of the first screen that follows the OS: the signed-out tonal surface and the
    Gruvbox accent of that brightness, as signed_out_background() and the theme's own accents paint them."""
    from .themes import DEFAULT_THEME, SIGNED_OUT_LIGHT_THEME, THEMES, signed_out_tonal

    looks = {}
    for is_light, theme in ((True, SIGNED_OUT_LIGHT_THEME), (False, DEFAULT_THEME)):
        accent = THEMES[theme].get("accents", {}).get("yellow")
        looks[is_light] = (
            signed_out_tonal(is_light),
            accent if isinstance(accent, str) and accent[:1] == "#" else None,
        )
    return looks
