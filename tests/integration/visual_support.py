#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 16:55:41.820165
Revised: 2026/12/23 17:59:31.683001

Shared helpers of the signed-in and signed-out visual tests: the bottom-navigation and Profile pixel positions at the
fixed 1280x800 viewport, the sign-in, the light and Esperanto picks in the real dialogs, the premium account, and the
Site/Screen description of a signed-in screen (shot_screen). The baseline comparison lives in visual_baseline.py.
Not a test module.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

from .conftest import TEST_PASSWORD, register_and_login
from .visual_baseline import compare_to_baseline, settled_png

# Bottom-nav pixel coordinates at the fixed 1280x800 viewport.
# Five equal slots → slot centres at x = 128, 384, 640, 896, 1152; y = 745.
NAV_LIBRARY = (128, 745)
NAV_EXPLORE = (384, 745)
NAV_UPCOMING = (640, 745)
NAV_STATS = (896, 745)
NAV_PROFILE = (1152, 745)

# Profile after three wheel steps (the Appearance section is at the bottom): the Theme row, and the "Gruvbox light" row
# of the Theme dialog. A premium account only.
PROFILE_THEME_ROW = (640, 656)
THEME_GRUVBOX_LIGHT_ROW = (526, 287)
_EMPTY_SHELF_HEIGHT = 117  # Profile's badge shelf without badges, and the gap under it


def scroll_past_badges(page) -> None:
    """On a freshly opened Profile, scroll by the height of its empty badge shelf, so the rows below it are at the
    points the tests click. Waits for the screen to settle first: a shelf that comes in later, on a busy
    machine, would move the rows again."""
    page.mouse.move(640, 400)  # the Flutter canvas only takes wheel events over a target
    settled_png(page)
    page.mouse.wheel(0, _EMPTY_SHELF_HEIGHT)
    page.wait_for_timeout(800)


def fill(page, point: tuple, text: str) -> None:
    """Click a text field at `point`, clear it, and type `text`."""
    page.mouse.click(*point)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def login_and_skip_tour(page, live_web: str, username: str) -> None:
    """Navigate to `live_web`, log in as `username`, and dismiss the
    first-run welcome tour.  Assumes the account was pre-confirmed via the
    `_itest/confirm_email` endpoint (no email-confirmation banner will appear).
    """
    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(1500)
    fill(page, (639, 423), username)
    fill(page, (639, 481), TEST_PASSWORD)
    page.mouse.click(639, 559)  # Log in
    page.wait_for_timeout(2000)
    page.mouse.click(52, 628)  # Skip welcome tour
    page.wait_for_timeout(1000)


def open_profile_theme_row(page) -> None:
    """Profile, scrolled to its Appearance section (the Theme row is at PROFILE_THEME_ROW)."""
    page.mouse.click(*NAV_PROFILE)
    page.wait_for_timeout(1500)
    scroll_past_badges(page)
    page.mouse.move(640, 400)
    for _ in range(3):
        page.mouse.wheel(0, 150)
        page.wait_for_timeout(150)
    page.wait_for_timeout(500)


def use_light_theme(page) -> None:
    """Profile > Theme > "Gruvbox light", through the real dialog (the account must be premium)."""
    open_profile_theme_row(page)
    page.mouse.click(*PROFILE_THEME_ROW)
    settled_png(page)  # the dialog is in
    page.mouse.click(*THEME_GRUVBOX_LIGHT_ROW)
    page.wait_for_timeout(1000)
    settled_png(page)  # saved on the server, then painted


def switch_to_esperanto(page) -> None:
    """Profile > Language > "Esperanto", through the real dialog (coordinates as in test_e2e_language.py)."""
    page.mouse.click(*NAV_PROFILE)
    page.wait_for_timeout(1500)
    scroll_past_badges(page)
    page.mouse.move(640, 400)
    for _ in range(7):
        page.mouse.wheel(0, 150)
        page.wait_for_timeout(150)
    page.wait_for_timeout(500)
    page.mouse.click(640, 636)  # Language tile (after the seven wheel steps, below the Account and Premium rows)
    page.wait_for_timeout(1000)
    page.mouse.click(600, 510)  # "Esperanto" row
    page.wait_for_timeout(2000)


def scroll_profile_to_about(page) -> None:
    """Scroll Profile to its end, where the About section is."""
    page.mouse.move(640, 400)
    for _ in range(25):
        page.mouse.wheel(0, 400)
        page.wait_for_timeout(120)
    page.wait_for_timeout(800)


def premium_account(live_backend: str, username: str) -> None:
    """Make `username` premium (the test server's switch), so premium themes can be picked."""
    httpx.post(f"{live_backend}/_itest/set_premium/{username}", timeout=5).raise_for_status()


def make_tester(live_backend: str, username: str) -> None:
    """Make `username` a closed-test tester with premium for life."""
    httpx.post(f"{live_backend}/_itest/make_tester/{username}", timeout=5).raise_for_status()


def sign_in_for_look(page, live_web: str, username: str, *, look: str) -> None:
    """A premium account signed in with the welcome tour skipped, in `look` ("dark" or "light", the premium
    "Gruvbox light" theme picked in the real dialog). Leaves the page on Profile for the light look."""
    login_and_skip_tour(page, live_web, username)
    if look == "light":
        use_light_theme(page)


def open_route(page, live_web: str, route: str, *, wait_ms: int = 3500) -> None:
    """Open a signed-in screen by its route (the web build serves each route as a URL), then let it load. Screens
    that have no bottom-navigation point are reached this way; the session survives the reload."""
    page.goto(f"{live_web}{route}")
    page.wait_for_timeout(wait_ms)


@dataclass(frozen=True)
class Site:
    """Where a signed-in screen comes from: the web build, its backend, an API client on that backend, and the look."""

    web: str
    backend: str
    client: Any
    look: str


@dataclass(frozen=True)
class Screen:
    """One signed-in screen: its route, its baseline name (`<name>_<look>`), and an optional seeding step
    `seed(client, backend, username)` run before the account signs in, and the boxes to leave out."""

    route: str
    name: str
    seed: Callable | None = None
    ignore: tuple = ()  # boxes (left, top, right, bottom) whose text changes with the data, not compared


def shot_screen(page, site: Site, screen: Screen) -> None:
    """A fresh premium account, seeded as `screen` asks, signed in in `site.look`; compares the screen with its
    baseline."""
    username = register_and_login(site.client, site.backend)
    premium_account(site.backend, username)
    if screen.seed is not None:
        screen.seed(site.client, site.backend, username)
    sign_in_for_look(page, site.web, username, look=site.look)
    open_route(page, site.web, screen.route)
    compare_to_baseline(f"{screen.name}_{site.look}", settled_png(page), screen.ignore)
