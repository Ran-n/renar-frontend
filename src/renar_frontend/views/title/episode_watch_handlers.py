#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:23:57.758274
Revised: 2026/12/14 00:12:40.762373

What the watch buttons of one episode do when pressed: mark or unmark it, undo a rewatch, rate it, log a rewatch and
open the two history dialogs. Each handler acts on the episode the build was drawn for (`EpisodeSnapshot.here`).
"""

from dataclasses import dataclass

from api_params import EpisodeKey, EpisodeWrite
from i18n import tr
from media_labels import is_future_episode
from views.single_action import SingleAction
from views.title.episode_gaps import on_episode_route, open_earlier_gap, open_later_gap
from views.title.episode_history import date_new_watch, rating_history_handler, rewatch_history_handler
from views.title.episode_state import EpisodeSnapshot, ScreenPort
from views.title.rating_dialog import open_rating_dialog
from views.title.rating_widget import clamp_rating
from views.ui import run_action


@dataclass(frozen=True)
class WatchHandlers:
    toggle: object
    rate: object
    rewatch: object
    rating_history: object
    rewatch_history: object


def build_handlers(screen: ScreenPort, snap: EpisodeSnapshot, saving: SingleAction) -> WatchHandlers:
    return WatchHandlers(
        toggle=_toggle_handler(screen, snap, saving),
        rate=_rate_handler(screen, snap),
        rewatch=_rewatch_handler(screen, snap, saving),
        rating_history=rating_history_handler(screen, snap),
        rewatch_history=rewatch_history_handler(screen, snap),
    )


def _toggle_handler(screen: ScreenPort, snap: EpisodeSnapshot, saving: SingleAction):
    def toggle(e):
        w = screen.state["watched_all"].get(snap.here)
        rewatch_count = (w or {}).get("rewatch_count") or 0
        if w is not None and rewatch_count > 0:
            _undo_last_rewatch(screen, snap, saving, w)
            return
        now_watched = w is None
        if now_watched and is_future_episode(snap.ep.get("air_date")):
            # Belt-and-braces: the check button is already disabled for an unaired episode.
            return

        def on_toggled():
            new_watch = {"season": snap.here.season, "episode": snap.here.episode, "rating": None, "rewatch_count": 0}
            screen.set_watch(snap.here, new_watch if now_watched else None)
            if now_watched:
                date_new_watch(screen, snap.here)
            if not on_episode_route(screen.page):
                return  # the user left the episode screen: the change is saved, nothing is drawn or asked
            screen.repaint()
            if snap.here != (screen.season, screen.episode):
                return  # no questions about an episode no longer on screen
            if now_watched:
                open_earlier_gap(screen, snap.here)
            else:
                open_later_gap(screen, snap.here)

        saving.run(
            lambda: screen.api.set_episode(
                EpisodeKey(screen.show.item_id, snap.here.season, snap.here.episode), EpisodeWrite(watched=now_watched)
            ),
            on_toggled,
        )

    return toggle


# Size reason: over the limits until BACKLOG B36 splits it.
def _undo_last_rewatch(screen: ScreenPort, snap: EpisodeSnapshot, saving: SingleAction, w: dict):
    """Already rewatched at least once: step down one rewatch instead of jumping to fully unwatched, same as the
    season-list rows. The backend also clears any rating on this same tap (see undo_rewatch's docstring)."""
    _ = tr(screen.page)
    holder: dict = {}

    def on_undone():
        screen.set_watch(snap.here, {**w, "rewatch_count": (w.get("rewatch_count") or 0) - 1, "rating": None})
        if not on_episode_route(screen.page):
            return  # the change is saved; nothing is drawn or said on another screen
        screen.repaint()
        if holder["s"].get("rating_cleared"):
            screen.notify(_("Rating removed"))

    saving.run(
        lambda: holder.__setitem__(
            "s", screen.api.undo_rewatch(screen.show.item_id, snap.here.season, snap.here.episode)
        ),
        on_undone,
    )


def _rate_handler(screen: ScreenPort, snap: EpisodeSnapshot):
    _ = tr(screen.page)

    def rate(e):
        def save(value: int | None):
            def on_rated():
                known = screen.state["watched_all"].get(snap.here) or {}
                screen.set_watch(
                    snap.here,
                    {**known, "season": snap.here.season, "episode": snap.here.episode, "rating": value},
                )
                if not on_episode_route(screen.page):
                    return  # the rating is saved; nothing is drawn on another screen
                screen.refresh_ep_ratings(snap.here)
                snap.comments.refresh_my_rating(value)
                screen.repaint()

            run_action(
                screen.page,
                screen.api,
                lambda: screen.api.set_episode(
                    EpisodeKey(screen.show.item_id, snap.here.season, snap.here.episode),
                    EpisodeWrite(watched=True, rating=value),
                ),
                on_error=lambda msg: screen.notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_rated,
            )

        open_rating_dialog(
            screen.page,
            _("Rate {name}").format(name=snap.ep["name"]),
            clamp_rating((screen.state["watched_all"].get(snap.here) or {}).get("rating")),
            on_save=save,
        )

    return rate


def _rewatch_handler(screen: ScreenPort, snap: EpisodeSnapshot, saving: SingleAction):
    def do_rewatch(e):
        def on_rewatched():
            w = screen.state["watched_all"].get(snap.here)
            w = w or {"season": snap.here.season, "episode": snap.here.episode, "rating": None}
            screen.set_watch(snap.here, {**w, "rewatch_count": (w.get("rewatch_count") or 0) + 1})
            if not on_episode_route(screen.page):
                return  # the rewatch is saved; nothing is drawn on another screen
            screen.repaint()

        saving.run(
            lambda: screen.api.rewatch(screen.show.item_id, snap.here.season, snap.here.episode),
            on_rewatched,
        )

    return do_rewatch
