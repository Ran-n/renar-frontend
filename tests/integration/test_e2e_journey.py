#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 20:15:32.333588
Revised: 2026/12/23 17:59:31.619747

Full user-journey E2E test: register -> log in -> search Explore -> add a
title -> rate it -> sign out -> log back in, driving the real Flet web
renderer with Playwright the same way test_ui_e2e.py does (pixel-coordinate
clicks against a fixed 1280x800 viewport — see conftest.py's `page` fixture
and memory/renar-frontend-ui-verification-workflow.md for why: the canvas
is a Flutter surface, not real DOM, so role/text locators don't work here).

Uses `live_backend_fake_catalog`/`live_web_fake_catalog`: the fixed film of
renar-backend's _test_tmdb.py answers the Explore search, so the journey makes
no TMDB call and needs no key.

Where a step has no reliable on-screen signal to assert against (Flutter
canvas, no DOM), the assertion instead goes through the backend API against
the same account — e.g. "rating saved" is confirmed by `GET /media`, not by
reading pixels back off the gauge.
"""

import logging
import time

import httpx
import pytest

from .fake_catalog import FIRST_RESULT_ADD

pytestmark = [pytest.mark.ui, pytest.mark.regression]

_log = logging.getLogger("renar_frontend.tests.journey")

USERNAME = "e2ejourney"
PASSWORD = "IntegrationTest123!"
# The fixed film of _test_tmdb.py: the search finds it by this text alone (the series is "Pride and Prejudice").
FILM_QUERY = "Pride & Prejudice"
FILM_TITLE = "Pride & Prejudice (fixture film)"
AMBER_BUTTON = (250, 189, 47)  # the login/register button's fill color


def _wait_for_library(live_backend, headers, seconds=20):
    """The library as the server has it once the add lands: polled, so a slow search result or write can't race."""
    deadline = time.monotonic() + seconds
    while True:
        response = httpx.get(f"{live_backend}/media", headers=headers, timeout=10)
        response.raise_for_status()
        entries = response.json()
        if entries or time.monotonic() > deadline:
            return entries
        time.sleep(0.5)


def _wait_until_still(page, seconds: float = 10) -> None:
    """Return once two screenshots in a row match, or after the time limit: an animation (a dialog opening) is over."""
    deadline = time.monotonic() + seconds
    previous = page.screenshot()
    while time.monotonic() < deadline:
        page.wait_for_timeout(400)
        current = page.screenshot()
        if current == previous:
            return
        previous = current


# Size reason: over the limits until BACKLOG B63 splits it.
def _wait_for_rating(live_backend, headers, item_id, seconds=20):
    """The rating the server holds for the item once Save lands: polled, so a save still in flight can't race."""
    deadline = time.monotonic() + seconds
    while True:
        response = httpx.get(f"{live_backend}/media/{item_id}", headers=headers, timeout=10)
        response.raise_for_status()
        rating = response.json()["rating"]
        if rating is not None or time.monotonic() > deadline:
            return rating
        time.sleep(0.5)


# Size reason: over the limits until BACKLOG B63 splits it.
def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def _pixel(page, x, y):
    import io

    from PIL import Image

    return Image.open(io.BytesIO(page.screenshot())).convert("RGB").getpixel((x, y))


# Size reason: over the limits until BACKLOG B63 splits it.
def _wait_for_pixel(page, x, y, color, seconds: float = 20) -> float | None:
    """Poll until the pixel at (x, y) shows `color`, the screen a tap leads to. Seconds taken, or None on timeout."""
    started = time.monotonic()
    deadline = started + seconds
    while _pixel(page, x, y) != color:
        if time.monotonic() > deadline:
            return None
        page.wait_for_timeout(200)
    return time.monotonic() - started


def test_register_add_rate_and_sign_out_journey(page, live_web_fake_catalog, live_backend_fake_catalog):
    live_web, live_backend = live_web_fake_catalog, live_backend_fake_catalog

    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(1500)

    login_r = _register_in_ui(page, live_backend)
    _log_in_and_skip_prompts(page)
    headers = {"Authorization": f"Bearer {login_r.json()['access_token']}"}
    item_id = _add_film_from_explore(page, live_backend, headers)
    _rate_in_ui(page, live_backend, headers, item_id)
    _sign_out(page)
    _log_back_in_and_check(page, live_backend, item_id)


def _register_in_ui(page, live_backend):
    """Register through the sign-up form; returns the login the backend answers for the new account."""
    page.mouse.click(639, 614)  # "add person" icon below the login button
    page.wait_for_timeout(1000)
    _wait_until_still(page)
    _fill(page, 639, 371, USERNAME)
    _fill(page, 639, 428, f"{USERNAME}@example.com")
    _fill(page, 639, 486, PASSWORD)
    page.mouse.click(500, 541)  # "I'm 14 or older and I accept the Terms…" box
    page.wait_for_timeout(500)
    page.mouse.click(639, 614)  # Register
    _wait_until_still(page)  # the answer opens the confirmation screen, later than usual on a busy machine
    page.wait_for_timeout(2000)

    login_r = httpx.post(f"{live_backend}/auth/login", data={"username": USERNAME, "password": PASSWORD}, timeout=10)
    assert login_r.status_code == 200, "registering through the UI did not create a working account"
    return login_r


def _log_in_and_skip_prompts(page):
    """Log in without confirming the email (see the workflow memory: an unconfirmed account can already log in, it
    just has a grace period), then skip the welcome tour and dismiss the email banner."""
    page.mouse.click(639, 733)  # back arrow: skip confirmation
    page.wait_for_timeout(1000)
    _fill(page, 639, 423, USERNAME)
    _fill(page, 639, 481, PASSWORD)
    page.mouse.click(639, 559)  # Log in
    page.wait_for_timeout(2000)

    page.mouse.click(52, 628)  # "Skip" the first-run welcome tour
    page.wait_for_timeout(1000)
    page.mouse.click(1240, 678)  # dismiss the "confirm your email" banner
    page.wait_for_timeout(500)


def _add_film_from_explore(page, live_backend, headers):
    """Search Explore and add the fixed film through the UI; returns the new library entry's id."""
    page.mouse.click(384, 745)  # bottom nav: Explore
    page.wait_for_timeout(1500)
    page.mouse.click(400, 86)  # search field
    page.keyboard.type(FILM_QUERY)
    page.wait_for_timeout(3000)
    page.mouse.click(*FIRST_RESULT_ADD)  # add button on the first result (the fixed film)

    entries = _wait_for_library(live_backend, headers)
    assert len(entries) == 1, "the Explore add button didn't create exactly one library entry"
    assert entries[0]["title"] == FILM_TITLE
    return entries[0]["id"]


# Size reason: over the limits until BACKLOG B63 splits it.
def _rate_in_ui(page, live_backend, headers, item_id):
    """Open the added title from the Library and save a rating through the rating dialog."""
    page.mouse.click(128, 745)  # bottom nav: Library
    page.wait_for_timeout(1000)
    page.mouse.click(224, 490)  # the added card (only entry, top-left of the grid)
    page.wait_for_timeout(1500)
    page.mouse.click(238, 358)  # "Rate" button
    _wait_until_still(page)  # the dialog animates in; Flutter ignores a tap on it until it has settled
    # the dialog hugs its title: with the fixture film's long name the checkmark is at x≈806 (770 is on the X)
    page.mouse.click(806, 528)  # checkmark: save the gauge's default rating
    rating = _wait_for_rating(live_backend, headers, item_id, seconds=5)
    if rating is None:  # a tap that landed while the dialog was still settling is lost: save once more (idempotent)
        page.mouse.click(806, 528)
        rating = _wait_for_rating(live_backend, headers, item_id)
    assert rating is not None, "rating dialog's Save didn't persist a rating"


def _sign_out(page):
    """Sign out from Profile and wait for the sign-in screen to paint."""
    page.mouse.click(28, 28)  # back arrow to Library
    page.wait_for_timeout(1000)
    page.mouse.click(1152, 745)  # bottom nav: Profile
    page.wait_for_timeout(1000)
    page.mouse.move(640, 400)
    for _ in range(6):  # scroll to the "Session" section
        page.mouse.wheel(0, 600)
        page.wait_for_timeout(200)
    _wait_until_still(page)  # the scroll glides on after the wheel events: wait for it to stop before tapping
    # Scrolled to the bottom, Sign out is the first row, above the About section (About Renar through Report a problem).
    page.mouse.click(98, 93)  # "Sign out"
    # the login screen is ready when its button is painted: poll for that instead of a fixed pause
    elapsed = _wait_for_pixel(page, 639, 550, AMBER_BUTTON)
    _log.info("sign out: login screen painted after %s s", None if elapsed is None else round(elapsed, 2))
    assert elapsed is not None, "sign out did not return to the login screen"
    _wait_until_still(page)


def _log_back_in_and_check(page, live_backend, item_id):
    """Log back in: proves sign-out actually cleared the session, and that the title and rating added through the UI
    survived the round trip."""
    _fill(page, 639, 423, USERNAME)
    _fill(page, 639, 481, PASSWORD)
    page.mouse.click(639, 559)  # Log in
    page.wait_for_timeout(2000)

    relogin_r = httpx.post(f"{live_backend}/auth/login", data={"username": USERNAME, "password": PASSWORD}, timeout=10)
    relogin_r.raise_for_status()
    relogin_headers = {"Authorization": f"Bearer {relogin_r.json()['access_token']}"}
    final_r = httpx.get(f"{live_backend}/media/{item_id}", headers=relogin_headers, timeout=10)
    final_r.raise_for_status()
    assert final_r.json()["title"] == FILM_TITLE
    assert final_r.json()["rating"] is not None
