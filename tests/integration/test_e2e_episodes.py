#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/03 00:00:00.000000
Revised: 2026/12/20 21:42:17.757020

E2E coverage for episode-level tracking and rewatch, driving the real Flet
web renderer with Playwright the same way test_e2e_journey.py does
(pixel-coordinate clicks against a fixed 1280x800 viewport — see conftest.py's
`page` fixture and memory/renar-frontend-ui-verification-workflow.md for why:
the canvas is a Flutter surface, not real DOM, so role/text locators don't
work here).

The title page's season/episode list calls /catalog/{title_id}/seasons/{season}. Uses
`live_backend_fake_catalog` / `live_web_fake_catalog`: the fictional series "Larkhollow" of
renar-backend's _test_tmdb_series.py answers its seasons, episodes, stills and services offline, so no
TMDB key is needed and no third-party call is made.

Seeding: Larkhollow (tv_show, fake TMDB, id 900302) is searched and added via the Explore UI
(TV Shows filter → "Larkhollow" → add first result). Season 1 has 10 episodes.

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
    Episode 1 checkmark:     (42,245)    [RADIO_BUTTON_UNCHECKED → CHECK_CIRCLE]
    Episode 1 rate arc:      (1180,245)  [disabled until watched]
    Episode 1 rewatch btn:   (1236,245)  [disabled/dimmed until watched]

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

The watch-date test (item 52) changes a finished film's date instead: a film
needs no TMDB, so it runs on the plain offline `live_backend` / `live_web`.
"""

import io
import uuid
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest
from PIL import Image, ImageChops

from api_client import ApiClient
from api_params import DiaryQuery, EpisodeKey

from .conftest import register_and_login
from .fake_catalog import FAKE_SERIES_QUERY, FAKE_SERIES_TITLE, FIRST_RESULT_ADD, catalog_title_id

pytestmark = [pytest.mark.ui, pytest.mark.regression]

_SEASON = 1
_EPISODE = 1
_PASSWORD = "IntegrationTest123!"


# Size reason: over the limits until BACKLOG B63 splits it.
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
    path is covered by test_e2e_journey.py.
    """
    _register_and_confirm(live_backend, username)
    _log_in_and_dismiss_prompts(page, live_web, username)
    _add_first_search_result(page)
    item_id, auth_headers = _resolve_library_entry(live_backend, username)
    _open_library_title(page)
    return item_id, auth_headers


def _register_and_confirm(live_backend, username):
    """Create the account through the API and confirm its email through the _itest endpoint (same pattern as
    conftest.register_and_login)."""
    r = httpx.post(
        f"{live_backend}/auth/register",
        json={"accepts_terms": True, "username": username, "email": f"{username}@example.com", "password": _PASSWORD},
        timeout=10,
    )
    assert r.status_code == 201, f"registration failed: HTTP {r.status_code}"
    r2 = httpx.post(f"{live_backend}/_itest/confirm_email/{username}", timeout=5)
    r2.raise_for_status()
    assert r2.json()["ok"] is True


def _log_in_and_dismiss_prompts(page, live_web, username):
    """Log in through the sign-in screen, then skip the welcome tour and dismiss the email banner."""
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


def _add_first_search_result(page):
    """Search Explore for the show, restricted to TV Shows, and add the first result."""
    # Navigate to Explore and filter to TV Shows so the first result for
    # "Larkhollow" is the actual show rather than any film of that name.
    page.mouse.click(384, 745)  # bottom nav: Explore
    page.wait_for_timeout(1500)
    page.mouse.click(179, 152)  # TV Shows tab
    page.wait_for_timeout(1000)
    page.mouse.click(400, 86)  # search field
    page.keyboard.type(FAKE_SERIES_QUERY)
    page.wait_for_timeout(3000)  # catalog search round-trip

    # Add the first result — the fixed series "Larkhollow (fixture series)".
    page.mouse.click(*FIRST_RESULT_ADD)
    page.wait_for_timeout(2000)


def _resolve_library_entry(live_backend, username):
    """The one library entry the add made, read through the backend API (not through pixels), and the auth headers."""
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
        "the TV Shows filter may have been bypassed or the search returned a film first"
    )
    return entries[0]["id"], auth_headers


def _open_library_title(page):
    """Open the Library and navigate into the title page."""
    page.mouse.click(128, 745)  # bottom nav: Library
    page.wait_for_timeout(1500)
    page.mouse.click(224, 490)  # top-left card (only entry in the grid)
    # The title page makes 3–5 concurrent TMDB round-trips on first load
    # (details, credits, season data — all uncached in this fresh test schema).
    # 8 seconds is generous but eliminates a whole class of "episode row not
    # yet rendered when the scroll+click fires" flakiness.
    page.wait_for_timeout(8000)


