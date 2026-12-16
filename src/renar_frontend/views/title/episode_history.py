#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:23:57.760278
Revised: 2026/12/14 03:44:09.726320

The two history dialogs behind an episode's rating and rewatch buttons, and the refetch that follows a change made
in them or to the episode's watch date. Split from episode_watch_handlers.py: these handlers only read the history,
never mark or grade anything.
"""

import logging

from api_client import log_api_failure
from i18n import tr
from views.title.episode_gaps import on_episode_route
from views.title.episode_state import EpisodeSnapshot, Position, ScreenPort, watched_index
from views.title.rating_history_dialog import open_rating_history_dialog
from views.title.rewatch_widget import open_rewatch_history_dialog

_log = logging.getLogger(__name__)


def _server_row(screen: ScreenPort, here: Position) -> dict | None:
    return watched_index(screen.api.list_episodes(screen.show.item_id).get("watched", [])).get(here)


def _notify_stale(screen: ScreenPort, here: Position) -> None:
    """The badges or the date on screen are not the server's now: say so, but only while this episode is still the
    one on the page (a reader who left it, or moved to another episode, is not told about it)."""
    if on_episode_route(screen.page) and here == (screen.season, screen.episode):
        screen.notify(tr(screen.page)("Could not load what you have watched"), error=True)


def refresh_watch(screen: ScreenPort, here: Position) -> bool:
    """The dialogs' summaries are title-scoped, not per-episode, and carry no date: refetch this episode's own row so
    the badges pick up whichever watch-through is now latest, and the date line the date the server keeps. False when
    the refetch failed (the reader is told then, while this episode is on the page)."""
    try:
        screen.set_watch(here, _server_row(screen, here))
    except Exception:
        log_api_failure(_log, "could not refresh episode after history change")
        _notify_stale(screen, here)
        return False
    return True


def date_new_watch(screen: ScreenPort, here: Position) -> None:
    """An episode just marked: take the row the server made, whose date the date line shows. The row the screen made
    stays when the answer lacks it."""
    try:
        row = _server_row(screen, here)
    except Exception:
        log_api_failure(_log, "could not read the date of a new watch")
        _notify_stale(screen, here)
        return
    if row is not None:
        screen.set_watch(here, row)


def rating_history_handler(screen: ScreenPort, snap: EpisodeSnapshot):
    def open_history(e):
        def on_changed(summary: dict):
            watch_fresh = refresh_watch(screen, snap.here)
            screen.refresh_ep_ratings(snap.here, quiet=not watch_fresh)  # one notice per change: the watch's, first
            snap.comments.refresh_my_rating((screen.state["watched_all"].get(snap.here) or {}).get("rating"))
            screen.repaint()

        open_rating_history_dialog(
            screen.page,
            screen.api,
            screen.show.item_id,
            snap.ep["name"],
            snap.here.season,
            snap.here.episode,
            on_changed,
        )

    return open_history


def rewatch_history_handler(screen: ScreenPort, snap: EpisodeSnapshot):
    def open_history(e):
        def on_changed(summary: dict):
            watch_fresh = refresh_watch(screen, snap.here)
            screen.refresh_ep_ratings(snap.here, quiet=not watch_fresh)  # one notice per change: the watch's, first
            screen.repaint()

        open_rewatch_history_dialog(
            screen.page,
            screen.api,
            screen.show.item_id,
            snap.ep["name"],
            snap.here.season,
            snap.here.episode,
            on_changed,
        )

    return open_history
