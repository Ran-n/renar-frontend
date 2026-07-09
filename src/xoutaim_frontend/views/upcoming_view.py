#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.507483
Revised: 2026/07/08 18:07:35.843537

Upcoming view: countdowns to next episodes and film releases (TV Time style).
"""

import flet as ft

from api_client import ApiClient, ApiError
from i18n import tr
from views.lazy_list import fill_chunked
from views.nav import build_navbar
from views.status_chips import build_status_chip_bar
from views.ui import loading_row, poster_image


def _countdown(days: int, _) -> tuple[str, str]:
    """(big label, color) for the countdown badge."""
    if days == 0:
        return _("TODAY"), ft.Colors.PRIMARY
    if days == 1:
        return _("1 DAY"), ft.Colors.PRIMARY
    if days < 7:
        return _("{n} DAYS").format(n=days), ft.Colors.SECONDARY
    if days < 30:
        weeks = round(days / 7)
        return _("{n} WKS" if weeks > 1 else "{n} WK").format(n=weeks), ft.Colors.ON_SURFACE_VARIANT
    months = round(days / 30)
    return _("{n} MO").format(n=months), ft.Colors.ON_SURFACE_VARIANT


def upcoming_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    selected_status: list[str | None] = ["watching"]
    items_column = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)

    def tile(entry: dict) -> ft.Card:
        leading = poster_image(api, entry.get("poster_url"), ft.Icons.MOVIE)
        if entry["media_type"] == "tv_show":
            what = f"S{entry['season']:02d}E{entry['episode']:02d}" + (
                f" · {entry['episode_name']}" if entry.get("episode_name") else ""
            )
        else:
            what = _("Film release")
        label, color = _countdown(entry["days_until"], _)

        def open_title(e, item_id=entry["item_id"]):
            page.session.set("title_ctx", {"item_id": item_id, "back": "/upcoming"})
            page.go("/title")

        return ft.Card(
            content=ft.ListTile(
                leading=leading,
                title=ft.Text(
                    entry["title"], weight=ft.FontWeight.W_500, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS
                ),
                subtitle=ft.Text(f"{what}\n{entry['date']}", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                trailing=ft.Column(
                    [ft.Text(label, size=14, weight=ft.FontWeight.BOLD, color=color)],
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                on_click=open_title,
            )
        )

    def cache_key() -> str:
        return f"upcoming:{selected_status[0]}"

    def render(entries: list[dict]) -> None:
        fill_chunked(
            page,
            api,
            items_column,
            entries,
            tile,
            empty_state=ft.Container(
                content=ft.Column(
                    [
                        ft.Icon(ft.Icons.EVENT_AVAILABLE, size=48, color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text(
                            _("Nothing upcoming.\nShows you track will appear here when new episodes are scheduled."),
                            text_align=ft.TextAlign.CENTER,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                padding=40,
                alignment=ft.alignment.center,
            ),
        )

    def load():
        key = cache_key()
        cached = api.cache_get(key)
        if cached is not None:
            # the backend computation behind this endpoint can take well over
            # a minute on a large library — paint the last-known list instantly
            # instead of blocking the tab switch on a fresh round-trip
            render(cached)
        try:
            entries = api.upcoming(status_filter=selected_status[0])
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
            if cached is None:
                items_column.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
                page.update()
            return
        except Exception:
            if cached is None:
                items_column.controls = [ft.Text(_("Cannot reach server"), color=ft.Colors.ERROR)]
                page.update()
            return
        api.cache_set(key, entries)
        render(entries)

    def on_status_change(v):
        items_column.controls = [loading_row()]
        page.update()
        page.run_thread(load)

    status_chips_holder = build_status_chip_bar(page, selected_status, on_status_change)

    view = ft.View(
        route="/upcoming",
        appbar=ft.AppBar(title=ft.Text(_("Upcoming"))),
        navigation_bar=build_navbar(page, 2),
        controls=[status_chips_holder, items_column],
        padding=8,
    )
    items_column.controls = [loading_row()]
    page.run_thread(load)
    return view
