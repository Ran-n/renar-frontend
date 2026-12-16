#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 22:50:09.163358
Revised: 2026/12/13 22:50:09.163358

The error line a screen shows when its load fails, with a "Try again" that runs
the load once more. One shape for every screen, so a failed load never leaves
the user with no way to retry it.
"""

from collections.abc import Callable

import flet as ft

from branding.text_colors import text_error
from i18n import tr


def failure_with_retry(page: ft.Page, message: str, retry: Callable[[], None]) -> ft.Column:
    """`message` in the error colour, and a "Try again" button that calls `retry`.

    `retry` is the screen's own reload: it shows the loading placeholder and
    runs its load on a worker thread (never a direct call on the UI thread)."""
    return ft.Column(
        [
            ft.Text(message, color=text_error()),
            ft.OutlinedButton(tr(page)("Try again"), icon=ft.Icons.REFRESH, on_click=lambda e: retry()),
        ],
        spacing=8,
    )
