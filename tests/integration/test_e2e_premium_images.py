#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/05 17:20:26.623708
Revised: 2026/12/20 14:41:47.982462

E2E coverage for Premium's custom poster/backdrop/episode-still pickers
(views/title/image_pickers.py's `open_poster_picker`/`open_backdrop_picker`/
`open_episode_still_picker`, all thin wrappers around `views/ui.py`'s shared
`open_alternate_image_picker`), driving the real Flet web renderer with
Playwright the same way test_e2e_journey.py does (pixel-coordinate clicks
against a fixed 1280x800 viewport — see conftest.py's `page` fixture and
memory/renar-frontend-ui-verification-workflow.md for why: the canvas is a
Flutter surface, not real DOM, so role/text locators don't work here).

Uses `live_backend_fake_catalog`/`live_web_fake_catalog` like test_e2e_episodes.py —
these pickers need alternate images, which the fake catalog answers offline (no TMDB key),
and premium status is seeded through `POST /_itest/set_premium/{username}`
(same shortcut as test_e2e_premium.py) since no payment processor exists yet.

Discovery finding: the picker grid's tile images (`ft.Image(src=...)`,
fetched through Renar's `/images` routes) do not render in this headless
Chromium/Playwright environment — screenshots show only the "current
selection" tile (highlighted with an opaque `ft.Colors.PRIMARY` background,
independent of whether its photo loaded), every other tile is visually
blank against the dialog's own dark background. Verified this is a test-
environment image-loading quirk, not a real picker bug: querying the
backend's `/catalog/{title_id}/artwork` endpoint directly returns real alternates for
these titles, and blindly clicking the second tile's *computed* grid
position (tile 1's position + `preview_width/height + spacing`, same layout
the dialog itself uses) reliably applies a different image — confirmed via
the backend API before writing these tests. So these tests click by
computed position, then assert via API, not by reading pixels back off the
grid.

Pixel coordinates + layout discovered by screenshot iteration against a live
1280x800 Chromium + Flet session (2026-09-05). Coordinate map:

  Login form:              username (639,423), password (639,481), submit (639,559)
  Skip tour:                (52,628)
  Dismiss email banner:     (1240,678)
  Explore nav:               (384,745)
  Search field:               (400,86)
  Add button, 1st result:     (138,508)
  Library nav:                (128,745)
  Library card (top-left):    (224,490)
  Poster edit button (title page, corner of the poster art): (105,272)
  Backdrop edit button (title page, corner of the backdrop banner): (1242,94)
  Episode still edit button (episode page, same corner as backdrop): (1242,94)
  Alternate-image grid, tile 1 (the current selection) top-left ≈ (430,287):
    Poster tiles (92x138, spacing 8):    tile N+1 center = tile N center + (100, 0)
    Backdrop/still tiles (160x90, spacing 8): tile N+1 center = tile N center + (168, 0)
  Tile 1 center used here: (476,353) for posters would collide with the
  narrower increment map above — this suite clicks tile 2 directly at
  (576,353) for posters and (654,353) for backdrops/stills, both confirmed
  by discovery to land on a real (if invisible) tile.
