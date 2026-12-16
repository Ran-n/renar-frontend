#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:23:57.764932
Revised: 2026/12/14 01:22:57.680237

Getting the episode screen's data: the fetch behind a load (season, watch history, label style and community rating,
together) and the draw that follows it. Runs on a worker thread; navigation between episodes lives in episode_nav.py.
"""

import logging
from concurrent.futures import ThreadPoolExecutor

from api_client import ApiError, log_api_failure
from branding.themes import DEFAULT_EPISODE_LABEL_STYLE
from i18n import get_lang, tr
from views.load_failure import failure_with_retry
from views.title.episode_state import ScreenPort, watched_index
from views.ui import api_error_message, handle_401

_log = logging.getLogger(__name__)


def load(screen: ScreenPort) -> None:
    """Fetch the season, the watch history, the viewer's label style and the episode's community rating together, so
    the spinner shows for one round-trip, then draw the episode. However the load ends, the busy flag is released, so
    navigation and repaints are never blocked by a failure; a failure shows a "Try again" line."""
    screen.cached["comments"] = None  # a fresh load is always a different episode
    screen.cached["guest_row"] = None
    try:
        _load_and_draw(screen)
    except Exception as err:
        if not (isinstance(err, ApiError) and handle_401(screen.page, screen.api, err)):
            _show_failure(screen, api_error_message(err, tr(screen.page)))
    finally:
        screen.state["busy"] = False


def _load_and_draw(screen: ScreenPort) -> None:
    api, season, episode = screen.api, screen.season, screen.episode
    title_id, item_id = screen.show.title_id, screen.show.item_id
    with ThreadPoolExecutor(max_workers=4) as pool:
        eps_future = pool.submit(api.catalog_season, title_id, season, get_lang(screen.page))
        watched_future = pool.submit(api.list_episodes, item_id) if item_id else None
        me_future = pool.submit(api.me)
        ratings_future = pool.submit(api.episode_ratings, title_id, season, episode)
        try:
            eps = eps_future.result()
        except Exception as err:
            log_api_failure(_log, "could not load episode %d×%02d for title_id=%r", season, episode, title_id)
            if not (isinstance(err, ApiError) and handle_401(screen.page, api, err)):
                _show_failure(screen, tr(screen.page)("Could not load this episode"))
            return
        _take_season(screen, eps)
        if watched_future is not None:
            _load_watch_history(screen, watched_future)
        _load_label_style(screen, me_future)
        _load_episode_ratings(screen, ratings_future)
    screen.build()


def _take_season(screen: ScreenPort, eps: list[dict]) -> None:
    state = screen.state
    state["eps"] = eps
    state["ep"] = next((e for e in eps if e["episode"] == screen.episode), None)
    state["custom_still_url"] = None
    state["custom_still_artwork_id"] = None
    state["history_failed"] = False


def _show_failure(screen: ScreenPort, message: str) -> None:
    """The error line of a failed load, with a "Try again" that runs the same load (reload)."""
    screen.body.controls = [failure_with_retry(screen.page, message, screen.reload)]
    screen.page.update()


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
            state["custom_still_artwork_id"] = custom_still.get("still_artwork_id")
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
