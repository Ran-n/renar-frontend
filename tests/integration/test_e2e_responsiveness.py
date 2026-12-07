#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/15 17:09:18.357234
Revised: 2026/12/07 16:22:45.335979

Responsiveness budget: using the app with a large library must never hold its
UI loop for long.

Everything the app draws and every tap it handles goes through one event loop
(see ui_responsiveness.py). Before 0.23.2 a library of 150 titles made each
scroll event, tap and background refresh re-diff every tile on the screen
there: scrolling the Library held the loop for up to a second at a time on a
desktop, several times that on a phone, which is the "app can't keep up"
freeze. The app's watchdog writes each such hold to the file conftest.py
passes it, and this test walks the busiest paths and fails on any hold over
the budget, so whatever brings one back is caught here by name.

It drives the real Flet web renderer like test_e2e_journey.py (pixel clicks
on a fixed 1280x800 viewport).
"""

import uuid

import pytest

from .conftest import TEST_PASSWORD, register_and_login, ui_stalls

pytestmark = [pytest.mark.ui, pytest.mark.regression]

# Longest single hold of the UI loop allowed on the machine running the tests.
# The paths below peak around 100 ms on a desktop once fixed, and reached 950
# to 1230 ms before; a phone is several times slower than either.
BUDGET_MS = 400

LIBRARY_SIZE = 120

NAV_Y = 745
TABS = {"/library": 128, "/explore": 384, "/upcoming": 640, "/stats": 896, "/profile": 1152}


# Size reason: over the limits until BACKLOG B63 splits it.
def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def _wait_for_route(page, route, timeout=10000):
    page.wait_for_function("r => location.pathname === r", arg=route, timeout=timeout)


def _seed_library(api_client) -> None:
    tag = uuid.uuid4().hex[:6]
    for i in range(LIBRARY_SIZE):
        is_show = i % 2 == 0
        api_client.create_media({
            "media_type": "tv_show" if is_show else "film",
            "title": f"Responsive {tag} {i:03d}",
            "status": "watching" if is_show else "completed",
            "runtime_minutes": 45,
            "genres": ["Drama"],
            **({"total_episodes": 24} if is_show else {"rating": 8}),
        })


def test_the_page_is_drawn_without_skwasm(page, live_web):
    """skwasm (Flet's own pick in Chrome) now and then locks the page up for
    good while laying out text: FreeType used from two threads at once."""
    scripts = []
    page.on("request", lambda request: scripts.append(request.url))
    page.goto(live_web)
    page.wait_for_function("document.title === 'Renar'", timeout=30000)
    assert any("canvaskit.js" in url for url in scripts)
    assert not any("skwasm" in url for url in scripts)


def test_large_library_never_holds_the_ui_loop(page, live_web, live_backend, api_client):
    username = register_and_login(api_client, live_backend)
    _seed_library(api_client)

    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(1500)

    _sign_in_to_home(page, username)
    # Starting up is not what this test is about: a cold process loads Flet
    # and the first screens under the splash. The budget starts once the app
    # is up and has had the moment it takes to load the other screens' code
    # in the background (main.py's prewarm_views), so a first visit to a tab
    # that still pauses the app counts against it.
    page.wait_for_timeout(8000)
    before = len(ui_stalls(live_web))

    _visit_every_tab(page)
    _scroll_library(page)
    _open_title_and_back(page)
    _switch_tabs_quickly(page)

    # still answering
    page.mouse.click(TABS["/stats"], NAV_Y)
    _wait_for_route(page, "/stats")

    stalls = ui_stalls(live_web)[before:]
    over = [s for s in stalls if s["ms"] > BUDGET_MS and not s.get("startup")]
    assert not over, "UI loop held past the budget:\n" + "\n".join(
        f"  {s['ms']} ms in {' > '.join(s['stack'][-6:])}" for s in sorted(over, key=lambda s: -s["ms"])
    )


def _sign_in_to_home(page, username):
    """Log in and skip the welcome tour, landing on Home."""
    _fill(page, 639, 423, username)
    _fill(page, 639, 481, TEST_PASSWORD)
    page.mouse.click(639, 559)  # Log in
    _wait_for_route(page, "/welcome", timeout=30000)
    page.wait_for_timeout(1000)  # Flutter ignores taps while the screen animates in
    page.mouse.click(52, 628)  # "Skip" the first-run welcome tour
    _wait_for_route(page, "/home")


def _visit_every_tab(page):
    """Every tab once, at a human pace: first visits, each with its own loads."""
    for route, x in TABS.items():
        page.mouse.click(x, NAV_Y)
        _wait_for_route(page, route)
        page.wait_for_timeout(2000)


def _scroll_library(page):
    """Scroll the whole library: every page of tiles is built and sent, and each scroll event used to re-diff all the
    tiles already on screen."""
    page.mouse.click(TABS["/library"], NAV_Y)
    _wait_for_route(page, "/library")
    page.wait_for_timeout(2500)
    page.mouse.move(640, 450)
    for _ in range(40):
        page.mouse.wheel(0, 700)
        page.wait_for_timeout(150)
    page.wait_for_timeout(1500)
    for _ in range(40):
        page.mouse.wheel(0, -1200)
        page.wait_for_timeout(50)
    page.wait_for_timeout(1000)


def _open_title_and_back(page):
    """Open a title over the fully loaded library and come back: the library stays in the navigation stack, where it
    used to slow every update down."""
    page.mouse.click(224, 490)  # top-left card
    _wait_for_route(page, "/title")
    page.wait_for_timeout(2500)
    page.mouse.move(640, 450)
    for _ in range(8):
        page.mouse.wheel(0, 400)
        page.wait_for_timeout(150)
    page.mouse.click(28, 28)  # back
    _wait_for_route(page, "/library")
    page.wait_for_timeout(2500)


def _switch_tabs_quickly(page):
    """Tab switching faster than any screen loads."""
    order = list(TABS.values())
    for i in range(30):
        page.mouse.click(order[i % len(order)], NAV_Y)
        page.wait_for_timeout(60)
    page.wait_for_timeout(3000)
