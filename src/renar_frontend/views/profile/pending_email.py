#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 10:33:28.679295
Revised: 2026/11/25 14:05:21.731496

An e-mail change that still waits for its codes: what Edit profile shows
about it (what is known of it: views/auth/current_account.py). A server that
doesn't answer `pending_email` has no way to cancel one.
"""

from collections.abc import Callable
from dataclasses import dataclass

import flet as ft

from i18n import tr


@dataclass(frozen=True)
class PendingEmailActions:
    on_enter_code: Callable[[], None]
    on_cancel: Callable[[ft.Control], None]


def pending_email_notice(page: ft.Page, user: dict, actions: PendingEmailActions) -> ft.Control | None:
    """The line under the fields, None when no change is waiting."""
    pending = user.get("pending_email")
    if not pending:
        return None
    _ = tr(page)
    buttons = [ft.TextButton(_("Enter the code"), on_click=lambda e: actions.on_enter_code())]
    if not user.get("pending_email_is_local"):
        cancel = ft.TextButton(_("Cancel the change"))
        cancel.on_click = lambda e: actions.on_cancel(cancel)
        buttons.append(cancel)
    return ft.Column(
        [
            ft.Text(
                _("Your email changes to {email} once you enter the codes we sent.").format(email=pending),
                size=13,
                color=ft.Colors.ON_SURFACE_VARIANT,
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Row(buttons, alignment=ft.MainAxisAlignment.CENTER),
        ],
        width=340,
        spacing=4,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )
