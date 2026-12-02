#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:23:57.760278
Revised: 2026/12/01 10:32:40.855706

The two history dialogs behind an episode's rating and rewatch buttons, and the refetch that follows a change made
in them or to the episode's watch date. Split from episode_watch_handlers.py: these handlers only read the history,
never mark or grade anything.
"""

import logging

from api_client import log_api_failure
from views.title.episode_state import EpisodeSnapshot, Position, ScreenPort, watched_index
from views.title.rating_history_dialog import open_rating_history_dialog
from views.title.rewatch_widget import open_rewatch_history_dialog

_log = logging.getLogger(__name__)


def _server_row(screen: ScreenPort, here: Position) -> dict | None:
    return watched_index(screen.api.list_episodes(screen.show.item_id).get("watched", [])).get(here)


def refresh_watch(screen: ScreenPort, here: Position) -> None:
    """The dialogs' summaries are title-scoped, not per-episode, and carry no date: refetch this episode's own row so
    the badges pick up whichever watch-through is now latest, and the date line the date the server keeps."""
    try:
        screen.set_watch(here, _server_row(screen, here))
    except Exception:
        log_api_failure(_log, "could not refresh episode after history change")


def date_new_watch(screen: ScreenPort, here: Position) -> None:
    """An episode just marked: take the row the server made, whose date the date line shows. The row the screen made
    stays when the answer lacks it."""
    try:
        row = _server_row(screen, here)
    except Exception:
        log_api_failure(_log, "could not read the date of a new watch")
        return
    if row is not None:
        screen.set_watch(here, row)


def rating_history_handler(screen: ScreenPort, snap: EpisodeSnapshot):
    def open_history(e):
        def on_changed(summary: dict):
            refresh_watch(screen, snap.here)
            screen.refresh_ep_ratings(snap.here)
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
            refresh_watch(screen, snap.here)
            screen.refresh_ep_ratings(snap.here)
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
