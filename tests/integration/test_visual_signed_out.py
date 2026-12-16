#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 16:55:42.153251
Revised: 2026/12/11 16:55:42.153251

Visual baselines of the signed-out screens and of the first-login welcome tour: sign-in (sign_in_{dark,light}),
sign-up (sign_up_{dark,light}) and the tour's first step (welcome_{dark,light}). These screens follow the OS colour
scheme, so each look is its own browser context with `color_scheme` set, not a theme pick.
"""

import pytest

from .conftest import TEST_PASSWORD, register_and_login
from .visual_baseline import compare_to_baseline, settled_png

pytestmark = [pytest.mark.ui, pytest.mark.visual]


@pytest.fixture(params=["dark", "light"])
def scheme_page(request, browser):
    """A 1280x800 page whose OS colour scheme is the test's look."""
    context = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme=request.param)
    page = context.new_page()
    yield request.param, page
    context.close()


def _open(page, url: str, settle_ms: int = 1500) -> None:
    page.goto(url)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(settle_ms)


def test_sign_in_matches_baseline(scheme_page, live_web):
    """The sign-in screen before any input: logo, name, the two fields and the log-in button."""
    scheme, page = scheme_page
    _open(page, live_web)
    compare_to_baseline(f"sign_in_{scheme}", settled_png(page))


def test_sign_up_matches_baseline(scheme_page, live_web):
    """The create-account screen before any input, opened from the add-person icon under Log in (a cold load of
    the /register URL shows the sign-in screen first)."""
    scheme, page = scheme_page
    _open(page, live_web)
    page.mouse.click(640, 612)  # create account
    page.wait_for_timeout(2500)
    compare_to_baseline(f"sign_up_{scheme}", settled_png(page))


def test_welcome_tour_matches_baseline(scheme_page, live_web, live_backend, api_client):
    """The first-login welcome tour's first step: the account has not seen it, so the first sign-in lands on it.
    Before a theme is picked, the tour follows the OS scheme."""
    scheme, page = scheme_page
    username = register_and_login(api_client, live_backend)
    _open(page, live_web)
    for x, y, text in ((639, 423, username), (639, 481, TEST_PASSWORD)):
        page.mouse.click(x, y)
        page.keyboard.press("Control+A")
        page.keyboard.press("Delete")
        page.keyboard.type(text)
    page.mouse.click(639, 559)  # Log in
    page.wait_for_timeout(3000)
    compare_to_baseline(f"welcome_{scheme}", settled_png(page))
