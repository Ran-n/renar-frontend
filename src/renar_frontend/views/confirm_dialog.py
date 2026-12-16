#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:39:40.338416
Revised: 2026/12/13 22:53:10.507910

"Are you sure?" for an action that deletes something for good.
"""

from collections.abc import Callable
from dataclasses import dataclass

import flet as ft

from branding.text_colors import text_error
from i18n import tr
from views.ui import close_dialog


@dataclass(frozen=True)
class Confirmation:
    """The already translated words of one question."""

    title: str
    body: str
    action: str


def open_confirm_dialog(page: ft.Page, words: Confirmation, on_confirm: Callable[[], None]) -> None:
    """Ask, close, then run `on_confirm`, once however often it is tapped."""
    _ = tr(page)
    answered = False

    def confirm(e) -> None:
        nonlocal answered
        if answered:
            return
        answered = True
        close_dialog(page, dialog)
        on_confirm()

    dialog = ft.AlertDialog(
        title=ft.Text(words.title),
        content=ft.Text(words.body),
        actions=[
            ft.TextButton(_("Cancel"), on_click=lambda e: close_dialog(page, dialog)),
            ft.TextButton(words.action, style=ft.ButtonStyle(color=text_error()), on_click=confirm),
        ],
    )
    page.show_dialog(dialog)