"""

import uuid

import httpx
import pytest

from .fake_catalog import FIRST_RESULT_ADD

pytestmark = [pytest.mark.ui, pytest.mark.regression]

_PASSWORD = "IntegrationTest123!"


# The picker's alternates come from the catalog over the network, and saving a pick is
# a round trip of its own: fixed 2 s waits for both failed about one full-suite
# run in two.
_PICKER_LOAD_MS = 8000  # catalog tiles load over the network; 4 s clicked too early on a busy machine
_SAVE_TIMEOUT_MS = 10000


def _poll(page, fetch, ready):
    """Fetch until `ready(result)` or the save timeout; returns the last result."""
    waited = 0
    while True:
        result = fetch()
        if ready(result) or waited >= _SAVE_TIMEOUT_MS:
            return result
        page.wait_for_timeout(500)
        waited += 500


# Size reason: over the limits until BACKLOG B63 splits it.
def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


# Size reason: over the limits until BACKLOG B63 splits it.
def _register_premium_and_login(page, live_web, live_backend, username):
    r = httpx.post(
        f"{live_backend}/auth/register",
        json={"accepts_terms": True, "username": username, "email": f"{username}@example.com", "password": _PASSWORD},
        timeout=10,
    )
    assert r.status_code == 201, f"registration failed: HTTP {r.status_code}"
    r2 = httpx.post(f"{live_backend}/_itest/confirm_email/{username}", timeout=5)
    r2.raise_for_status()
    r3 = httpx.post(f"{live_backend}/_itest/set_premium/{username}", timeout=5)
    r3.raise_for_status()
    assert r3.json()["ok"] is True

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


def _add_film_and_open_title(page, live_backend, username, *, title: str):
    page.mouse.click(384, 745)  # bottom nav: Explore
    page.wait_for_timeout(1500)
    page.mouse.click(400, 86)  # search field
    page.keyboard.type(title)
    page.wait_for_timeout(2000)
    page.mouse.click(*FIRST_RESULT_ADD)  # add first result
    page.wait_for_timeout(2000)

    login_r = httpx.post(f"{live_backend}/auth/login", data={"username": username, "password": _PASSWORD}, timeout=10)
    login_r.raise_for_status()
    auth_headers = {"Authorization": f"Bearer {login_r.json()['access_token']}"}
    entries = httpx.get(f"{live_backend}/media", headers=auth_headers, timeout=10).json()
    assert len(entries) == 1
    item_id = entries[0]["id"]

    page.mouse.click(128, 745)  # bottom nav: Library
    page.wait_for_timeout(1500)
    page.mouse.click(224, 490)  # top-left card (only entry)
    page.wait_for_timeout(8000)  # concurrent catalog round-trips on first title-page load

    return item_id, auth_headers


def test_pick_alternate_poster_persists(page, live_web_fake_catalog, live_backend_fake_catalog):
    """Picking a different poster in the poster picker saves it as the
    item's custom poster.

    Assertion: GET /media returns a non-null `custom_poster_url` for the
    item after the click (null before — confirms the change is real).
    """
    live_web, live_backend = live_web_fake_catalog, live_backend_fake_catalog

    username = f"e2eimgp_{uuid.uuid4().hex[:8]}"
    _register_premium_and_login(page, live_web, live_backend, username)
    item_id, auth_headers = _add_film_and_open_title(page, live_backend, username, title="Pride & Prejudice")

    before = httpx.get(f"{live_backend}/media", headers=auth_headers, timeout=10).json()[0]
    assert before["custom_poster_url"] is None

    page.mouse.click(105, 272)  # poster edit button (bottom-right corner of the poster art)
    page.wait_for_timeout(_PICKER_LOAD_MS)
    page.mouse.click(576, 353)  # 2nd poster tile (computed grid position — see module docstring)
    after = _poll(
        page,
        lambda: httpx.get(f"{live_backend}/media", headers=auth_headers, timeout=10).json()[0],
        lambda entry: entry["custom_poster_url"] is not None,
    )
    assert after["id"] == item_id
    assert after["custom_poster_url"] is not None, "expected a custom_poster_url after picking an alternate poster"


def test_pick_alternate_backdrop_persists(page, live_web_fake_catalog, live_backend_fake_catalog):
    """Picking a different backdrop in the backdrop picker saves it as
    the item's custom backdrop.

    Assertion: GET /media returns a non-null `custom_backdrop_url` for the
    item after the click.
    """
    live_web, live_backend = live_web_fake_catalog, live_backend_fake_catalog

    username = f"e2eimgb_{uuid.uuid4().hex[:8]}"
    _register_premium_and_login(page, live_web, live_backend, username)
    item_id, auth_headers = _add_film_and_open_title(page, live_backend, username, title="Pride & Prejudice")

    before = httpx.get(f"{live_backend}/media", headers=auth_headers, timeout=10).json()[0]
    assert before["custom_backdrop_url"] is None

    page.mouse.click(1242, 94)  # backdrop edit button (top-right corner of the backdrop banner)
    page.wait_for_timeout(_PICKER_LOAD_MS)
    page.mouse.click(654, 353)  # 2nd backdrop tile (computed grid position — see module docstring)
    after = _poll(
        page,
        lambda: httpx.get(f"{live_backend}/media", headers=auth_headers, timeout=10).json()[0],
        lambda entry: entry["custom_backdrop_url"] is not None,
    )
    assert after["id"] == item_id
    assert after["custom_backdrop_url"] is not None, (
        "expected a custom_backdrop_url after picking an alternate backdrop"
    )


def test_pick_alternate_episode_still_persists(page, live_web_fake_catalog, live_backend_fake_catalog):
    """Picking a different still in the episode-still picker saves it
    for that specific episode.

    Assertion: GET /media/{id}/episodes' `custom_stills` list gains an entry
    for (season=1, episode=1) — empty before the click.
    """
    live_web, live_backend = live_web_fake_catalog, live_backend_fake_catalog

    username = f"e2eimgs_{uuid.uuid4().hex[:8]}"
    _register_premium_and_login(page, live_web, live_backend, username)
    item_id, auth_headers = _add_series_and_open(page, live_backend, username)

    before = httpx.get(f"{live_backend}/media/{item_id}/episodes", headers=auth_headers, timeout=10).json()
    assert before["custom_stills"] == []

    _open_episode_one(page)
    after = _pick_second_still(page, live_backend, item_id, auth_headers)
    stills = {(s["season"], s["episode"]) for s in after["custom_stills"]}
    assert (1, 1) in stills, f"expected a custom still recorded for S01E01, got: {after['custom_stills']!r}"


def _add_series_and_open(page, live_backend, username):
    """Add Larkhollow from the TV Shows tab of Explore, then open its title page; returns (item_id, auth_headers)."""
    page.mouse.click(384, 745)  # Explore
    page.wait_for_timeout(1500)
    page.mouse.click(179, 152)  # TV Shows tab — the fixed series is the only show the search finds
    page.wait_for_timeout(1000)
    page.mouse.click(400, 86)  # search field
    page.keyboard.type("Larkhollow")
    page.wait_for_timeout(3000)
    page.mouse.click(*FIRST_RESULT_ADD)  # add first result
    page.wait_for_timeout(2000)

    login_r = httpx.post(f"{live_backend}/auth/login", data={"username": username, "password": _PASSWORD}, timeout=10)
    login_r.raise_for_status()
    auth_headers = {"Authorization": f"Bearer {login_r.json()['access_token']}"}
    entries = httpx.get(f"{live_backend}/media", headers=auth_headers, timeout=10).json()
    assert len(entries) == 1
    item_id = entries[0]["id"]

    page.mouse.click(128, 745)  # Library
    page.wait_for_timeout(1500)
    page.mouse.click(224, 490)  # only entry
    page.wait_for_timeout(8000)
    return item_id, auth_headers


def _open_episode_one(page):
    """Scroll to Episode 1 and open its episode page."""
    # Scroll to Episode 1 and open it — same sequence as test_e2e_episodes.py's
    # _scroll_to_episode1, re-verified 2026-09-05 (a cast/crew row shifted the
    # list down since the 09-03 discovery).
    page.mouse.wheel(0, -9999)
    page.wait_for_timeout(300)
    for _ in range(5):
        page.mouse.wheel(0, 150)
        page.wait_for_timeout(100)
    page.wait_for_timeout(500)
    page.mouse.click(300, 245)  # Episode 1's title text — opens the episode page
    page.wait_for_timeout(3000)


# Size reason: over the limits until BACKLOG B63 splits it.
def _pick_second_still(page, live_backend, item_id, auth_headers):
    """Open the episode's still picker, pick the second still, and return the episodes once it is saved."""
    page.mouse.click(1242, 94)  # still edit button (same corner as the backdrop banner's)
    page.wait_for_timeout(_PICKER_LOAD_MS)
    page.mouse.click(678, 285)  # 2nd still tile (the stills sit higher: no upload button above them)
    return _poll(
        page,
        lambda: httpx.get(f"{live_backend}/media/{item_id}/episodes", headers=auth_headers, timeout=10).json(),
        lambda data: any((s["season"], s["episode"]) == (1, 1) for s in data["custom_stills"]),
    )