def _scroll_to_episode1(page):
    """Position the episode list so Episode 1 is visible at y≈245.

    Flutter's scroll physics are direction-asymmetric: a single large backward
    delta from the bottom lands at a different pixel position than the same
    total scroll accumulated from the top in small forward steps. The discovery
    session (2026-09-03) established the reliable sequence: reset to the very
    top with a large negative delta, then five forward steps of 150 units each.
    Re-verified 2026-09-05: a cast/crew row now renders above the Episodes
    section, pushing the season-dropdown control row to y≈223 and Episode 1's
    checkmark to y≈245 (was y≈73/y≈133 on 2026-09-03) — same scroll sequence,
    different landing position because the page is now taller above the fold.
    """
    page.mouse.wheel(0, -9999)  # reset to absolute top of the title page
    page.wait_for_timeout(300)
    for _ in range(5):
        page.mouse.wheel(0, 150)  # five forward steps — same sequence as discovery
        page.wait_for_timeout(100)
    page.wait_for_timeout(500)


def test_mark_episode_watched_via_season_list(page, live_web_fake_catalog, live_backend_fake_catalog):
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
    live_web, live_backend = live_web_fake_catalog, live_backend_fake_catalog
    username = f"e2eep_{uuid.uuid4().hex[:8]}"

    item_id, auth_headers = _add_show_and_open_title(page, live_web, live_backend, username=username)

    _scroll_to_episode1(page)

    # Click the Episode 1 checkmark (RADIO_BUTTON_UNCHECKED icon, becomes
    # CHECK_CIRCLE after the toggle). Coordinate (42,245) confirmed by screenshot
    # (re-verified 2026-09-05): the check icon renders at x≈42 (leftmost column
    # of the episode row inside the 16px page padding + 6px row container
    # padding) and y≈245 (first episode row, below the cast/crew row and the
    # season-dropdown control row).
    page.mouse.click(42, 245)
    page.wait_for_timeout(2000)  # backend PUT /media/{id}/episodes/1/1 + UI re-render

    ep_r = httpx.get(f"{live_backend}/media/{item_id}/episodes", headers=auth_headers, timeout=10)
    ep_r.raise_for_status()
    data = ep_r.json()
    watched = {(w["season"], w["episode"]): w for w in data.get("watched", [])}
    assert (_SEASON, _EPISODE) in watched, (
        f"expected S{_SEASON:02d}E{_EPISODE:02d} in watched list after clicking the checkmark, "
        f"got watched keys: {sorted(watched.keys())}"
    )


def test_rewatch_episode_via_season_list_row(page, live_web_fake_catalog, live_backend_fake_catalog):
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
    live_web, live_backend = live_web_fake_catalog, live_backend_fake_catalog
    username = f"e2erw_{uuid.uuid4().hex[:8]}"

    item_id, auth_headers = _add_show_and_open_title(page, live_web, live_backend, username=username)

    _scroll_to_episode1(page)
    _mark_episode_one_watched(page)
    _click_rewatch_on_row(page)
    _assert_rewatch_recorded(live_backend, auth_headers, item_id)


def _mark_episode_one_watched(page):
    """Step 1: mark Episode 1 watched (same as the first test)."""
    page.mouse.click(42, 245)  # checkmark
    page.wait_for_timeout(2000)  # wait for backend + UI re-render


def _click_rewatch_on_row(page):
    """Step 2: click the rewatch button of the watched episode's row."""
    # Coordinate (1236,245) confirmed by screenshot (re-verified 2026-09-05):
    # the rewatch_btn (H-shaped arc icon) is the rightmost control in the
    # episode row, sitting inside the 1280px viewport at x≈1236, same y as the
    # checkmark (245). The button is enabled and at full opacity only once the
    # episode is watched — the 2 s wait above ensures the re-render has
    # completed before this click fires.
    page.mouse.click(1236, 245)  # rewatch button
    page.wait_for_timeout(2000)  # backend POST /media/{id}/rewatch + UI re-render


def _assert_rewatch_recorded(live_backend, auth_headers, item_id):
    """Assert 1: a rewatch event row exists for the episode. Assert 2: its rewatch_count is now 1 or more."""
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


def test_a_watch_date_changed_in_the_browser_reaches_the_api_and_the_diary(page, live_web, live_backend, api_client):
    """Item 52: on a finished film's page, the date line under the watch controls
    opens the date picker, then the time picker; the new date is what the API
    and the diary then say. A film needs no TMDB, so this runs offline.

    Coordinates (1280x800, discovered by screenshot 2026-12-01): the date line
    at (100,407); in the landscape date picker the pencil that switches to typing
    (420,546) and OK (852,453) once it is the typing form; the time picker's OK
    (873,544), keeping the time it opened on."""
    username = register_and_login(api_client, live_backend)
    film = api_client.create_media({
        "media_type": "film",
        "title": f"Dated {uuid.uuid4().hex[:8]}",
        "status": "completed",
    })
    _log_in_and_dismiss_prompts(page, live_web, username)
    page.mouse.click(128, 745)  # bottom nav: Library
    page.wait_for_timeout(2500)
    page.mouse.click(224, 490)  # the only card
    page.wait_for_timeout(2500)

    page.mouse.click(100, 407)  # "Watched …" line
    page.wait_for_timeout(1200)
    page.mouse.click(420, 546)  # type the date instead of picking it
    page.wait_for_timeout(800)
    page.keyboard.press("Control+A")
    page.keyboard.type("03/02/2015")
    page.mouse.click(852, 453)  # OK: the time picker follows
    page.wait_for_timeout(1200)
    page.mouse.click(873, 544)  # OK
    page.wait_for_timeout(2500)

    newest = api_client.list_rewatch_events(film["id"])[0]
    watched = datetime.fromisoformat(newest["watched_at"])
    clock = timezone(timedelta(minutes=newest["utc_offset_minutes"] or 0))
    assert watched.astimezone(clock).date() == date(2015, 3, 2), f"the API has {newest!r}"
    rows = [e for e in api_client.diary(DiaryQuery(kind="film")) if e["item_id"] == film["id"]]
    assert [datetime.fromisoformat(r["watched_at"]).astimezone(clock).date() for r in rows] == [date(2015, 3, 2)]


