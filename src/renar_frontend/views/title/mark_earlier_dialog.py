#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/21 15:55:35.920893
Revised: 2026/11/25 10:52:59.177800

Confirmation dialogs for episode-marking gaps, in both directions: marking
an episode watched that skips over earlier unwatched ones (in the same
season or any earlier season) offers to catch those up; unwatching an
episode that has later watched ones after it (same or later season) offers
to unmark those too.
"""

import flet as ft

from i18n import tr
from views.ui import close_dialog


def open_mark_earlier_dialog(page: ft.Page, count: int, on_confirm):
    _ = tr(page)

    def confirm(e):
        close_dialog(page, dialog)
        on_confirm()

    dialog = ft.AlertDialog(
        title=ft.Text(_("Mark earlier episodes too?")),
        content=ft.Text(
            _("You skipped {count} unwatched episode(s) before this one. Mark them as watched as well?").format(
                count=count
            )
        ),
        actions=[
            ft.IconButton(
                ft.Icons.CLOSE, tooltip=_("No, just this one"), on_click=lambda e: close_dialog(page, dialog)
            ),
            ft.IconButton(ft.Icons.CHECK, tooltip=_("Mark them too"), on_click=confirm),
        ],
    )
    page.show_dialog(dialog)


def open_unmark_later_dialog(page: ft.Page, count: int, on_confirm):
    """Mirror of open_mark_earlier_dialog for the opposite direction: offered
    when unwatching an episode that has later watched episodes after it."""
    _ = tr(page)

    def confirm(e):
        close_dialog(page, dialog)
        on_confirm()

    dialog = ft.AlertDialog(
        title=ft.Text(_("Unmark later episodes too?")),
        content=ft.Text(
            _("{count} later episode(s) are still marked watched. Unmark them as well?").format(count=count)
        ),
        actions=[
            ft.IconButton(
                ft.Icons.CLOSE, tooltip=_("No, just this one"), on_click=lambda e: close_dialog(page, dialog)
            ),
            ft.IconButton(ft.Icons.CHECK, tooltip=_("Unmark them too"), on_click=confirm),
        ],
    )
    page.show_dialog(dialog)
