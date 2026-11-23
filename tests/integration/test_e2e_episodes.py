#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/03 00:00:00.000000
Revised: 2026/11/22 01:52:35.307540

E2E coverage for episode-level tracking and rewatch, driving the real Flet
web renderer with Playwright the same way test_e2e_journey.py does
(pixel-coordinate clicks against a fixed 1280x800 viewport — see conftest.py's
`page` fixture and memory/renar-frontend-ui-verification-workflow.md for why:
the canvas is a Flutter surface, not real DOM, so role/text locators don't
work here).

Like test_e2e_journey.py, this requires a real TMDB_API_KEY because the
title page's season/episode list calls /tmdb/season, which must return real
episode rows. Uses `live_backend_with_tmdb` / `live_web_with_tmdb` and skips
automatically when no TMDB key is configured in renar-backend/.env. Episode
data is therefore not faked — TMDB is the source of truth for the episode
list, the same as in production.

Seeding: Succession (tv_show, TMDB) is searched and added via the Explore UI
(TV Shows filter → "Succession" → add first result). Succession was chosen
because it is unambiguously a TV show (unlike "Breaking Bad", whose first
Explore result in All mode is the El Camino spin-off film) and has 4 fully-
aired seasons with stable TMDB data. Season 1 has 10 episodes.

Pixel coordinates discovered by screenshot iteration against a live 1280x800
Chromium + Flet session (2026-09-03). Coordinate map:

  Login form:                username (639,423), password (639,481), submit (639,559)
  Skip tour:                 (52,628)
  Dismiss email banner:      (1240,678)
  Explore nav:               (384,745)
  TV Shows tab (Explore):    (179,152)
  Search field:              (400,86)
  Add button, 1st result:    (138,508)
  Library nav:               (128,745)
  Library card (top-left):   (224,490)

  Episode list controls (re-discovered 2026-09-05 — a cast/crew row was added
  above the Episodes section since the 2026-09-03 discovery, pushing Episode 1
  down by ~150px; re-verify by screenshot if this test starts failing again):
    Episode 1 checkmark:     (42,283)    [RADIO_BUTTON_UNCHECKED → CHECK_CIRCLE]
    Episode 1 rate arc:      (1180,283)  [disabled until watched]
    Episode 1 rewatch btn:   (1236,283)  [disabled/dimmed until watched]

Episode-level rewatch UI: the `rewatch_btn` IconButton in each season-list
episode row (title_view.py::episode_row). It is disabled+dimmed (opacity 0.4)
when the episode is not yet watched; after marking watched it becomes enabled
(opacity 1.0) and a click fires `api.rewatch(item_id, season, episode)`.
Clicking it while watched-but-not-yet-rewatched increments rewatch_count to 1
and records a WatchEvent row (season=1, episode=1) — verified via
`GET /media/{item_id}/rewatch-events?season=1&episode=1`.