def test_a_service_set_on_an_episode_carries_to_the_next_one_marked_and_clears(  # noqa: PLR0915 until BACKLOG B63 splits it
    page, live_web_fake_catalog, live_backend_fake_catalog
):
    """Item 53: on an episode's page the chip beside the date opens the choices
    in the page; the first service (TMDB's first; it changes over time) saves it, the chip
    then shows its logo, the next episode marked gets the same service, and
    tapping it again clears it. Coordinates (1280x800, discovered by screenshot
    2026-12-01): Episode 1's row (400,245) after the same scroll as the tests
    above; on its page the place chip (250,491) and, once open, the first screen
    (70,572) and the first platform (88,690), under the screens and the search field.
    The choices stay open after each tap."""
    client = ApiClient(base_url=live_backend_fake_catalog)
    try:
        username = register_and_login(client, live_backend_fake_catalog)
        first_service = client.streaming_providers().services[0]
        show = client.create_media({
            "media_type": "tv_show",
            "title": FAKE_SERIES_TITLE,
            "title_id": catalog_title_id(client, FAKE_SERIES_QUERY, "series"),
            "status": "watching",
        })
        client.set_episode(EpisodeKey(show["id"], 1, 1))
        _log_in_and_dismiss_prompts(page, live_web_fake_catalog, username)
        _open_library_title(page)
        _scroll_to_episode1(page)
        page.mouse.click(400, 245)  # episode 1's page
        page.wait_for_timeout(5000)

        page.mouse.click(250, 491)  # "Where?"
        page.wait_for_timeout(9000)  # the platforms come from the catalog
        page.mouse.click(88, 690)  # the first platform
        page.wait_for_timeout(1500)
        page.mouse.click(70, 572)  # and the TV: the choices stay open
        page.wait_for_timeout(4000)
        client.set_episode(EpisodeKey(show["id"], 1, 2))
        places = {w["episode"]: (w["screen"], w["provider_id"]) for w in client.list_episodes(show["id"])["watched"]}
        service = ("tv", first_service["id"])
        assert places == {1: service, 2: service}, f"the API has {places!r}"
        assert _logo_drawn(page), "the chip shows the fallback icon, not the service's logo"

        # marking episode 2 through the API repainted the page (the library changed): the choices are closed
        page.mouse.click(250, 491)
        page.wait_for_timeout(4000)
        page.mouse.click(88, 690)  # the chosen platform again: cleared, and the screen stays
        page.wait_for_timeout(4000)
        places = {w["episode"]: (w["screen"], w["provider_id"]) for w in client.list_episodes(show["id"])["watched"]}
        assert places == {1: ("tv", None), 2: service}, f"the API has {places!r}"
    finally:
        client.logout()
        client.close()


_LOGO_WAIT_MS = 10000
# Coloured pixels (saturation > 80, value > 50) in the chip's mark: a grey icon has none, the dark
# Filmtap logo about 90 (2026-12-02; its 9 pixels over saturation 120 failed the old threshold).
_LOGO_MIN_PIXELS = 30


def _logo_drawn(page) -> bool:
    """A logo paints colour where the fallback icon is grey: count saturated pixels in the chip's 20 px mark.

    The logo is fetched from the backend after the chip changes, so a busy machine
    can still show the fallback icon for a few seconds: look again until _LOGO_WAIT_MS."""
    waited = 0
    while True:
        if _vivid_pixels(page) > _LOGO_MIN_PIXELS:
            return True
        if waited >= _LOGO_WAIT_MS:
            return False
        page.wait_for_timeout(500)
        waited += 500


def _vivid_pixels(page) -> int:
    shot = page.screenshot(clip={"x": 228, "y": 478, "width": 30, "height": 26})
    _hue, saturation, value = Image.open(io.BytesIO(shot)).convert("HSV").split()
    vivid = ImageChops.multiply(
        saturation.point(lambda p: 255 if p > 80 else 0), value.point(lambda p: 255 if p > 50 else 0)
    )
    return vivid.histogram()[255]
