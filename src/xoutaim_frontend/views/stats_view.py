#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.234829
Revised: 2026/07/08 18:07:36.082476

Stats view: watch time and library statistics, TV Time style.
"""

import flet as ft

from api_client import ApiClient, ApiError
from i18n import tr
from themes import accents
from views.nav import build_navbar
from views.ui import loading_row, poster_image


def format_watch_time(minutes: int) -> str:
    days, rem = divmod(minutes, 60 * 24)
    hours, mins = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    parts.append(f"{mins}m")
    return " ".join(parts)


def stat_card(value: str, label: str, icon: str, color: str) -> ft.Container:
    return ft.Container(
        content=ft.Column(
            [
                ft.Icon(icon, color=color, size=28),
                ft.Text(value, size=22, weight=ft.FontWeight.BOLD),
                ft.Text(label, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=4,
        ),
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        border_radius=12,
        padding=16,
        expand=True,
    )


def stats_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=12)

    def load():
        cached = api.cache_get("stats")
        if cached is not None:
            content.controls.clear()
            fill(cached)  # paint the last-known stats instantly, then refresh below
            page.update()
        try:
            s = api.stats()
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
            s = None
        except Exception:
            s = None
        if s is None and cached is not None:
            return  # keep showing the stale-but-valid stats rather than an error
        api.cache_set("stats", s)
        content.controls.clear()
        fill(s)
        page.update()

    def fill(s: dict | None):
        if s is None:
            content.controls.append(ft.Text(_("Could not load stats"), color=ft.Colors.ERROR))
            return
        acc = accents(page)
        content.controls.extend([
            ft.Container(
                content=ft.Column(
                    [
                        ft.Text(_("TOTAL WATCH TIME"), size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text(format_watch_time(s["total_watch_minutes"]), size=40, weight=ft.FontWeight.BOLD),
                        ft.Row(
                            [
                                ft.Icon(ft.Icons.MOVIE, size=14),
                                ft.Text(format_watch_time(s.get("film_minutes", 0)), size=13),
                                ft.Container(width=16),
                                ft.Icon(ft.Icons.TV, size=14),
                                ft.Text(format_watch_time(s.get("tv_minutes", 0)), size=13),
                            ],
                            alignment=ft.MainAxisAlignment.CENTER,
                            spacing=4,
                        ),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=6,
                ),
                bgcolor=ft.Colors.PRIMARY_CONTAINER,
                border_radius=16,
                padding=24,
                alignment=ft.alignment.center,
            ),
            ft.Text(_("Overview"), size=16, weight=ft.FontWeight.W_600),
            ft.Row(
                [
                    stat_card(str(s["films_watched"]), _("Films watched"), ft.Icons.MOVIE, acc["blue"]),
                    stat_card(str(s["episodes_watched"]), _("Episodes watched"), ft.Icons.TV, acc["green"]),
                ],
                spacing=12,
            ),
            ft.Row(
                [
                    stat_card(str(s["shows_completed"]), _("Shows completed"), ft.Icons.DONE_ALL, acc["purple"]),
                    stat_card(str(s["shows_watching"]), _("Watching now"), ft.Icons.PLAY_ARROW, acc["orange"]),
                ],
                spacing=12,
            ),
            ft.Row(
                [
                    stat_card(str(s["youtube_watched"]), _("YouTube watched"), ft.Icons.PLAY_CIRCLE, acc["red"]),
                    stat_card(
                        str(s["avg_rating"]) if s["avg_rating"] else "—", _("Avg rating"), ft.Icons.STAR, acc["yellow"]
                    ),
                ],
                spacing=12,
            ),
            ft.Row(
                [
                    stat_card(str(s.get("books_read", 0)), _("Books read"), ft.Icons.MENU_BOOK, acc["aqua"]),
                    stat_card(f"{s.get('pages_read', 0):,}", _("Pages read"), ft.Icons.AUTO_STORIES, acc["orange"]),
                ],
                spacing=12,
            ),
            ft.Row(
                [
                    stat_card(str(s.get("favorites", 0)), _("Favorites"), ft.Icons.FAVORITE, acc["purple"]),
                    stat_card(str(s["total_items"]), _("Total saved"), ft.Icons.BOOKMARK, acc["blue"]),
                ],
                spacing=12,
            ),
        ])
        # ----- recent activity & streaks -----
        content.controls.append(ft.Text(_("Activity"), size=16, weight=ft.FontWeight.W_600))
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
                        f"{s.get('current_streak_days', 0)}d",
                        _("Current streak"),
                        ft.Icons.LOCAL_FIRE_DEPARTMENT,
                        acc["orange"],
                    ),
                    stat_card(
                        f"{s.get('longest_streak_days', 0)}d",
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
                    _("Most active day: {day}").format(day=s["most_active_day"]),
                    size=14,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                )
            )

        # ----- most watched shows -----
        if s.get("most_watched_shows"):
            content.controls.append(ft.Text(_("Most watched shows"), size=16, weight=ft.FontWeight.W_600))
            medals = {1: acc["yellow"], 2: acc["gray"], 3: acc["orange"]}
            api.prefetch_posters(
                [show.get("poster_url") for show in s["most_watched_shows"]],
                size="w92",
            )
            for i, show in enumerate(s["most_watched_shows"], start=1):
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
                                                episodes=show["episodes"], time=format_watch_time(show["minutes"])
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

        # ----- ratings breakdown -----
        dist = s.get("rating_distribution") or {}
        if dist:
            content.controls.append(ft.Text(_("Your ratings"), size=16, weight=ft.FontWeight.W_600))
            max_count = max(dist.values())
            bars = []
            for score in range(1, 11):
                count = dist.get(str(score), 0)
                bars.append(
                    ft.Row(
                        [
                            ft.Text(f"{score:>2}", size=12, width=24),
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

        if s["top_genres"]:
            content.controls.append(ft.Text(_("Top genres"), size=16, weight=ft.FontWeight.W_600))
            content.controls.append(
                ft.Row(
                    [ft.Chip(label=ft.Text(f"{g['genre']} · {g['count']}")) for g in s["top_genres"]],
                    wrap=True,
                )
            )

    view = ft.View(
        route="/stats",
        appbar=ft.AppBar(title=ft.Text(_("Stats"))),
        navigation_bar=build_navbar(page, 3),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row()]
    page.run_thread(load)
    return view
