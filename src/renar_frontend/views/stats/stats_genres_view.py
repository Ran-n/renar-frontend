#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/17 10:04:58.572032
Revised: 2026/09/17 10:04:58.572032

Stats detail: full top-genres breakdown.
"""

import flet as ft

from api_client import ApiClient
from i18n import tr
from views.stats.stats_shared import load_stats, stats_content_column
from views.ui import back_button, loading_row


def stats_genres_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    content = stats_content_column()

    def load():
        load_stats(page, api, content, fill)

    def fill(s: dict | None):
        if s is None:
            content.controls.append(ft.Text(_("Could not load stats"), color=ft.Colors.ERROR))
            return
        genres = s.get("top_genres") or []
        if not genres:
            content.controls.append(ft.Text(_("No genres yet"), color=ft.Colors.ON_SURFACE_VARIANT))
            return
        content.controls.append(
            ft.Row(
                [ft.Chip(label=ft.Text(f"{g['genre']} · {g['count']}")) for g in genres],
                wrap=True,
            )
        )

    view = ft.View(
        route="/stats/genres",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/stats"),
            title=ft.Text(_("Genres")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view
