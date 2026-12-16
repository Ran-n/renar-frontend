#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/17 10:04:58.235121
Revised: 2026/12/14 01:05:03.737242

Stats detail: recent activity, streaks, and weekday breakdown.
"""

import flet as ft

from api_client import ApiClient
from branding.themes import accents, themed_view
from i18n import tr
from views.stats.stats_shared import load_stats, stat_card, stats_content_column, stats_failure_row
from views.ui import back_button, loading_row

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAY_SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


# Size reason: over the limits until BACKLOG B60 splits it.
def stats_activity_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    content = stats_content_column()

    def load():
        load_stats(page, api, content, fill)

    # Size reason: over the limits until BACKLOG B60 splits it.
    def fill(s: dict | None):
        if s is None:
            content.controls.append(stats_failure_row(page, content, load))
            return
        acc = accents(page)

        content.controls.append(
            ft.Row(
                [
                    stat_card(
                        str(s.get("episodes_last_7_days", 0)),
                        _("Eps · 7 days"),
                        ft.Icons.CALENDAR_VIEW_WEEK,
                        acc["aqua"],
                    ),
                    stat_card(
                        str(s.get("episodes_last_30_days", 0)),
                        _("Eps · 30 days"),
                        ft.Icons.CALENDAR_MONTH,
                        acc["blue"],
                    ),
                ],
                spacing=12,
            )
        )
        content.controls.append(
            ft.Row(
                [
                    stat_card(
                        f"{s.get('current_streak_days', 0)}{_('d')}",
                        _("Current streak"),
                        ft.Icons.LOCAL_FIRE_DEPARTMENT,
                        acc["orange"],
                    ),
                    stat_card(
                        f"{s.get('longest_streak_days', 0)}{_('d')}",
                        _("Longest streak"),
                        ft.Icons.EMOJI_EVENTS,
                        acc["yellow"],
                    ),
                ],
                spacing=12,
            )
        )
        if s.get("most_active_day"):
            content.controls.append(
                ft.Text(
                    _("Most active day: {day}").format(day=_(s["most_active_day"])),
                    size=14,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                )
            )

        by_weekday = s.get("activity_by_weekday") or {}
        if by_weekday:
            content.controls.append(ft.Text(_("By day of week"), size=16, weight=ft.FontWeight.W_600))
            max_count = max(by_weekday.values()) if by_weekday.values() else 0
            bars = []
            for full, short in zip(WEEKDAYS, WEEKDAY_SHORT, strict=True):
                count = by_weekday.get(full, 0)
                bars.append(
                    ft.Row(
                        [
                            ft.Text(_(short), size=12, width=36),
                            ft.Container(
                                width=max(4, 220 * count / max_count) if count and max_count else 2,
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

    view = themed_view(
        page,
        route="/stats/activity",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/stats"),
            title=ft.Text(_("Activity")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view
