#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/10 22:39:04.220771
Revised: 2026/12/07 16:22:45.244983

Rapid-tap smoke test: tapping between tabs faster than their screens load
must leave the app working.

Each tab starts background loads that update the page from worker threads.
On Android, those updates racing inside Flet's session froze the app (see
flet_thread_safety.py). The race depends on timing a fast desktop rarely
hits, so tests/test_flet_thread_safety.py pins the fix itself; this test
checks the whole app end to end. It drives the real Flet web renderer like
test_e2e_journey.py (pixel clicks on a fixed 1280x800 viewport), then proves
the app still responds by navigating again and reading the route from the URL.
"""

import pytest

from .conftest import TEST_PASSWORD, register_and_login

pytestmark = [pytest.mark.ui, pytest.mark.regression]

# Bottom navigation bar: five equal tabs across the 1280px viewport.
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


def test_rapid_tab_switching_keeps_the_app_responsive(page, live_web, live_backend, api_client):
    username = register_and_login(api_client, live_backend)

    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(1500)

    _fill(page, 639, 423, username)
    _fill(page, 639, 481, TEST_PASSWORD)
    page.mouse.click(639, 559)  # Log in
    _wait_for_route(page, "/welcome", timeout=30000)
    page.wait_for_timeout(1000)  # Flutter ignores taps while the screen animates in
    page.mouse.click(52, 628)  # "Skip" the first-run welcome tour
    _wait_for_route(page, "/home")

    # Tap through every tab, over and over, far faster than any of them loads.
    order = list(TABS.values())
    for i in range(60):
        page.mouse.click(order[i % len(order)], NAV_Y)
        page.wait_for_timeout(40)

    page.wait_for_timeout(3000)  # let the abandoned loads finish and update their screens

    for route in ("/stats", "/library", "/profile"):
        page.wait_for_timeout(1000)  # Flutter ignores taps while the previous screen animates in
        page.mouse.click(TABS[route], NAV_Y)
        _wait_for_route(page, route)
