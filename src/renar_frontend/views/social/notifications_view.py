#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.787609
Revised: 2026/12/07 17:22:56.684877

Notification center: new-episode alerts for tracked shows.
"""

import logging
import re

import flet as ft

from api_client import NOTIFICATION_PAGE_SIZE, ApiClient, ApiError, log_api_failure
from i18n import tr
from views.confirm_dialog import Confirmation, open_confirm_dialog
from views.lazy_list import fill_chunked
from views.offset_pages import OffsetPages
from views.single_action import SingleAction
from views.ui import (
    api_error_message,
    back_button,
    handle_401,
    loading_row,
    make_notifier,
    navigate_safe,
    open_url,
    run_action,
)

_log = logging.getLogger(__name__)

_URL = re.compile(r"https://\S+")
# the backend's kind for "the legal texts changed" (legal_notices.py there)
LEGAL_UPDATE = "legal_update"


def first_link(body: str) -> str | None:
    """The first https link in a notification's text, which a tap opens when
    the notification isn't about a title (the legal-texts notice)."""
    match = _URL.search(body or "")
    return match.group(0) if match else None


# Size reason: over the limits until BACKLOG B61 splits it.
def notifications_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0915 until BACKLOG B61 splits it
    _ = tr(page)
    items_column = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)

    notify = make_notifier(page)
    deleting = SingleAction(page, api, lambda msg: notify(msg, error=True))

    # the last fetched list, so mark-read/delete/mark-all/delete-all can
    # repaint from it directly instead of re-issuing `GET /notifications`
    # and rebuilding every tile just to flip one flag or drop one row
    latest_notifs: list = []

    # Size reason: over the limits until BACKLOG B61 splits it.
    def tile(n: dict) -> ft.Card:  # noqa: C901, PLR0915 until BACKLOG B61 splits it
        def navigate():
            if n.get("media_item_id"):
                page.session.store.set("title_ctx", {"item_id": n["media_item_id"], "back": "/notifications"})
                navigate_safe(page, "/title")
            elif link := first_link(n.get("body", "")):
                open_url(page, link)
                load()
            else:
                load()

        def on_click(e, n=n):
            if n["read"]:
                navigate()
                return

            def mark_read():
                try:
                    api.mark_notification_read(n["id"])
                except Exception:
                    # navigation still proceeds; it just stays unread
                    log_api_failure(_log, "could not mark notification %s read", n["id"])
                navigate()

            page.run_thread(mark_read)

        def on_mark_read(e, n=n):
            def on_read():
                n["read"] = True
                render_notifs()

            run_action(
                page,
                api,
                lambda: api.mark_notification_read(n["id"]),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_read,
            )

        def on_delete(e, n=n):
            def on_deleted():
                latest_notifs[:] = [it for it in latest_notifs if it["id"] != n["id"]]
                if paging["pages"] is not None:
                    paging["pages"].removed()
                render_notifs()

            run_action(
                page,
                api,
                lambda: api.delete_notification(n["id"]),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_deleted,
            )

        trailing_actions = []
        if not n["read"]:
            trailing_actions.append(
                ft.IconButton(
                    ft.Icons.DONE,
                    icon_size=16,
                    tooltip=_("Mark as read"),
                    on_click=on_mark_read,
                )
            )
        trailing_actions.append(ft.IconButton(ft.Icons.CLOSE, icon_size=16, tooltip=_("Delete"), on_click=on_delete))

        return ft.Card(
            bgcolor=None if n["read"] else ft.Colors.PRIMARY_CONTAINER,
            content=ft.ListTile(
                leading=ft.Icon(
                    ft.Icons.GAVEL if n.get("kind") == LEGAL_UPDATE else ft.Icons.TV,
                    color=ft.Colors.ON_SURFACE_VARIANT if n["read"] else ft.Colors.PRIMARY,
                ),
                title=ft.Text(
                    n["title"],
                    weight=ft.FontWeight.W_400 if n["read"] else ft.FontWeight.BOLD,
                ),
                subtitle=ft.Text(n["body"]),
                trailing=ft.Row(trailing_actions, spacing=0, tight=True),
                on_click=on_click,
            ),
        )

    def empty_state() -> ft.Control:
        return ft.Container(
            content=ft.Column(
                [
                    ft.Icon(ft.Icons.NOTIFICATIONS_NONE, size=48, color=ft.Colors.ON_SURFACE_VARIANT),
                    ft.Text(
                        _("No notifications yet.\nNew episodes of shows you track will show up here."),
                        text_align=ft.TextAlign.CENTER,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=40,
            alignment=ft.Alignment.CENTER,
        )

    # the pages after the first, kept across repaints so scrolling on after a
    # mark-read or delete asks for the right next page
    paging: dict = {"pages": None}

    def render_notifs():
        # latest_notifs is handed over by reference: the lazy list appends
        # each later page to it, so a repaint keeps what was scrolled to
        pages = paging["pages"]
        fill_chunked(
            page,
            items_column,
            latest_notifs,
            tile,
            empty_state=empty_state(),
            load_more=pages.load_more if pages else None,
            show_end_indicator=False,  # a short list of cards needs no "end of the list" line
        )

    def load():
        try:
            notifs = api.notifications()
        except ApiError as err:
            if handle_401(page, api, err):
                return
            items_column.controls = [ft.Text(api_error_message(err, _), color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception as err:
            items_column.controls = [ft.Text(api_error_message(err, _), color=ft.Colors.ERROR)]
            page.update()
            return
        latest_notifs[:] = notifs
        paging["pages"] = OffsetPages(
            lambda offset: api.notifications(offset=offset),
            NOTIFICATION_PAGE_SIZE,
            len(notifs),
            on_failure=lambda err: isinstance(err, ApiError) and handle_401(page, api, err),
        )
        render_notifs()

    def mark_all(e):
        def on_marked():
            for n in latest_notifs:
                n["read"] = True
            render_notifs()

        run_action(
            page,
            api,
            api.mark_all_notifications_read,
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=on_marked,
        )

    def delete_all(e):
        def on_deleted():
            latest_notifs.clear()
            paging["pages"] = None  # nothing is left on the server either
            render_notifs()

        words = Confirmation(_("Delete all notifications?"), _("This can't be undone."), _("Delete all"))
        open_confirm_dialog(page, words, lambda: deleting.run(api.delete_all_notifications, on_deleted))

    view = ft.View(
        route="/notifications",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/library"),
            title=ft.Text(_("Notifications")),
            actions=[
                ft.IconButton(ft.Icons.DONE_ALL, tooltip=_("Mark all read"), on_click=mark_all),
                ft.IconButton(ft.Icons.DELETE_SWEEP, tooltip=_("Delete all"), on_click=delete_all),
            ],
        ),
        controls=[items_column],
        padding=8,
    )
    items_column.controls = [loading_row(page)]
    page.run_thread(load)
    return view