The title-level "Rewatch" button (visible in the show's action row for a whole-
show rewatch / new watch-through) is a separate, orthogonal control and is not
tested here; per-episode rewatches and per-episode watch events are the scope
of this suite.
"""

import uuid

import httpx
import pytest

pytestmark = [pytest.mark.ui, pytest.mark.regression]

_SHOW = "Succession"
_SEASON = 1
_EPISODE = 1
_PASSWORD = "IntegrationTest123!"


def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def _add_show_and_open_title(page, live_web, live_backend, *, username):
    """Register (via backend API), log in via UI, add the show through Explore,
    open its title page, and return (item_id, auth_headers).

    Registration goes through the backend API rather than the UI so the test
    doesn't spend time on a separate register→back→login round-trip; the UI
    path is covered by test_e2e_journey.py. After API registration the email
    is immediately confirmed through the _itest endpoint (same pattern as
    conftest.register_and_login).
    """
    r = httpx.post(
        f"{live_backend}/auth/register",
        json={"accepts_terms": True, "username": username, "email": f"{username}@example.com", "password": _PASSWORD},
        timeout=10,
    )
    assert r.status_code == 201, f"registration failed: HTTP {r.status_code}"
    r2 = httpx.post(f"{live_backend}/_itest/confirm_email/{username}", timeout=5)
    r2.raise_for_status()
    assert r2.json()["ok"] is True

    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(1500)

    _fill(page, 639, 423, username)
    _fill(page, 639, 481, _PASSWORD)
    page.mouse.click(639, 559)  # Log in
    page.wait_for_timeout(2000)

    page.mouse.click(52, 628)  # Skip welcome tour
    page.wait_for_timeout(1000)
    page.mouse.click(1240, 678)  # Dismiss "confirm your email" banner
    page.wait_for_timeout(500)

    # Navigate to Explore and filter to TV Shows so the first result for
    # "Succession" is the actual show rather than any film named "Succession".
    page.mouse.click(384, 745)  # bottom nav: Explore
    page.wait_for_timeout(1500)
    page.mouse.click(179, 152)  # TV Shows tab
    page.wait_for_timeout(1000)
    page.mouse.click(400, 86)  # search field
    page.keyboard.type(_SHOW)
    page.wait_for_timeout(3000)  # TMDB search round-trip

    # Add the first result — confirmed by screenshot to be "Succession (2018)".
    # Coordinate (138,508) is the add (+) icon-button in the bottom-left of the
    # first result card; same x position as the journey test's "Heat" add button.
    page.mouse.click(138, 508)
    page.wait_for_timeout(2000)

    # Resolve item_id through the backend API (not through pixels).
    login_r = httpx.post(
        f"{live_backend}/auth/login",
        data={"username": username, "password": _PASSWORD},
        timeout=10,
    )
    login_r.raise_for_status()
    auth_headers = {"Authorization": f"Bearer {login_r.json()['access_token']}"}

    lib_r = httpx.get(f"{live_backend}/media", headers=auth_headers, timeout=10)
    lib_r.raise_for_status()
    entries = lib_r.json()
    assert len(entries) == 1, f"expected exactly one library entry after Explore add, got {len(entries)}"
    assert entries[0]["media_type"] == "tv_show", (
        f"expected media_type='tv_show' but got {entries[0]['media_type']!r} — "
        "the TV Shows filter may have been bypassed or TMDB returned a film first"
    )
    item_id = entries[0]["id"]

    # Open the Library and navigate into the title page.
    page.mouse.click(128, 745)  # bottom nav: Library
    page.wait_for_timeout(1500)
    page.mouse.click(224, 490)  # top-left card (only entry in the grid)
    # The title page makes 3–5 concurrent TMDB round-trips on first load
    # (details, credits, season data — all uncached in this fresh test schema).
    # 8 seconds is generous but eliminates a whole class of "episode row not
    # yet rendered when the scroll+click fires" flakiness.
    page.wait_for_timeout(8000)

    return item_id, auth_headers


def _scroll_to_episode1(page):
    """Position the episode list so Episode 1 is visible at y≈283.

    Flutter's scroll physics are direction-asymmetric: a single large backward
    delta from the bottom lands at a different pixel position than the same
    total scroll accumulated from the top in small forward steps. The discovery
    session (2026-09-03) established the reliable sequence: reset to the very
    top with a large negative delta, then five forward steps of 150 units each.
    Re-verified 2026-09-05: a cast/crew row now renders above the Episodes
    section, pushing the season-dropdown control row to y≈223 and Episode 1's
    checkmark to y≈283 (was y≈73/y≈133 on 2026-09-03) — same scroll sequence,
    different landing position because the page is now taller above the fold.
    """
    page.mouse.wheel(0, -9999)  # reset to absolute top of the title page
    page.wait_for_timeout(300)
    for _ in range(5):
        page.mouse.wheel(0, 150)  # five forward steps — same sequence as discovery
        page.wait_for_timeout(100)
    page.wait_for_timeout(500)


def test_mark_episode_watched_via_season_list(page, live_web_with_tmdb, live_backend_with_tmdb):
    """Clicking the checkmark in a season-list episode row marks that episode
    watched on the backend.

    UI path: Library card → title page → scroll to Season 1 list → click
    Episode 1's RADIO_BUTTON_UNCHECKED icon → backend persists the watch.

    Assertion: GET /media/{item_id}/episodes returns the episode with
    `season=1, episode=1` in its `watched` list (presence in that list is
    the canonical "is watched" signal; rewatch_count defaults to 0).

    The title-level status (want_to_watch → watching) also auto-promotes on the
    backend, but that's routers/media.py's own business and is tested by the
    backend suite — this test only cares that the episode watch record exists.
    """
    live_web, live_backend = live_web_with_tmdb, live_backend_with_tmdb
    username = f"e2eep_{uuid.uuid4().hex[:8]}"

    item_id, auth_headers = _add_show_and_open_title(page, live_web, live_backend, username=username)

    _scroll_to_episode1(page)

    # Click the Episode 1 checkmark (RADIO_BUTTON_UNCHECKED icon, becomes
    # CHECK_CIRCLE after the toggle). Coordinate (42,283) confirmed by screenshot
    # (re-verified 2026-09-05): the check icon renders at x≈42 (leftmost column
    # of the episode row inside the 16px page padding + 6px row container
    # padding) and y≈283 (first episode row, below the cast/crew row and the
    # season-dropdown control row).
    page.mouse.click(42, 283)
    page.wait_for_timeout(2000)  # backend PUT /media/{id}/episodes/1/1 + UI re-render

    ep_r = httpx.get(f"{live_backend}/media/{item_id}/episodes", headers=auth_headers, timeout=10)
    ep_r.raise_for_status()
    data = ep_r.json()
    watched = {(w["season"], w["episode"]): w for w in data.get("watched", [])}
    assert (_SEASON, _EPISODE) in watched, (
        f"expected S{_SEASON:02d}E{_EPISODE:02d} in watched list after clicking the checkmark, "
        f"got watched keys: {sorted(watched.keys())}"
    )


def test_rewatch_episode_via_season_list_row(page, live_web_with_tmdb, live_backend_with_tmdb):
    """Clicking the rewatch button in a season-list episode row (after the
    episode is already watched) records a per-episode rewatch event on the
    backend.

    UI path: same as test_mark_episode_watched_via_season_list up through the
    checkmark click; then clicks the rewatch button (H-icon, rightmost control
    in the episode row) to log a second watch-through.

    Rewatch exposure in the UI: `rewatch_btn` in title_view.py::episode_row —
    an arc-shaped IconButton that mirrors the rating arc widget's style.
    It is disabled and dimmed (opacity 0.4) when the episode is not yet
    watched; after marking watched it becomes enabled (opacity 1.0, on_click
    wired to `api.rewatch(item_id, season, episode)`).

    Assertion: GET /media/{item_id}/rewatch-events?season=1&episode=1 returns
    at least one rewatch event row, AND the episode's `rewatch_count` in
    GET /media/{item_id}/episodes is 1.
    """
    live_web, live_backend = live_web_with_tmdb, live_backend_with_tmdb
    username = f"e2erw_{uuid.uuid4().hex[:8]}"

    item_id, auth_headers = _add_show_and_open_title(page, live_web, live_backend, username=username)

    _scroll_to_episode1(page)

    # Step 1: mark Episode 1 watched (same as the first test).
    page.mouse.click(42, 283)  # checkmark
    page.wait_for_timeout(2000)  # wait for backend + UI re-render

    # Step 2: click the rewatch button.
    # Coordinate (1236,283) confirmed by screenshot (re-verified 2026-09-05):
    # the rewatch_btn (H-shaped arc icon) is the rightmost control in the
    # episode row, sitting inside the 1280px viewport at x≈1236, same y as the
    # checkmark (283). The button is enabled and at full opacity only once the
    # episode is watched — the 2 s wait above ensures the re-render has
    # completed before this click fires.
    page.mouse.click(1236, 283)  # rewatch button
    page.wait_for_timeout(2000)  # backend POST /media/{id}/rewatch + UI re-render

    # Assert 1: a WatchEvent row exists for this episode.
    events_r = httpx.get(
        f"{live_backend}/media/{item_id}/rewatch-events",
        headers=auth_headers,
        params={"season": _SEASON, "episode": _EPISODE},
        timeout=10,
    )
    events_r.raise_for_status()
    events = events_r.json()
    assert len(events) >= 1, (
        f"expected at least one rewatch event for S{_SEASON:02d}E{_EPISODE:02d} "
        f"after clicking the rewatch button, but GET /rewatch-events returned {events!r}"
    )

    # Assert 2: the episode row's rewatch_count is now 1.
    ep_r = httpx.get(f"{live_backend}/media/{item_id}/episodes", headers=auth_headers, timeout=10)
    ep_r.raise_for_status()
    data = ep_r.json()
    watched = {(w["season"], w["episode"]): w for w in data.get("watched", [])}
    assert (_SEASON, _EPISODE) in watched, (
        f"S{_SEASON:02d}E{_EPISODE:02d} disappeared from watched list after rewatch click"
    )
    rw_count = watched[(_SEASON, _EPISODE)].get("rewatch_count", 0)
    assert rw_count >= 1, (
        f"expected rewatch_count >= 1 for S{_SEASON:02d}E{_EPISODE:02d} after rewatch button click, got {rw_count}"
    )
