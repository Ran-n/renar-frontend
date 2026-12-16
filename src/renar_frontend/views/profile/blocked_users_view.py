#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/15 00:29:07.026508
Revised: 2026/12/14 18:32:00.055076

Profile → Blocked users: everyone the user blocked, each with an inline
Unblock button. Blocking itself starts from the other person's profile,
comment or review (views/social/block_action.py).
"""

import logging

import flet as ft

from api_client import BLOCKED_PAGE_SIZE, ApiClient, ApiError
from branding import avatar, username_controls
from branding.themes import themed_view
from i18n import tr
from views.lazy_list import fill_chunked
from views.load_failure import failure_with_retry
from views.offset_pages import OffsetPages
from views.ui import api_error_message, back_button, handle_401, loading_row, make_notifier, run_action

_log = logging.getLogger(__name__)

ROUTE = "/profile/blocked"
# Not ft.Icons.BLOCK: that one is the Block action itself, and two different
# controls never share an icon.
BLOCKED_USERS_ICON = ft.Icons.PERSON_OFF_OUTLINED


# Size reason: over the limits until BACKLOG B37 splits it.
def blocked_users_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0915 until BACKLOG B37 splits it
    _ = tr(page)
    notify = make_notifier(page)
    rows = ft.Column(spacing=0, scroll=ft.ScrollMode.AUTO, expand=True)
    # Paged by BLOCKED_PAGE_SIZE through the lazy list: scrolling to the end loads the next page. `users` is handed
    # over by reference, so a later page is appended to it.
    users: list[dict] = []
    paging: dict = {"pages": None}  # the pages after the first, kept so scrolling on asks for the right next page

    def empty_state() -> ft.Control:
        return ft.Text(_("You haven't blocked anyone"), color=ft.Colors.ON_SURFACE_VARIANT)

    def render_users():
        pages = paging["pages"]
        fill_chunked(
            page,
            rows,
            users,
            user_row,
            empty_state=empty_state(),
            load_more=pages.load_more if pages else None,
            show_end_indicator=False,  # a short list of rows needs no "end of the list" line, as on notifications
        )

    def user_row(user: dict) -> ft.Control:
        unblock_button = ft.OutlinedButton(_("Unblock"))
        row = ft.Container(
            content=ft.Row(
                [
                    avatar(user, 18, api),
                    ft.Row(username_controls(user, page=page, size=14, _=_), spacing=4, expand=True),
                    unblock_button,
                ],
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(vertical=8),
        )

        def on_unblocked():
            users[:] = [other for other in users if other["id"] != user["id"]]
            if paging["pages"] is not None:
                paging["pages"].removed()  # the server's list is one shorter: the next page starts one earlier
            render_users()
            notify(_("{username} unblocked").format(username=user["username"]))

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

    def retry():
        rows.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    def show_error(message: str) -> None:
        rows.controls = [failure_with_retry(page, message, retry)]
        page.update()

    def load():
        try:
            fetched = api.blocked_users()
        except ApiError as err:
            if handle_401(page, api, err):
                return
            show_error(api_error_message(err, _))
            return
        except Exception as err:
            show_error(api_error_message(err, _))
            return
        users[:] = fetched
        paging["pages"] = OffsetPages(
            lambda offset: api.blocked_users(offset=offset),
            BLOCKED_PAGE_SIZE,
            len(fetched),
            on_failure=lambda err: isinstance(err, ApiError) and handle_401(page, api, err),
        )
        render_users()

    rows.controls = [loading_row(page)]
    page.run_thread(load)
    return themed_view(
        page,
        route=ROUTE,
        appbar=ft.AppBar(leading=back_button(page, "/profile"), title=ft.Text(_("Blocked users"))),
        controls=[rows],
        padding=16,
    )
