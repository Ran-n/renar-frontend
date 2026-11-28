#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/17 10:04:59.517635
Revised: 2026/11/25 09:42:28.585626

Stats detail: full ranking / leaderboard standing.

Backed by /stats/ranking?metric=..., generalized on the backend to support
more than total watch time — /stats/ranking/metrics tells us which
leaderboards exist, and the tab strip below only appears once there's more
than one to switch between.
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from branding import locked_premium_icon
from branding.themes import accents
from i18n import tr
from views.stats.stats_shared import format_watch_time, standing_phrase, stats_content_column
from views.ui import back_button, handle_401, loading_row

_log = logging.getLogger(__name__)


def _format_value(value: int, unit: str, _) -> str:
    if unit == "minutes":
        return format_watch_time(value, _)
    return str(value)


def ranking_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    content = stats_content_column()

    def render_locked():
        content.controls.clear()
        content.controls.append(
            ft.Container(
                content=ft.Row(
                    [
                        locked_premium_icon(size=28),
                        ft.Column(
                            [
                                ft.Text(_("Rankings are a premium feature"), weight=ft.FontWeight.W_500),
                                ft.Text(
                                    _("Tap to see what premium unlocks"), size=12, color=ft.Colors.ON_SURFACE_VARIANT
                                ),
                            ],
                            spacing=0,
                            expand=True,
                        ),
                        ft.Icon(ft.Icons.CHEVRON_RIGHT, color=ft.Colors.ON_SURFACE_VARIANT),
                    ],
                    spacing=12,
                ),
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                border_radius=12,
                padding=16,
                ink=True,
                on_click=lambda e: page.navigate("/premium"),
            )
        )
        page.update()

    def render_ranking(metrics: list[dict], metric: str, r: dict):
        content.controls.clear()
        acc = accents(page)

        if len(metrics) > 1:
            keys = [m["key"] for m in metrics]
            content.controls.append(
                ft.Tabs(
                    length=len(keys),
                    selected_index=keys.index(metric),
                    on_change=lambda e: page.run_thread(load, keys[e.control.selected_index]),
                    content=ft.TabBar(tabs=[ft.Tab(label=_(m["label"])) for m in metrics]),
                )
            )

        standing = standing_phrase(r["rank"], r["total_users"], _)
        content.controls.append(
            ft.Container(
                content=ft.Column(
                    [
                        *([ft.Text(_(r["label"]), size=13, weight=ft.FontWeight.W_600)] if len(metrics) <= 1 else []),
                        ft.Text(f"#{r['rank']}", size=48, weight=ft.FontWeight.BOLD),
                        ft.Text(
                            _("of {total} · {standing}").format(total=r["total_users"], standing=standing)
                            if standing
                            else _("of {total}").format(total=r["total_users"]),
                            size=13,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                        ft.Container(height=8),
                        ft.Row(
                            [
                                ft.Icon(ft.Icons.EMOJI_EVENTS, size=16, color=acc["yellow"]),
                                ft.Text(_format_value(r["value"], r["unit"], _), size=18, weight=ft.FontWeight.W_600),
                            ],
                            alignment=ft.MainAxisAlignment.CENTER,
                            spacing=6,
                        ),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4,
                ),
                bgcolor=ft.Colors.PRIMARY_CONTAINER,
                border_radius=16,
                padding=24,
                alignment=ft.Alignment.CENTER,
            )
        )
        page.update()

    latest = {"token": None}  # latest tab wins

    def load(metric: str | None = None):
        token = latest["token"] = object()
        content.controls.clear()
        content.controls.append(loading_row(page))
        page.update()
        try:
            r = api.stats_ranking(metric)  # bundles the metrics list too - one request covers both
        except ApiError as err:
            if err.status_code == 403:
                render_locked()
                return
            if handle_401(page, api, err):
                return
            log_api_failure(_log, "could not load ranking data for metric %r", metric)
            if latest["token"] is not token:
                return
            content.controls.clear()
            content.controls.append(ft.Text(_("Could not load ranking"), color=ft.Colors.ERROR))
            page.update()
            return
        except Exception:
            log_api_failure(_log, "could not load ranking data for metric %r", metric)
            if latest["token"] is not token:
                return
            content.controls.clear()
            content.controls.append(ft.Text(_("Could not load ranking"), color=ft.Colors.ERROR))
            page.update()
            return

        if latest["token"] is not token:
            return  # a newer tab superseded this one
        render_ranking(r["metrics"], r["metric"], r)

    view = ft.View(
        route="/stats/ranking",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/stats"),
            title=ft.Text(_("Ranking")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view
