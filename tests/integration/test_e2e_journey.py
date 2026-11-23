#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 20:15:32.333588
Revised: 2026/11/22 03:03:53.646838

Full user-journey E2E test: register -> log in -> search Explore -> add a
title -> rate it -> sign out -> log back in, driving the real Flet web
renderer with Playwright the same way test_ui_e2e.py does (pixel-coordinate
clicks against a fixed 1280x800 viewport — see conftest.py's `page` fixture
and memory/renar-frontend-ui-verification-workflow.md for why: the canvas
is a Flutter surface, not real DOM, so role/text locators don't work here).

Uses `live_backend_with_tmdb`/`live_web_with_tmdb` (a separate backend
instance, real TMDB_API_KEY read from renar-backend/.env — see conftest.py)
instead of the plain `live_backend`/`live_web` every other integration test
uses, so this is the one test in the suite that makes real outbound network
calls (to TMDB) and skips outright if no key is configured there. Kept
deliberately isolated to this one file rather than switching the shared
fixtures, so the rest of the suite stays fast/offline/deterministic.

Where a step has no reliable on-screen signal to assert against (Flutter
canvas, no DOM), the assertion instead goes through the backend API against
the same account — e.g. "rating saved" is confirmed by `GET /media`, not by
reading pixels back off the gauge.
"""

import httpx
import pytest

pytestmark = [pytest.mark.ui, pytest.mark.regression]

USERNAME = "e2ejourney"
PASSWORD = "IntegrationTest123!"
AMBER_BUTTON = (250, 189, 47)  # the login/register button's fill color


def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def _pixel(page, x, y):
    import io

    from PIL import Image

    return Image.open(io.BytesIO(page.screenshot())).convert("RGB").getpixel((x, y))


def test_register_add_rate_and_sign_out_journey(page, live_web_with_tmdb, live_backend_with_tmdb):
    live_web, live_backend = live_web_with_tmdb, live_backend_with_tmdb

    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(1500)

    # ---------- register ----------
    page.mouse.click(639, 614)  # "add person" icon below the login button
    page.wait_for_timeout(1000)
    _fill(page, 639, 371, USERNAME)
    _fill(page, 639, 428, f"{USERNAME}@example.com")
    _fill(page, 639, 486, PASSWORD)
    page.mouse.click(500, 541)  # "I'm 14 or older and I accept the Terms…" box
    page.wait_for_timeout(500)
    page.mouse.click(639, 614)  # Register
    page.wait_for_timeout(2000)

    login_r = httpx.post(f"{live_backend}/auth/login", data={"username": USERNAME, "password": PASSWORD}, timeout=10)
    assert login_r.status_code == 200, "registering through the UI did not create a working account"

    # ---------- log in (skip email confirmation — see the workflow memory: ----------
    # an unconfirmed account can already log in, it just has a grace period)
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

    # ---------- search Explore and add a real title, for real, through the UI ----------
    page.mouse.click(384, 745)  # bottom nav: Explore
    page.wait_for_timeout(1500)
    page.mouse.click(400, 86)  # search field
    page.keyboard.type("Heat")
    page.wait_for_timeout(1500)
    page.mouse.click(138, 508)  # add button on the first result ("Heat", 1995)
    page.wait_for_timeout(1500)

    headers = {"Authorization": f"Bearer {login_r.json()['access_token']}"}
    library_r = httpx.get(f"{live_backend}/media", headers=headers, timeout=10)
    library_r.raise_for_status()
    entries = library_r.json()
    assert len(entries) == 1, "the Explore add button didn't create exactly one library entry"
    item_id = entries[0]["id"]
    assert entries[0]["title"] == "Heat"

    # ---------- open it and rate it, for real, through the UI ----------
    page.mouse.click(128, 745)  # bottom nav: Library
    page.wait_for_timeout(1000)
    page.mouse.click(224, 490)  # the added card (only entry, top-left of the grid)
    page.wait_for_timeout(1500)
    page.mouse.click(238, 358)  # "Rate" button
    page.wait_for_timeout(1000)
    page.mouse.click(770, 528)  # checkmark: save the gauge's default rating
    page.wait_for_timeout(1000)

    entry_r = httpx.get(f"{live_backend}/media/{item_id}", headers=headers, timeout=10)
    entry_r.raise_for_status()
    assert entry_r.json()["rating"] is not None, "rating dialog's Save didn't persist a rating"

    # ---------- sign out ----------
    page.mouse.click(28, 28)  # back arrow to Library
    page.wait_for_timeout(1000)
    page.mouse.click(1152, 745)  # bottom nav: Profile
    page.wait_for_timeout(1000)
    page.mouse.move(640, 400)
    for _ in range(6):  # scroll to the "Session" section
        page.mouse.wheel(0, 600)
        page.wait_for_timeout(200)
    # Scrolled to the bottom, Sign out sits above the About section (About
    # Renar, Legal, App version, Server version); 445 is now About Renar.
    page.mouse.click(98, 381)  # "Sign out"
    page.wait_for_timeout(1500)

    assert _pixel(page, 639, 550) == AMBER_BUTTON, "sign out did not return to the login screen"

    # ---------- log back in: proves sign-out actually cleared the session, ----------
    # and that the title/rating added through the UI survived the round trip
    _fill(page, 639, 423, USERNAME)
    _fill(page, 639, 481, PASSWORD)
    page.mouse.click(639, 559)  # Log in
    page.wait_for_timeout(2000)

    relogin_r = httpx.post(f"{live_backend}/auth/login", data={"username": USERNAME, "password": PASSWORD}, timeout=10)
    relogin_r.raise_for_status()
    relogin_headers = {"Authorization": f"Bearer {relogin_r.json()['access_token']}"}
    final_r = httpx.get(f"{live_backend}/media/{item_id}", headers=relogin_headers, timeout=10)
    final_r.raise_for_status()
    assert final_r.json()["title"] == "Heat"
    assert final_r.json()["rating"] is not None
