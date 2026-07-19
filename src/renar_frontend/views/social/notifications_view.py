#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.787609
Revised: 2026/07/19 03:24:53.454108

Notification center: new-episode alerts for tracked shows.
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError
from i18n import tr
from views.ui import handle_401, loading_row, make_notifier, navigate_safe, run_action

_log = logging.getLogger(__name__)


def notifications_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    items_column = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)

    notify = make_notifier(page)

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
                    _log.warning("could not mark notification %s read", n["id"], exc_info=True)
                navigate()

            page.run_thread(mark_read)

        def on_mark_read(e, n=n):
            run_action(
                page,
                api,
                lambda: api.mark_notification_read(n["id"]),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=load,
            )

        def on_delete(e, n=n):
            run_action(
                page,
                api,
                lambda: api.delete_notification(n["id"]),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=load,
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
            _log.warning("could not load notifications", exc_info=True)
            items_column.controls = [ft.Text(_("Cannot reach server"), color=ft.Colors.ERROR)]
            page.update()
            return
        items_column.controls = (
            [tile(n) for n in notifs]
            if notifs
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

    def mark_all(e):
        run_action(
            page,
            api,
            api.mark_all_notifications_read,
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=load,
        )

    def delete_all(e):
        run_action(
            page,
            api,
            api.delete_all_notifications,
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=load,
        )

    view = ft.View(
        route="/notifications",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: page.navigate("/library")),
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
