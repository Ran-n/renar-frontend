#!/usr/bin/env python3
"""
Stats detail: full most-watched shows ranking.
"""

import flet as ft

from api_client import ApiClient
from branding.themes import accents
from i18n import tr
from views.stats.stats_shared import format_watch_time, load_stats
from views.ui import loading_row, poster_image


def stats_shows_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=12)

    def load():
        load_stats(page, api, content, fill)

    def fill(s: dict | None):
        if s is None:
            content.controls.append(ft.Text(_("Could not load stats"), color=ft.Colors.ERROR))
            return
        acc = accents(page)
        shows = s.get("most_watched_shows") or []
        if not shows:
            content.controls.append(ft.Text(_("No shows watched yet"), color=ft.Colors.ON_SURFACE_VARIANT))
            return

        medals = {1: acc["yellow"], 2: acc["gray"], 3: acc["orange"]}
        api.prefetch_posters([show.get("poster_url") for show in shows], size="w92")
        for i, show in enumerate(shows, start=1):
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
                                        _("{episodes} episodes · {time}").format(
                                            episodes=show["episodes"],
                                            time=format_watch_time(show["minutes"], _),
                                        ),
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

    view = ft.View(
        route="/stats/shows",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: page.navigate("/stats")),
            title=ft.Text(_("Most watched shows")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row()]
    page.run_thread(load)
    return view
