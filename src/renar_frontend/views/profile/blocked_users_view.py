#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/15 00:29:07.026508
Revised: 2026/11/30 03:36:21.788003

Profile → Blocked users: everyone the user blocked, each with an inline
Unblock button. Blocking itself starts from the other person's profile,
comment or review (views/social/block_action.py).
"""
# File-size reason: functions over the clean-code limits (`blocked_users_view`) until the split planned in
# BACKLOG.md B37 lands.

import logging

import flet as ft

from api_client import ApiClient, ApiError
from branding import avatar, username_controls
from i18n import tr
from views.ui import api_error_message, back_button, handle_401, loading_row, make_notifier, run_action

_log = logging.getLogger(__name__)

ROUTE = "/profile/blocked"
# Not ft.Icons.BLOCK: that one is the Block action itself, and two different
# controls never share an icon.
BLOCKED_USERS_ICON = ft.Icons.PERSON_OFF_OUTLINED


def blocked_users_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    notify = make_notifier(page)
    rows = ft.Column(spacing=0, scroll=ft.ScrollMode.AUTO, expand=True)

    def empty_state() -> ft.Control:
        return ft.Text(_("You haven't blocked anyone"), color=ft.Colors.ON_SURFACE_VARIANT)

    def user_row(user: dict) -> ft.Control:
        unblock_button = ft.OutlinedButton(_("Unblock"))
        row = ft.Container(
            content=ft.Row(
                [
                    avatar(user, 18, api),
                    ft.Row(username_controls(user, size=14, _=_), spacing=4, expand=True),
                    unblock_button,
                ],
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(vertical=8),
        )

        def on_unblocked():
            rows.controls.remove(row)
            if not rows.controls:
                rows.controls = [empty_state()]
            notify(_("{username} unblocked").format(username=user["username"]))
            page.update()

        def unblock(e):
            run_action(
                page,
                api,
                lambda: api.unblock_user(user["id"]),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_unblocked,
                busy_control=unblock_button,
            )

        unblock_button.on_click = unblock
        return row

    def show_error(message: str) -> None:
        rows.controls = [ft.Text(message, color=ft.Colors.ERROR)]
        page.update()

    def load():
        try:
            users = api.blocked_users()
        except ApiError as err:
            if handle_401(page, api, err):
                return
            show_error(api_error_message(err, _))
            return
        except Exception as err:
            show_error(api_error_message(err, _))
            return
        rows.controls = [user_row(user) for user in users] or [empty_state()]
        page.update()

    rows.controls = [loading_row(page)]
    page.run_thread(load)
    return ft.View(
        route=ROUTE,
        appbar=ft.AppBar(leading=back_button(page, "/profile"), title=ft.Text(_("Blocked users"))),
        controls=[rows],
        padding=16,
    )
