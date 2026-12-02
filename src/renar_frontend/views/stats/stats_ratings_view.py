#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/17 10:04:58.875573
Revised: 2026/11/30 03:36:26.274679

Stats detail: full rating distribution.
"""
# File-size reason: functions over the clean-code limits (`stats_ratings_view`, `fill`) until the split planned
# in BACKLOG.md B60 lands.

import flet as ft

from api_client import ApiClient
from branding.themes import accents
from i18n import tr
from views.stats.stats_shared import load_stats, stat_card, stats_content_column
from views.ui import back_button, loading_row


def stats_ratings_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    content = stats_content_column()

    def load():
        load_stats(page, api, content, fill)

    def fill(s: dict | None):
        if s is None:
            content.controls.append(ft.Text(_("Could not load stats"), color=ft.Colors.ERROR))
            return
        acc = accents(page)
        dist = s.get("rating_distribution") or {}
        total_rated = sum(dist.values())

        content.controls.append(
            ft.Row(
                [
                    stat_card(
                        str(s["avg_rating"]) if s["avg_rating"] else "—", _("Avg rating"), ft.Icons.STAR, acc["yellow"]
                    ),
                    stat_card(str(total_rated), _("Total rated"), ft.Icons.RATE_REVIEW, acc["blue"]),
                ],
                spacing=12,
            )
        )

        if not dist:
            content.controls.append(ft.Text(_("No ratings yet"), color=ft.Colors.ON_SURFACE_VARIANT))
            return

        content.controls.append(ft.Text(_("Rating distribution"), size=16, weight=ft.FontWeight.W_600))
        # Backend sends decile-range string keys: "1-10", "11-20", …, "91-100".
        decile_keys = [
            "1-10",
            "11-20",
            "21-30",
            "31-40",
            "41-50",
            "51-60",
            "61-70",
            "71-80",
            "81-90",
            "91-100",
        ]
        max_count = max((dist.get(k, 0) for k in decile_keys), default=1)
        bars = []
        for key in decile_keys:
            count = dist.get(key, 0)
            bars.append(
                ft.Row(
                    [
                        ft.Text(key, size=11, width=44),
                        ft.Container(
                            width=max(4, 260 * count / max_count) if count else 2,
                            height=10,
                            bgcolor=ft.Colors.PRIMARY if count else ft.Colors.OUTLINE,
                            border_radius=5,
                        ),
                        ft.Text(str(count) if count else "", size=12),
                    ],
                    spacing=8,
                )
            )
        content.controls.append(ft.Column(bars, spacing=3))

    view = ft.View(
        route="/stats/ratings",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/stats"),
            title=ft.Text(_("Ratings")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view
