#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/15 00:29:05.040294
Revised: 2026/12/14 18:33:35.638934

Blocking a user: the confirmation dialog, the API call, the snackbar and
the error handling, in one place so the profile, comment and review screens
all behave the same.

A confirmation is asked (unlike follow or report) because a block is the one
social action with side effects the user can't see coming: it silently ends
the follows in both directions, and undoing it doesn't bring them back.
"""

from collections.abc import Callable

import flet as ft

from api_client import ApiClient
from branding.text_colors import text_error
from i18n import tr
from views.ui import close_dialog, make_notifier, run_action

BLOCK_ICON = ft.Icons.BLOCK


def block_menu_item(label: str, on_click: Callable) -> ft.PopupMenuItem:
    """The overflow-menu entry that starts a block ("Block" on a profile,
    "Block author" on a comment or review)."""
    return ft.PopupMenuItem(content=ft.Text(label), icon=BLOCK_ICON, on_click=on_click)


# Size reason: over the limits until BACKLOG B61 splits it.
def confirm_block(page: ft.Page, api: ApiClient, user_id: int, username: str, on_done: Callable[[], None]) -> None:
    """Ask before blocking `username`. Confirming blocks them, says so in a
    snackbar and calls `on_done` (the caller's refresh). Cancel does
    nothing. A failed call closes the dialog, shows the error and skips
    `on_done`, so the screen stays as it was."""
    _ = tr(page)
    notify = make_notifier(page)
    block_button = ft.TextButton(_("Block"), style=ft.ButtonStyle(color=text_error()))

    def on_blocked():
        close_dialog(page, dialog)
        notify(_("{username} blocked").format(username=username))
        on_done()

    def on_error(msg: str):
        close_dialog(page, dialog)
        notify(msg, error=True)

    def confirm(e):
        run_action(
            page,
            api,
            lambda: api.block_user(user_id),
            on_error=on_error,
            unreachable_msg=_("Cannot reach server"),
            on_success=on_blocked,
            gone="That was deleted meanwhile.",
            busy_control=block_button,
        )

    block_button.on_click = confirm
    dialog = ft.AlertDialog(
        title=ft.Text(_("Block {username}?").format(username=username)),
        content=ft.Text(
            _("You won't see each other's comments, reviews or profile, and you'll stop following each other.")
        ),
        actions=[
            ft.TextButton(_("Cancel"), on_click=lambda e: close_dialog(page, dialog)),
            block_button,
        ],
    )
    page.show_dialog(dialog)
