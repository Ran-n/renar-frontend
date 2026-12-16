#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/17 10:04:59.189700
Revised: 2026/12/14 03:13:38.590623

Stats detail: full most-watched shows ranking.
"""

import flet as ft

from api_client import ApiClient
from branding.text_colors import text_accent
from branding.themes import themed_view
from i18n import tr
from media_labels import episodes_text
from views.stats.stats_shared import format_watch_time, load_stats, stats_content_column, stats_failure_row
from views.ui import back_button, loading_row, poster_image


# Size reason: over the limits until BACKLOG B60 splits it.
def stats_shows_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    content = stats_content_column()

    def load():
        load_stats(page, api, content, fill)

    # Size reason: over the limits until BACKLOG B60 splits it.
    def fill(s: dict | None):
        if s is None:
            content.controls.append(stats_failure_row(page, content, load))
            return
        shows = s.get("most_watched_shows") or []
        if not shows:
            content.controls.append(ft.Text(_("No shows watched yet"), color=ft.Colors.ON_SURFACE_VARIANT))
            return

        medals = {1: text_accent(page, "yellow"), 2: text_accent(page, "gray"), 3: text_accent(page, "orange")}
        for i, show in enumerate(shows, start=1):
            watched = f"{episodes_text(show['episodes'], _)} · {format_watch_time(show['minutes'], _)}"
            content.controls.append(
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Text(
                                f"#{i}",
                                size=16,
                                weight=ft.FontWeight.BOLD,
                                color=medals.get(i, ft.Colors.ON_SURFACE_VARIANT),
                            ),
                            poster_image(
                                api, show.get("poster_url"), ft.Icons.TV, width=32, height=48, border_radius=4
                            ),
                            ft.Column(
                                [
                                    ft.Text(show["title"], weight=ft.FontWeight.W_500),
                                    ft.Text(
                                        watched,
                                        size=12,
                                        color=ft.Colors.ON_SURFACE_VARIANT,
                                    ),
                                ],
                                spacing=0,
                                expand=True,
                            ),
                        ],
                        spacing=12,
                    ),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=8,
                    padding=10,
                )
            )

    view = themed_view(
        page,
        route="/stats/shows",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/stats"),
            title=ft.Text(_("Most watched shows")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view
