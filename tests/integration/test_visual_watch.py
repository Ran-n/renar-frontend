#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 16:55:42.040323
Revised: 2026/12/20 21:42:17.786172

Visual baselines of the watch line (items 52 and 53): a finished film's and an episode's page with the date under the
watch controls, and the place chip beside it (closed and open), in dark, light ("Gruvbox light", premium) and
Esperanto at the 360 px minimum width. Baselines: film_watch_date_{dark,light,eo_360},
episode_watch_date_{dark,light,eo_360}, film_watch_place_{closed,open}_{dark,light,eo_360}.
"""

from datetime import datetime, timedelta, timezone

import pytest

from api_client import ApiClient
from api_params import EpisodeKey, WatchPlaceKey

from .conftest import register_and_login
from .fake_catalog import FAKE_SERIES_QUERY, FAKE_SERIES_TITLE, catalog_title_id
from .visual_baseline import compare_to_baseline, ink_in_band, settled_png
from .visual_support import (
    NAV_LIBRARY,
    login_and_skip_tour,
    premium_account,
    switch_to_esperanto,
    use_light_theme,
)

pytestmark = [pytest.mark.ui, pytest.mark.visual]

LOOKS = ["dark", "light", "eo_360"]
# A fixed moment on a fixed clock, so the line reads the same on every machine: "Watched 02 Mar 2015 21:40".
_DATED = datetime(2015, 3, 2, 21, 40, tzinfo=timezone(timedelta(hours=1)))
# Around the episode page's watch controls and date line: the still and guest photos above and below load from
# TMDB at their own pace, so only this band is compared.
_EPISODE_CONTROLS = {"x": 0, "y": 390, "width": 640, "height": 120}


def _prepare(live_backend, client, look: str) -> str:
    """Account for `look` ("dark", "light" or "eo_360"): premium for the light look; returns the username."""
    username = register_and_login(client, live_backend)
    if look == "light":
        premium_account(live_backend, username)
    return username


def _show_in_look(page, live_web, username, *, look: str) -> None:
    login_and_skip_tour(page, live_web, username)
    if look == "light":
        use_light_theme(page)
    if look == "eo_360":
        switch_to_esperanto(page)


def _open_first_title(page, wait_ms: int = 2500) -> None:
    page.mouse.click(*NAV_LIBRARY)
    page.wait_for_timeout(2500)
    page.mouse.click(224, 490)  # the only card
    page.wait_for_timeout(wait_ms)


def _narrow_if_eo(page, look: str) -> None:
    if look == "eo_360":
        page.set_viewport_size({"width": 360, "height": 800})
        page.wait_for_timeout(1500)


@pytest.mark.parametrize("look", LOOKS)
def test_film_watch_date_matches_baseline(page, live_web, live_backend, api_client, look):
    """A finished film's page with its dated watch under the controls."""
    username = _prepare(live_backend, api_client, look)
    film = api_client.create_media({"media_type": "film", "title": "Dated Film", "status": "completed"})
    api_client.set_watch_date(film["id"], _DATED)

    _show_in_look(page, live_web, username, look=look)
    _open_first_title(page)
    _narrow_if_eo(page, look)
    shot = settled_png(page)
    assert ink_in_band(shot, top=398, bottom=418) > 200, "no date line drawn under the watch controls"
    compare_to_baseline(f"film_watch_date_{look}", shot)


@pytest.mark.parametrize("look", LOOKS)
def test_episode_watch_date_matches_baseline(page, live_web_fake_catalog, live_backend_fake_catalog, look):
    """An episode's page of the fixed series (fake catalog): its check, rate and rewatch buttons and the date line."""
    client = ApiClient(base_url=live_backend_fake_catalog)
    try:
        username = _prepare(live_backend_fake_catalog, client, look)
        show = client.create_media({
            "media_type": "tv_show",
            "title": FAKE_SERIES_TITLE,
            "title_id": catalog_title_id(client, FAKE_SERIES_QUERY, "series"),
            "status": "watching",
        })
        client.set_episode(EpisodeKey(show["id"], 1, 1))
        client.set_watch_date(show["id"], _DATED, 1, 1)

        _show_in_look(page, live_web_fake_catalog, username, look=look)
        _open_first_title(page, wait_ms=8000)
        page.mouse.wheel(0, -9999)
        page.wait_for_timeout(300)
        for _ in range(5):
            page.mouse.wheel(0, 150)
            page.wait_for_timeout(100)
        page.wait_for_timeout(500)
        page.mouse.click(400, 245)  # episode 1's row
        page.wait_for_timeout(5000)
        _narrow_if_eo(page, look)
        clip = {**_EPISODE_CONTROLS, "width": 360} if look == "eo_360" else _EPISODE_CONTROLS
        compare_to_baseline(f"episode_watch_date_{look}", page.screenshot(clip=clip))
    finally:
        client.logout()
        client.close()


@pytest.mark.parametrize("opened", [False, True], ids=["closed", "open"])
@pytest.mark.parametrize("look", LOOKS)
def test_film_watch_place_matches_baseline(page, live_web, live_backend, api_client, look, opened):
    """Item 53: the place chip beside a finished film's date ("Cinema"), closed and open. Offline there is no TMDB, so
    the open choices show the five screens and "Could not load the services" with "Try again": the state a server
    without TMDB gives. The chip (250,407) is opened at 1280 px, before a 360 px look narrows the window."""
    username = _prepare(live_backend, api_client, look)
    film = api_client.create_media({"media_type": "film", "title": "Placed Film", "status": "completed"})
    api_client.set_watch_date(film["id"], _DATED)
    api_client.set_watch_place(film["id"], WatchPlaceKey("cinema"))

    _show_in_look(page, live_web, username, look=look)
    _open_first_title(page)
    if opened:
        page.mouse.click(250, 407)
        page.wait_for_timeout(3000)
    _narrow_if_eo(page, look)
    shot = settled_png(page)
    assert ink_in_band(shot, top=398, bottom=418) > 200, "no date line and place chip drawn under the controls"
    state = "open" if opened else "closed"
    compare_to_baseline(f"film_watch_place_{state}_{look}", shot)
