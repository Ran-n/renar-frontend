#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/05 16:18:15.740842
Revised: 2026/12/16 00:10:56.941920

E2E coverage for the Upcoming view (countdown tiers + media-type filter),
driving the real Flet web renderer with Playwright the same way
test_e2e_journey.py does (pixel-coordinate clicks against a fixed 1280x800
viewport — see conftest.py's `page` fixture and
memory/renar-frontend-ui-verification-workflow.md for why: the canvas is a
Flutter surface, not real DOM, so role/text locators don't work here).

Unlike test_e2e_journey.py, this doesn't need TMDB — the plain offline
`live_backend`/`live_web` fixtures are used. /upcoming reads next-episode
data straight off `Title` (normally synced by a background poller from
TMDB), so a test-only endpoint writes it directly instead:
`POST /_itest/set_next_episode/{item_id}` (renar-backend's _test_server.py),
mirroring renar-backend's own tests/test_upcoming.py::_set_title_for_entry.

Since Upcoming is a pure read/filter view (no write path an API assertion
could check), these tests assert against pixel color instead — the same
pattern test_e2e_journey.py uses for its amber login button
(`AMBER_BUTTON`), comparing screenshot pixels rather than reading text off
the canvas.

Pixel coordinates + colors discovered by screenshot iteration against a live
1280x800 Chromium + Flet session (2026-09-05). Coordinate map:

  Login form:          username (639,423), password (639,481), submit (639,559)
  Skip tour:            (52,628)
  Bottom nav Upcoming:  (640,745)
  Media-type tabs:      All (36,88), Films (97,88), TV Shows (178,88)
  First tile card body: (900,299)   [card bgcolor (60,56,54) vs page bg (23,19,11) when empty]
  "TODAY" countdown pill (first tile, "urgent" tier): (1215,295), fill (250,189,47) — same amber as
    AMBER_BUTTON in test_e2e_journey.py, i.e. the theme's PRIMARY color.
"""

import io

import httpx
import pytest
from PIL import Image

from .conftest import TEST_PASSWORD, register_and_login

pytestmark = [pytest.mark.ui, pytest.mark.regression]

AMBER_PRIMARY = (250, 189, 47)  # theme PRIMARY — "urgent" (today/tomorrow) countdown tier
CARD_BG = (60, 56, 54)  # SURFACE_CONTAINER_HIGHEST — tile background when an entry is present
EMPTY_BG = (40, 40, 40)  # page background (Gruvbox bg0 #282828) showing through the empty state (no card there)
# The seeded show is linked to a TMDB id from here on: /upcoming lists only TMDB-linked titles, and routes take Renar
# title ids, so the show is added by its name and the test server links it (the id is never sent to TMDB: the backend
# is offline). Each seed takes its own id, offset by the entry's id: both tests share one backend, where a TMDB id
# belongs to one title only.
SEED_TMDB_BASE = 900000


# Size reason: over the limits until BACKLOG B63 splits it.
def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def _pixel(page, x, y):
    return Image.open(io.BytesIO(page.screenshot())).convert("RGB").getpixel((x, y))


def _seed_tv_show_upcoming_today(live_backend, api_client) -> int:
    show = api_client.create_media({
        "title": "Test Show",
        "media_type": "tv_show",
        "status": "watching",
    })
    item_id = show["id"]
    r = httpx.post(
        f"{live_backend}/_itest/set_next_episode/{item_id}",
        params={"days_until": 0, "tmdb_id": SEED_TMDB_BASE + item_id},
        timeout=5,
    )
    r.raise_for_status()
    assert r.json()["ok"] is True
    return item_id


def _login_and_open_upcoming(page, live_web, username):
    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(1500)

    _fill(page, 639, 423, username)
    _fill(page, 639, 481, TEST_PASSWORD)
    page.mouse.click(639, 559)  # Log in
    page.wait_for_timeout(2000)

    page.mouse.click(52, 628)  # Skip welcome tour
    page.wait_for_timeout(1000)

    page.mouse.click(640, 745)  # bottom nav: Upcoming
    page.wait_for_timeout(2000)


def test_today_episode_renders_urgent_tier_countdown_pill(page, live_web, live_backend, api_client):
    """A show whose next episode airs today renders a "TODAY" pill in the
    theme's PRIMARY (amber) color — the "urgent" countdown tier.

    `upcoming_view.py`'s `_countdown()` maps days_until == 0 to the "urgent"
    tier, colored `ft.Colors.PRIMARY` absent a premium override — same amber
    as the login button (test_e2e_journey.py's AMBER_BUTTON), asserted here
    by direct pixel comparison rather than reading the "TODAY" text.
    """
    username = register_and_login(api_client, live_backend)
    _seed_tv_show_upcoming_today(live_backend, api_client)

    _login_and_open_upcoming(page, live_web, username)

    assert _pixel(page, 900, 299) == CARD_BG, "expected the seeded show's tile to be present (All tab, default filters)"
    assert _pixel(page, 1215, 295) == AMBER_PRIMARY, (
        "expected the countdown pill for a today-airing episode to render in the urgent-tier amber color"
    )


def test_media_type_tab_filters_upcoming_list(page, live_web, live_backend, api_client):
    """Switching the Films/TV Shows tab hides/reveals entries of the other
    media type, without a page reload.

    Asserted by pixel: the seeded TV show's tile occupies (900,299) — the
    card's SURFACE_CONTAINER_HIGHEST background — when visible, and that
    same coordinate falls through to the plain page background once the
    Films tab filters it out.
    """
    username = register_and_login(api_client, live_backend)
    _seed_tv_show_upcoming_today(live_backend, api_client)

    _login_and_open_upcoming(page, live_web, username)
    assert _pixel(page, 900, 299) == CARD_BG, "expected the TV show tile visible under the All tab"

    page.mouse.click(97, 88)  # Films tab
    page.wait_for_timeout(1500)
    assert _pixel(page, 900, 299) == EMPTY_BG, "expected the TV show tile hidden under the Films tab"

    page.mouse.click(178, 88)  # TV Shows tab
    page.wait_for_timeout(1500)
    assert _pixel(page, 900, 299) == CARD_BG, "expected the TV show tile visible again under the TV Shows tab"
