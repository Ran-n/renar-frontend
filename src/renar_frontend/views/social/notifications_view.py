#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.787609
Revised: 2026/11/25 09:42:28.041465

Notification center: new-episode alerts for tracked shows.
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from i18n import tr
from views.confirm_dialog import Confirmation, open_confirm_dialog
from views.single_action import SingleAction
from views.ui import back_button, handle_401, loading_row, make_notifier, navigate_safe, run_action

_log = logging.getLogger(__name__)


def notifications_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    items_column = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)

    notify = make_notifier(page)
    deleting = SingleAction(page, api, lambda msg: notify(msg, error=True))

    # the last fetched list, so mark-read/delete/mark-all/delete-all can
    # repaint from it directly instead of re-issuing `GET /notifications`
    # and rebuilding every tile just to flip one flag or drop one row
    latest_notifs: list = []

    def tile(n: dict) -> ft.Card:
        def navigate():
            if n.get("media_item_id"):
                page.session.store.set("title_ctx", {"item_id": n["media_item_id"], "back": "/notifications"})
                navigate_safe(page, "/title")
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
                    ft.Icons.TV,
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

    def render_notifs():
        items_column.controls = (
            [tile(n) for n in latest_notifs]
            if latest_notifs
            else [
                ft.Container(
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
            ]
        )
        page.update()

    def load():
        try:
            notifs = api.notifications()
        except ApiError as err:
            if handle_401(page, api, err):
                return
            items_column.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
            log_api_failure(_log, "could not load notifications")
            items_column.controls = [ft.Text(_("Cannot reach server"), color=ft.Colors.ERROR)]
            page.update()
            return
        latest_notifs[:] = notifs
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
