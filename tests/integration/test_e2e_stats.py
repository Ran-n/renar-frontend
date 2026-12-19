#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/05 16:24:17.533644
Revised: 2026/12/16 01:29:13.717000

E2E coverage for the four Stats drill-down pages (Activity, Most watched
shows, Ratings, Genres), driving the real Flet web renderer with Playwright
the same way test_e2e_journey.py does (pixel-coordinate clicks against a
fixed 1280x800 viewport — see conftest.py's `page` fixture and
memory/renar-frontend-ui-verification-workflow.md for why: the canvas is a
Flutter surface, not real DOM, so role/text locators don't work here).

Unlike test_e2e_journey.py, this doesn't need TMDB — the plain offline
`live_backend`/`live_web` fixtures are used. Data is seeded through ordinary
`POST /media` calls (a completed, rated, genre-tagged film + a tv_show with
a few episodes marked watched via `POST /media/{id}/episodes/bulk`), the
same way renar-backend's own tests/test_stats.py does — no TMDB or test-only
endpoint needed, since /stats and its drill-downs all read straight off
data any real user's library already has.

Since every drill-down is a pure read view (no write path an API assertion
could check), these tests assert against pixel presence/color instead — the
same pattern test_e2e_journey.py uses for its amber login button and
test_e2e_upcoming.py uses for its countdown pill and card-vs-empty
background check.

Pixel coordinates + colors discovered by screenshot iteration against a live
1280x800 Chromium + Flet session (2026-09-05). Coordinate map:

  Login form:           username (639,423), password (639,481), submit (639,559)
  Skip tour:             (52,628)
  Bottom nav Stats:      (896,745)
  Back arrow (any Stats drill-down appbar): (28,28)
  Stats tile row, after scrolling wheel(0,150)x6 with mouse over (640,400):
    Activity:            (640,430)
    Most watched shows:  (640,507)
    Ratings:             (640,584)
    Genres:              (640,661)
  Drill-down content pixels (present only when real data rendered):
    Activity "by day of week" bar fill: (170,503), amber (250,189,47)
    Shows tile card body:               (640,106), card bg (60,56,54) vs page bg (23,19,11) when empty
    Ratings distribution bar fill:      (198,243), amber (250,189,47)
    Genres chip fill:                   (60,89), (51,45,34) vs page bg (23,19,11) when empty
"""

import datetime
import io
import uuid

import pytest
from PIL import Image

from .conftest import TEST_PASSWORD, register_and_login

pytestmark = [pytest.mark.ui, pytest.mark.regression]

AMBER_PRIMARY = (250, 189, 47)
SHOWS_CARD_BG = (60, 56, 54)
GENRE_CHIP_FILL = (60, 56, 54)  # tag_pill: SURFACE_CONTAINER_HIGHEST on the default theme
EMPTY_BG = (23, 19, 11)


# Size reason: over the limits until BACKLOG B63 splits it.
def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def _pixel(page, x, y):
    return Image.open(io.BytesIO(page.screenshot())).convert("RGB").getpixel((x, y))


def _seed_stats_data(api_client) -> None:
    # Unique titles: Title rows are a shared catalog, so a plain "Heat" that
    # another test in the same live-backend session created first (without
    # genres) would be reused, and these genres would never reach it.
    tag = uuid.uuid4().hex[:8]
    api_client.create_media({
        "media_type": "film",
        "title": f"Heat {tag}",
        "status": "completed",
        "runtime_minutes": 170,
        "rating": 9,
        "genres": ["Drama", "Crime"],
    })
    show = api_client.create_media({
        "media_type": "tv_show",
        "title": f"Dark {tag}",
        "total_episodes": 26,
        "runtime_minutes": 50,
        "status": "watching",
        "genres": ["Sci-Fi"],
    })
    # one at a time: the backend leaves watches marked in bulk out of activity
    for episode in (1, 2, 3):
        api_client._request("PUT", f"/media/{show['id']}/episodes/1/{episode}", json={"watched": True})


def _login_and_scroll_to_stats_tiles(page, live_web, username):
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

    page.mouse.click(896, 745)  # bottom nav: Stats
    page.wait_for_timeout(2500)

    page.mouse.move(640, 400)
    for _ in range(6):
        page.mouse.wheel(0, 150)
        page.wait_for_timeout(150)
    page.wait_for_timeout(500)


def test_activity_drilldown_renders_streak_bar(page, live_web, live_backend, api_client):
    """The Activity drill-down's "by day of week" bar chart renders a filled
    bar (amber) for the day episodes were watched on, not just empty ticks.
    """
    username = register_and_login(api_client, live_backend)
    _seed_stats_data(api_client)

    _login_and_scroll_to_stats_tiles(page, live_web, username)
    page.mouse.click(640, 430)  # Activity tile
    page.wait_for_timeout(2000)

    # One row per weekday, Mon at y=403, 20 px apart: the bar is on today's row
    # (the seeded episodes were watched today), not a fixed weekday's. The web app
    # sends no clock (ApiClient.sends_clock), so the server counts days in UTC:
    # between local and UTC midnight, the PC's "today" is the wrong row.
    row_y = 403 + 20 * datetime.datetime.now(datetime.UTC).weekday()
    assert _pixel(page, 170, row_y) == AMBER_PRIMARY, "expected a filled amber bar for today's watch activity"


def test_most_watched_shows_drilldown_lists_seeded_show(page, live_web, live_backend, api_client):
    """The Most watched shows drill-down lists the seeded show as a real
    tile (not the empty state)."""
    username = register_and_login(api_client, live_backend)
    _seed_stats_data(api_client)

    _login_and_scroll_to_stats_tiles(page, live_web, username)
    page.mouse.click(640, 507)  # Most watched shows tile
    page.wait_for_timeout(2000)

    assert _pixel(page, 640, 106) == SHOWS_CARD_BG, "expected a #1 ranked show tile, not the empty state"


def test_ratings_drilldown_renders_distribution_bar(page, live_web, live_backend, api_client):
    """The Ratings drill-down's distribution chart renders a filled bar for
    the bucket containing the seeded film's rating."""
    username = register_and_login(api_client, live_backend)
    _seed_stats_data(api_client)

    _login_and_scroll_to_stats_tiles(page, live_web, username)
    page.mouse.click(640, 584)  # Ratings tile
    page.wait_for_timeout(2000)

    assert _pixel(page, 198, 243) == AMBER_PRIMARY, "expected a filled amber bar in the rating distribution chart"


def test_genres_drilldown_lists_seeded_genre_chips(page, live_web, live_backend, api_client):
    """The Genres drill-down renders a genre chip for each genre on the
    seeded titles, not the empty state."""
    username = register_and_login(api_client, live_backend)
    _seed_stats_data(api_client)

    _login_and_scroll_to_stats_tiles(page, live_web, username)
    page.mouse.click(640, 661)  # Genres tile
    page.wait_for_timeout(2000)

    # Any pixel along the first chip row, not one fixed point: the seeded
    # genres tie on count, so their order (and with it which letter sits under
    # a given pixel) changes from run to run.
    row = [_pixel(page, x, 89) for x in range(24, 140, 4)]
    assert GENRE_CHIP_FILL in row, "expected a genre chip, not the empty page background"


def test_the_web_app_sends_no_clock(page, live_web, live_backend, api_client):
    """Item 51: the web app runs in the web server's process, whose clock isn't
    the visitor's, so it sends no X-UTC-Offset. A rewatch logged in the browser
    is stored without an offset; one sent with the header would carry the web
    server's. Stats need a watch to count, and this is the one write a film page
    makes with a single tap: Library card (224,490), then Rewatch (309,357)."""
    username = register_and_login(api_client, live_backend)
    film = api_client.create_media({
        "media_type": "film",
        "title": f"Clockless {uuid.uuid4().hex[:8]}",
        "status": "completed",
    })

    _login_and_open_first_title(page, live_web, username)
    page.mouse.click(309, 357)  # Rewatch
    page.wait_for_timeout(2000)

    events = api_client.list_rewatch_events(film["id"])
    rewatches = [e for e in events if not e["is_initial"]]
    assert len(rewatches) == 1, f"expected the browser's rewatch to be recorded, got {events!r}"
    assert "utc_offset_minutes" in rewatches[0]
    assert rewatches[0]["utc_offset_minutes"] is None, "the web app sent the web server's clock"


def _login_and_open_first_title(page, live_web, username):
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
    page.mouse.click(128, 745)  # bottom nav: Library
    page.wait_for_timeout(2500)
    page.mouse.click(224, 490)  # the only card
    page.wait_for_timeout(2500)
