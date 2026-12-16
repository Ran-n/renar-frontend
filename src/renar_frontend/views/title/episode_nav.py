#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:23:57.767082
Revised: 2026/12/14 01:22:57.710428

Moving around the episode screen: the previous and next episode (within the loaded season, then across a season
boundary), the reload button, and the horizontal swipe that drives both. The loads it starts are episode_loading.load.
"""

import logging

import flet as ft

from api_client import ApiError, log_api_failure
from i18n import get_lang, tr
from views.title.episode_loading import load
from views.title.episode_state import ScreenPort
from views.ui import handle_401, loading_row

_log = logging.getLogger(__name__)

# Primary velocity past which a horizontal drag counts as a swipe (Flutter's signed speed along the drag axis).
SWIPE_THRESHOLD = 200


def go_to(screen: ScreenPort, direction: int) -> None:
    """direction is -1 (previous episode) or +1 (next episode). Steps within the loaded season list first; only hits the
    API again when crossing a season boundary."""
    if _step_in_loaded_season(screen, direction):
        load(screen)
        return
    _ = tr(screen.page)
    target_season = screen.season + direction
    if target_season < 1:
        screen.notify(_("No more episodes"))
        _settle(screen)  # nav_click already swapped the body for the spinner; redraw the episode on screen
        return
    try:
        adj_eps = screen.api.catalog_season(screen.show.title_id, target_season, language=get_lang(screen.page))
    except Exception as err:
        log_api_failure(_log, "could not load adjacent season %d for title_id=%r", target_season, screen.show.title_id)
        if isinstance(err, ApiError) and handle_401(screen.page, screen.api, err):
            screen.state["busy"] = False  # released before leaving: a stuck busy flag would ignore every later swipe
            return
        _notify_season_error(screen, err)
        _settle(screen)
        return
    if not adj_eps:
        screen.notify(_("No more episodes"))
        _settle(screen)
        return
    screen.season = target_season
    screen.episode = adj_eps[0]["episode"] if direction > 0 else adj_eps[-1]["episode"]
    load(screen)


def _step_in_loaded_season(screen: ScreenPort, direction: int) -> bool:
    eps = screen.state["eps"] or []
    idx = next((i for i, e in enumerate(eps) if e["episode"] == screen.episode), None)
    new_idx = None if idx is None else idx + direction
    if idx is not None and 0 <= new_idx < len(eps):
        screen.episode = eps[new_idx]["episode"]
        return True
    return False


def _notify_season_error(screen: ScreenPort, err: Exception) -> None:
    _ = tr(screen.page)
    if isinstance(err, ApiError) and err.status_code == 404:
        screen.notify(_("No more episodes"))  # the show has no such season
    else:
        screen.notify(_("Could not load episodes"), error=True)


def _settle(screen: ScreenPort) -> None:
    """Redraw what is on screen and release the busy flag: the path for a navigation that moved nowhere."""
    screen.build()
    screen.state["busy"] = False


def reload(screen: ScreenPort, e=None) -> None:
    if screen.state["busy"]:
        return
    screen.state["busy"] = True
    screen.body.controls = [loading_row(screen.page)]
    screen.page.update()
    screen.page.run_thread(lambda: load(screen))


def nav_click(screen: ScreenPort, direction: int):
    def handler(e):
        # A drag gesture can fire its end callback more than once, or a second swipe can land while the first is still
        # in flight. Without this guard two go_to() calls race on the nonlocal season/episode and the episode jumps then
        # snaps back. Dropped once busy; cleared by load() or go_to()'s own early-outs when the trip settles.
        if screen.state["busy"]:
            return
        screen.state["busy"] = True
        screen.body.controls = [loading_row(screen.page)]
        screen.page.update()
        screen.page.run_thread(lambda: go_to(screen, direction))

    return handler


def on_swipe_end(screen: ScreenPort, e: ft.DragEndEvent) -> None:
    """Swipe right-to-left (negative velocity) goes to the next episode; left-to-right goes back, like a carousel."""
    v = e.primary_velocity or 0
    if v <= -SWIPE_THRESHOLD:
        nav_click(screen, 1)(e)
    elif v >= SWIPE_THRESHOLD:
        nav_click(screen, -1)(e)
