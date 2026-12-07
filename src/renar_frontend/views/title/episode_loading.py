#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:23:57.764932
Revised: 2026/12/07 17:22:57.110274

Getting the episode screen's data: the fetch behind a load (season, watch history, label style and community rating,
together) and the draw that follows it. Runs on a worker thread; navigation between episodes lives in episode_nav.py.
"""

import logging
from concurrent.futures import ThreadPoolExecutor

import flet as ft

from api_client import ApiError, log_api_failure
from branding.themes import DEFAULT_EPISODE_LABEL_STYLE
from i18n import get_lang, tr
from views.title.episode_state import ScreenPort, watched_index
from views.ui import handle_401

_log = logging.getLogger(__name__)


def load(screen: ScreenPort) -> None:  # noqa: PLR0914, PLR0915 until BACKLOG B36 splits it
    """Fetch the season, the watch history, the viewer's label style and the episode's community rating together, so
    the spinner shows for one round-trip, then draw the episode."""
    screen.cached["comments"] = None  # a fresh load is always a different episode
    screen.cached["guest_row"] = None
    api, state, season, episode = screen.api, screen.state, screen.season, screen.episode
    tmdb_id, item_id = screen.show.tmdb_id, screen.show.item_id
    with ThreadPoolExecutor(max_workers=4) as pool:
        eps_future = pool.submit(api.tmdb_season, tmdb_id, season, get_lang(screen.page))
        watched_future = pool.submit(api.list_episodes, item_id) if item_id else None
        me_future = pool.submit(api.me)
        ratings_future = pool.submit(api.episode_ratings, tmdb_id, season, episode)
        try:
            eps = eps_future.result()
        except Exception as err:
            log_api_failure(_log, "could not load episode %d×%02d for tmdb_id=%r", season, episode, tmdb_id)
            state["busy"] = False
            if isinstance(err, ApiError) and handle_401(screen.page, api, err):
                return
            _ = tr(screen.page)
            screen.body.controls = [ft.Text(_("Could not load this episode"), color=ft.Colors.ERROR)]
            screen.page.update()
            return
        state["eps"] = eps
        state["ep"] = next((e for e in eps if e["episode"] == episode), None)
        state["custom_still_url"] = None
        state["custom_still_source_url"] = None
        state["history_failed"] = False
        if watched_future is not None:
            _load_watch_history(screen, watched_future)
        _load_label_style(screen, me_future)
        _load_episode_ratings(screen, ratings_future)
    screen.build()
    state["busy"] = False


def _load_watch_history(screen: ScreenPort, watched_future) -> None:
    state, season, episode = screen.state, screen.season, screen.episode
    try:
        watched_data = watched_future.result()
        state["watched_all"] = watched_index(watched_data["watched"])
        state["watch"] = state["watched_all"].get((season, episode))
        custom_still = next(
            (s for s in watched_data.get("custom_stills", []) if s["season"] == season and s["episode"] == episode),
            None,
        )
        if custom_still is not None:
            state["custom_still_url"] = custom_still["still_url"]
            state["custom_still_source_url"] = custom_still.get("still_source_url")
    except Exception:
        log_api_failure(_log, "could not load watch history for item_id=%r", screen.show.item_id)
        state["watch"] = None
        state["watched_all"] = {}
        state["history_failed"] = True


def _load_label_style(screen: ScreenPort, me_future) -> None:
    """The style is re-derived from a fresh /auth/me on every load, never trusted from a cache, so a lapsed subscription
    cannot keep a premium format showing for the life of the app process."""
    try:
        user = me_future.result()
        screen.state["episode_style"] = (
            user.get("episode_label_style", DEFAULT_EPISODE_LABEL_STYLE)
            if user.get("is_premium")
            else DEFAULT_EPISODE_LABEL_STYLE
        )
    except Exception:
        log_api_failure(_log, "could not refresh episode label style — using free default")
        screen.state["episode_style"] = DEFAULT_EPISODE_LABEL_STYLE


def _load_episode_ratings(screen: ScreenPort, ratings_future) -> None:
    try:
        screen.state["ep_ratings"] = ratings_future.result()
    except Exception:
        log_api_failure(_log, "could not load Renar episode ratings for %d×%02d", screen.season, screen.episode)
        screen.state["ep_ratings"] = {"average": None, "count": 0}
