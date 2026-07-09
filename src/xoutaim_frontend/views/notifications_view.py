#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.787609
Revised: 2026/07/08 18:07:36.443129

Notification center: new-episode alerts for tracked shows.
"""

import logging

import flet as ft
import httpx

from api_client import ApiClient, ApiError
from i18n import tr
from views.ui import loading_row, make_notifier

_log = logging.getLogger(__name__)


def notifications_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    items_column = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)

    notify = make_notifier(page)

    def tile(n: dict) -> ft.Card:
        def on_click(e, n=n):
            if not n["read"]:
                try:
                    api.mark_notification_read(n["id"])
                except Exception:
                    # navigation still proceeds; it just stays unread
                    _log.warning("could not mark notification %s read", n["id"], exc_info=True)
            if n.get("media_item_id"):
                page.session.set("title_ctx", {"item_id": n["media_item_id"], "back": "/notifications"})
                page.go("/title")
            else:
                load()

        def on_delete(e, n=n):
            try:
                api.delete_notification(n["id"])
            except ApiError as err:
                notify(err.detail, error=True)
                return
            load()

        return ft.Card(
            color=None if n["read"] else ft.Colors.PRIMARY_CONTAINER,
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
                trailing=ft.IconButton(ft.Icons.CLOSE, icon_size=16, on_click=on_delete),
                on_click=on_click,
            ),
        )

    def load():
        try:
            notifs = api.notifications()
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
            items_column.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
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
                    alignment=ft.alignment.center,
                )
            ]
        )
        page.update()

    def mark_all(e):
        try:
            api.mark_all_notifications_read()
        except ApiError as err:
            notify(err.detail, error=True)
            return
        except Exception:
            notify(_("Cannot reach server"), error=True)
            return
        load()

    def check_now(e):
        try:
            created = api.check_notifications_now()
        except ApiError as err:
            notify(err.detail, error=True)
            return
        except httpx.TimeoutException:
            notify(_("Check timed out — try again later"), error=True)
            return
        except Exception:
            notify(_("Cannot reach server"), error=True)
            return
        notify(_("Checked — {n} new notification(s)").format(n=created))
        load()

    view = ft.View(
        route="/notifications",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: page.go("/library")),
            title=ft.Text(_("Notifications")),
            actions=[
                ft.IconButton(ft.Icons.REFRESH, tooltip=_("Check for new episodes now"), on_click=check_now),
                ft.IconButton(ft.Icons.DONE_ALL, tooltip=_("Mark all read"), on_click=mark_all),
            ],
        ),
        controls=[items_column],
        padding=8,
    )
    items_column.controls = [loading_row()]
    page.run_thread(load)
    return view
