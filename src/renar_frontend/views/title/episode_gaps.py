#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:23:57.762608
Revised: 2026/12/14 00:12:40.319633

The two catch-up offers after a watch change: marking the unwatched episodes before one just marked (in this season and
every earlier one), and unmarking the watched episodes after one just unmarked. Both act through the server and then
re-read the watch list, never by reconstructing it locally.
"""

import logging
from concurrent.futures import ThreadPoolExecutor

import flet as ft

from api_client import log_api_failure
from api_params import BulkEpisodes
from i18n import get_lang, tr
from media_labels import is_future_episode
from views.title.episode_state import Position, ScreenPort
from views.title.mark_earlier_dialog import open_mark_earlier_dialog, open_unmark_later_dialog
from views.ui import run_action

_log = logging.getLogger(__name__)


def on_episode_route(page: ft.Page) -> bool:
    """True while the episode screen is the one on the page. A question or repaint for it is dropped once the user has
    navigated away, since it would open over (or redraw behind) another screen."""
    return page.route == "/episode"


def open_earlier_gap(screen: ScreenPort, here: Position) -> None:
    """Offer to catch up the unwatched episodes before `here`: the rest of this season, and every earlier season too
    (fetched fresh here, since only the current season's list is cached). A season that did not load refuses the offer
    instead of silently dropping out of the count."""
    _ = tr(screen.page)
    if not on_episode_route(screen.page):
        return
    current_gap = _current_season_gap(screen, here)
    earlier_gap, unreadable = _earlier_season_gaps(screen, here.season)
    if not on_episode_route(screen.page):
        return  # the user navigated away while the seasons were read: no notice, no dialog
    if unreadable:
        screen.notify(
            _("Could not load seasons {seasons} to check earlier episodes. Try again.").format(
                seasons=", ".join(str(s) for s in sorted(unreadable))
            ),
            error=True,
        )
        return
    total_gap = len(current_gap) + sum(len(v) for v in earlier_gap.values())
    if total_gap == 0 or here != (screen.season, screen.episode):
        return
    on_confirm = _earlier_confirm(screen, here, current_gap, earlier_gap)
    open_mark_earlier_dialog(screen.page, total_gap, on_confirm)


def _current_season_gap(screen: ScreenPort, here: Position) -> list:
    return [
        prev
        for prev in (screen.state["eps"] or [])
        if prev["episode"] < here.episode
        and (here.season, prev["episode"]) not in screen.state["watched_all"]
        and not is_future_episode(prev.get("air_date"))
    ]


def _earlier_season_gaps(screen: ScreenPort, here_season: int) -> tuple[dict[int, list[int]], list[int]]:
    """The unwatched, already-aired episodes of each season before `here_season`, and the seasons that failed to
    load."""
    earlier: dict[int, list[int]] = {}
    unreadable: list[int] = []
    if here_season <= 1:
        return earlier, unreadable
    title_id = screen.show.title_id
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {
            s: pool.submit(screen.api.catalog_season, title_id, s, get_lang(screen.page)) for s in range(1, here_season)
        }
        for s, fut in futures.items():
            try:
                season_eps = fut.result()
            except Exception:
                log_api_failure(
                    _log,
                    "could not load season %d for title_id=%r while checking earlier gaps",
                    s,
                    title_id,
                )
                unreadable.append(s)
                continue
            missing = [
                e["episode"]
                for e in season_eps
                if (s, e["episode"]) not in screen.state["watched_all"] and not is_future_episode(e.get("air_date"))
            ]
            if missing:
                earlier[s] = missing
    return earlier, unreadable


# Size reason: over the limits until BACKLOG B36 splits it.
def _earlier_confirm(screen: ScreenPort, here: Position, current_gap: list, earlier_gap: dict):
    _ = tr(screen.page)

    def on_confirm():
        errors: list[int] = []

        def mark_all_gaps():
            errors.extend(_mark_earlier_on_server(screen, here, current_gap, earlier_gap))
            # Refresh from the server rather than reconstructing state by hand: a partial failure must never leave
            # the UI claiming episodes are watched that the server did not save (or the other way round).
            screen.apply_watched(screen.api.list_episodes(screen.show.item_id))

        def on_done():
            if not on_episode_route(screen.page):
                return  # the change is saved; nothing is drawn or said on another screen
            screen.repaint()
            if errors:
                screen.notify(_("Could not mark all earlier episodes — please try again"), error=True)

        run_action(
            screen.page,
            screen.api,
            mark_all_gaps,
            on_error=lambda msg: screen.notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=on_done,
        )

    return on_confirm


# Size reason: over the limits until BACKLOG B36 splits it.
def _mark_earlier_on_server(
    screen: ScreenPort, here: Position, current_gap: list, earlier_gap: dict[int, list[int]]
) -> list[int]:
    """Mark each gap episode watched on the server. Returns the seasons whose request failed."""
    errors: list[int] = []
    for s, episodes in earlier_gap.items():
        try:
            screen.api.bulk_episodes(BulkEpisodes(screen.show.item_id, s, episodes, watched=True))
        except Exception:
            log_api_failure(_log, "could not bulk-mark season %d for item_id=%r", s, screen.show.item_id)
            errors.append(s)
    if current_gap:
        try:
            screen.api.bulk_episodes(
                BulkEpisodes(screen.show.item_id, here.season, [prev["episode"] for prev in current_gap], watched=True)
            )
        except Exception:
            log_api_failure(_log, "could not bulk-mark season %d for item_id=%r", here.season, screen.show.item_id)
            errors.append(here.season)
    return errors


def open_later_gap(screen: ScreenPort, here: Position) -> None:
    """Offer to unmark every watched episode after `here`, in this season or any later one. No extra fetch is needed:
    the watch list already spans the whole show."""
    _ = tr(screen.page)
    if not on_episode_route(screen.page):
        return
    later = [
        (s, e)
        for (s, e) in screen.state["watched_all"]
        if (s, e) != here and (s > here.season or (s == here.season and e > here.episode))
    ]
    if not later:
        return

    def on_confirm():
        errors: list[int] = []

        def unmark_all_later():
            errors.extend(_unmark_later_on_server(screen, later))
            # Same reasoning as the earlier-gap refresh: never leave the UI out of sync with the server.
            screen.apply_watched(screen.api.list_episodes(screen.show.item_id))

        def on_done():
            if not on_episode_route(screen.page):
                return  # the change is saved; nothing is drawn or said on another screen
            screen.repaint()
            if errors:
                screen.notify(_("Could not unmark all later episodes — please try again"), error=True)

        run_action(
            screen.page,
            screen.api,
            unmark_all_later,
            on_error=lambda msg: screen.notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=on_done,
        )

    open_unmark_later_dialog(screen.page, len(later), on_confirm)


def _unmark_later_on_server(screen: ScreenPort, later: list[tuple[int, int]]) -> list[int]:
    """Unmark each later episode on the server, one request per season. Returns the seasons whose request failed."""
    by_season: dict[int, list[int]] = {}
    for s, e in later:
        by_season.setdefault(s, []).append(e)
    errors: list[int] = []
    for s, episodes in by_season.items():
        try:
            screen.api.bulk_episodes(BulkEpisodes(screen.show.item_id, s, episodes, watched=False))
        except Exception:
            log_api_failure(_log, "could not bulk-unmark season %d for item_id=%r", s, screen.show.item_id)
            errors.append(s)
    return errors
