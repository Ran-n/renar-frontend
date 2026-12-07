#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.234829
Revised: 2026/12/07 17:22:56.945267

Stats overview: watch time at a glance, with links into detail pages.
"""

import logging
import threading

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from branding import locked_premium_icon
from branding.themes import accents
from i18n import tr
from views.nav import build_navbar
from views.stats.stats_shared import (
    format_watch_time,
    load_stats,
    nav_link_row,
    standing_phrase,
    stat_card,
    stats_content_column,
)
from views.ui import handle_401, home_button, loading_row

_log = logging.getLogger(__name__)


# Size reason: over the limits until BACKLOG B60 splits it.
def _fill_rank_badge(badge: ft.Container, r: dict | None, _, on_click_locked) -> None:
    """A small pill tucked right next to the label — a nod, not a
    distraction from the watch-time number itself. Full rank/percentile
    detail lives in the ranking row below. Free accounts get a locked
    version instead of nothing, so it's clear ranking exists but is gated."""
    if r is None:
        badge.content = ft.Icon(ft.Icons.LOCK, size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        badge.alignment = ft.Alignment.CENTER
        badge.tooltip = _("Premium unlocks your ranking")
        badge.bgcolor = ft.Colors.SURFACE_CONTAINER_HIGHEST
        badge.border_radius = 20
        badge.padding = ft.Padding.symmetric(horizontal=8, vertical=4)
        badge.on_click = on_click_locked
        badge.ink = True
        badge.visible = True
        return
    badge.content = ft.Row(
        [
            ft.Icon(ft.Icons.EMOJI_EVENTS, size=10, color=ft.Colors.ON_SURFACE_VARIANT),
            ft.Text(
                _("#{rank}").format(rank=r["rank"]),
                size=11,
                weight=ft.FontWeight.W_600,
                color=ft.Colors.ON_SURFACE_VARIANT,
            ),
        ],
        spacing=3,
        tight=True,
    )
    badge.bgcolor = ft.Colors.SURFACE_CONTAINER_HIGHEST
    badge.border_radius = 20
    badge.padding = ft.Padding.symmetric(horizontal=8, vertical=2)
    badge.on_click = None
    badge.tooltip = None
    badge.alignment = None
    badge.visible = True


# Size reason: over the limits until BACKLOG B60 splits it.
def _ranking_row(r: dict | None, _, acc, on_click, on_click_unlocked) -> ft.Container:
    """A premium user's rank card, or a locked teaser for free accounts.
    Free accounts get 403 from /stats/ranking — this mirrors that gate,
    it doesn't enforce it."""
    if r is None:
        return ft.Container(
            content=ft.Row(
                [
                    locked_premium_icon(size=24),
                    ft.Column(
                        [
                            ft.Text(_("Ranking"), weight=ft.FontWeight.W_500),
                            ft.Text(
                                _("Premium unlocks your rank by total watch time"),
                                size=12,
                                color=ft.Colors.ON_SURFACE_VARIANT,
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
            padding=14,
            ink=True,
            on_click=on_click,
        )
    standing = standing_phrase(r["rank"], r["total_users"], _)
    subtitle = (
        _("#{rank} of {total} · {standing}").format(rank=r["rank"], total=r["total_users"], standing=standing)
        if standing
        else _("#{rank} of {total}").format(rank=r["rank"], total=r["total_users"])
    )
    return nav_link_row(
        ft.Icons.EMOJI_EVENTS,
        r["label"],
        subtitle,
        acc["yellow"],
        on_click_unlocked,
    )


_SKIP = object()  # sentinel: ranking fetch failed outright, leave the slot untouched


# Size reason: over the limits until BACKLOG B60 splits it.
def stats_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0915 until BACKLOG B60 splits it
    _ = tr(page)
    content = stats_content_column()
    # Populated fresh by each fill() call, then mutated in place once the
    # ranking fetch resolves.
    refs: dict[str, ft.Container] = {}

    def fetch_ranking() -> dict | None | object:
        try:
            return api.stats_ranking()  # no metric -> backend picks the one the user ranks best on
        except ApiError as err:
            if err.status_code == 403:
                return None  # not premium: show the locked teaser
            log_api_failure(_log, "ranking fetch failed")
            handle_401(page, api, err)
            return _SKIP
        except Exception:
            log_api_failure(_log, "ranking fetch failed")
            return _SKIP

    def apply_ranking(r) -> None:
        if r is _SKIP:
            return
        badge = refs.get("rank_badge")
        if badge is not None:
            _fill_rank_badge(badge, r, _, lambda e: page.navigate("/premium"))
        slot = refs.get("ranking_slot")
        if slot is not None:
            slot.content = _ranking_row(
                r,
                _,
                accents(page),
                lambda e: page.navigate("/premium"),
                lambda e: page.navigate("/stats/ranking"),
            )
            slot.visible = True
        page.update()

    def load():
        # Stats and ranking are independent requests — fetch ranking on its
        # own thread so it overlaps with load_stats's network round trip
        # instead of waiting behind it. UI application still happens after
        # load_stats returns, since that's what builds rank_badge/ranking_slot
        # in the first place (applying earlier would target stale/missing refs).
        ranking_result: list = [_SKIP]

        def run_ranking_fetch():
            ranking_result[0] = fetch_ranking()

        ranking_thread = threading.Thread(target=run_ranking_fetch, daemon=True)
        ranking_thread.start()

        load_stats(page, api, content, fill)

        ranking_thread.join()
        apply_ranking(ranking_result[0])

    # Size reason: over the limits until BACKLOG B60 splits it.
    def fill(s: dict | None):
        if s is None:
            content.controls.append(ft.Text(_("Could not load stats"), color=ft.Colors.ERROR))
            return
        acc = accents(page)

        rank_badge = ft.Container(visible=False)
        refs["rank_badge"] = rank_badge

        content.controls.append(
            ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                # equal-width slots on both sides keep the label itself
                                # centered no matter whether the pill is visible
                                ft.Container(width=46),
                                ft.Text(_("TOTAL WATCH TIME"), size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                                ft.Container(content=rank_badge, width=46, alignment=ft.Alignment.CENTER_LEFT),
                            ],
                            alignment=ft.MainAxisAlignment.CENTER,
                            spacing=6,
                        ),
                        ft.Text(
                            format_watch_time(s["total_watch_minutes"], _),
                            size=40,
                            weight=ft.FontWeight.BOLD,
                        ),
                        ft.Row(
                            [
                                ft.Icon(ft.Icons.MOVIE, size=14),
                                ft.Text(format_watch_time(s.get("film_minutes", 0), _), size=13),
                                ft.Container(width=16),
                                ft.Icon(ft.Icons.TV, size=14),
                                ft.Text(format_watch_time(s.get("tv_minutes", 0), _), size=13),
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
                alignment=ft.Alignment.CENTER,
            )
        )

        # Ranking is the first thing after the hero — most prominent spot on
        # the page, filled in once load_ranking resolves.
        ranking_slot = ft.Container(visible=False)
        refs["ranking_slot"] = ranking_slot
        content.controls.append(ranking_slot)

        content.controls.append(ft.Text(_("Overview"), size=16, weight=ft.FontWeight.W_600))
        content.controls.extend([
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
        ])

        def go(route: str):
            return lambda e: page.navigate(route)

        content.controls.append(ft.Text(_("Explore"), size=16, weight=ft.FontWeight.W_600))

        # the log first, then the statistics drawn from it
        content.controls.append(
            nav_link_row(
                ft.Icons.MENU_BOOK,
                _("Diary"),
                _("Everything you watched, day by day"),
                acc["blue"],
                go("/stats/diary"),
            )
        )

        content.controls.append(
            nav_link_row(
                ft.Icons.LOCAL_FIRE_DEPARTMENT,
                _("Activity"),
                _("{week} eps · 7d · {streak}d streak").format(
                    week=s.get("episodes_last_7_days", 0),
                    streak=s.get("current_streak_days", 0),
                ),
                acc["orange"],
                go("/stats/activity"),
            )
        )

        most_watched = s.get("most_watched_shows") or []
        top_show = most_watched[0]["title"] if most_watched else _("No shows watched yet")
        content.controls.append(
            nav_link_row(
                ft.Icons.TV,
                _("Most watched shows"),
                top_show,
                acc["green"],
                go("/stats/shows"),
            )
        )

        ratings = s.get("rating_distribution") or {}
        total_rated = sum(ratings.values())
        content.controls.append(
            nav_link_row(
                ft.Icons.STAR,
                _("Ratings"),
                _("Avg {avg} · {count} rated").format(
                    avg=s["avg_rating"] if s["avg_rating"] else "—",
                    count=total_rated,
                ),
                acc["yellow"],
                go("/stats/ratings"),
            )
        )

        top_genres = s.get("top_genres") or []
        top_genre = top_genres[0]["genre"] if top_genres else _("No genres yet")
        content.controls.append(
            nav_link_row(
                ft.Icons.CATEGORY,
                _("Genres"),
                top_genre,
                acc["purple"],
                go("/stats/genres"),
            )
        )

    view = ft.View(
        route="/stats",
        appbar=ft.AppBar(leading=home_button(page, tooltip=_("Home")), title=ft.Text(_("Stats"))),
        navigation_bar=build_navbar(page, 3),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view
