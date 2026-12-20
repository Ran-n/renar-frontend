#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/20 13:13:16.440712
Revised: 2026/12/20 13:18:44.746082

The look of Android's own bars, the status bar above the app and the navigation bar below it, as part of a theme.
"""

import flet as ft


def system_bar_style(mode: ft.ThemeMode, background: str) -> ft.SystemOverlayStyle:
    """The bars over a page of ``mode`` painted ``background``: the page's colour behind both, and icons that stand out
    on it. A theme without this leaves the navigation bar black and the status icons to each app bar's guess."""
    icons = ft.Brightness.DARK if mode == ft.ThemeMode.LIGHT else ft.Brightness.LIGHT
    return ft.SystemOverlayStyle(
        status_bar_color=ft.Colors.TRANSPARENT,  # an app bar that tints on scroll shows through
        status_bar_icon_brightness=icons,
        enforce_system_status_bar_contrast=False,
        system_navigation_bar_color=background,
        system_navigation_bar_icon_brightness=icons,
        enforce_system_navigation_bar_contrast=False,
    )
