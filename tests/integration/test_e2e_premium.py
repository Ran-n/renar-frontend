#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/05 16:29:25.040562
Revised: 2026/12/23 16:26:56.946952

E2E coverage for the Premium page's edit actions (ring/username color
pickers, verification request), driving the real Flet web renderer with
Playwright the same way test_e2e_journey.py does (pixel-coordinate clicks
against a fixed 1280x800 viewport — see conftest.py's `page` fixture and
memory/renar-frontend-ui-verification-workflow.md for why: the canvas is a
Flutter surface, not real DOM, so role/text locators don't work here).

Unlike test_e2e_journey.py, this doesn't need TMDB — the plain offline
`live_backend`/`live_web` fixtures are used. No payment processor is wired
up yet (Paddle integration is still backlog — see BACKLOG.md's
Monetization section), so premium status is seeded through a new test-only
endpoint, `POST /_itest/set_premium/{username}` (renar-backend's
_test_server.py), the same shortcut `_itest/confirm_email` takes for email
confirmation.

Pixel coordinates discovered by screenshot iteration against a live 1280x800
Chromium + Flet session (2026-09-05). Coordinate map:

  Login form:            username (639,423), password (639,481), submit (639,559)
  Skip tour:              (52,628)
  Bottom nav Profile:     (1152,745)
  Profile scroll (mouse over (640,400), wheel(0,150) x3) reveals:
    Premium tile:         (640,393) — "Active until <date>" subtitle confirms premium is active
                          (72px lower since the Account section gained the "Security" tile, 2026-12-16)
  Premium page (no further scroll needed, fits in one screen):
    Ring color swatches:   y=369, x=46 (none/clear) then 86,126,166,206,246,286,326,366,406,446,486,526
                            (amber),566(black),606(white),646(grey)
    Username color swatches: same x positions, y=436
    Request verification button: (124,685)

Colors & verification aren't reflected anywhere else pixel-observable on
this page in an unambiguous way (the live preview re-renders the same
swatch colors), so these assertions go through the backend API (GET
/auth/me) after the click, consistent with the rest of the E2E suite for
writes with no reliable on-screen signal.
"""

import httpx
import pytest

from .conftest import TEST_PASSWORD, register_and_login
from .visual_support import scroll_past_badges

pytestmark = [pytest.mark.ui, pytest.mark.regression]


# Size reason: over the limits until BACKLOG B63 splits it.
def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


# Size reason: over the limits until BACKLOG B63 splits it.
def _login_and_open_premium(page, live_web, live_backend, username):
    r = httpx.post(f"{live_backend}/_itest/set_premium/{username}", timeout=5)
    r.raise_for_status()
    assert r.json()["ok"] is True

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

    page.mouse.click(1152, 745)  # bottom nav: Profile
    page.wait_for_timeout(1500)
    scroll_past_badges(page)

    page.mouse.move(640, 400)
    for _ in range(3):
        page.mouse.wheel(0, 150)
        page.wait_for_timeout(150)
    page.wait_for_timeout(500)

    page.mouse.click(640, 393)  # Premium tile
    page.wait_for_timeout(2000)


def test_picking_ring_and_username_colors_persists(page, live_web, live_backend, api_client):
    """Picking a ring color and a username color swatch saves both on the
    backend.

    Assertion: GET /auth/me returns non-null `ring_color`/`name_color` after
    the clicks (both start null on a fresh account — asserted first so the
    change is real, not a false positive from a pre-set default).
    """
    username = register_and_login(api_client, live_backend)
    before = api_client.me()
    assert before.get("ring_color") is None
    assert before.get("name_color") is None

    _login_and_open_premium(page, live_web, live_backend, username)

    page.mouse.click(526, 369)  # amber ring-color swatch
    page.wait_for_timeout(1500)  # backend PATCH + reload
    page.mouse.click(526, 436)  # amber username-color swatch
    page.wait_for_timeout(1500)

    after = api_client.me()
    assert after.get("ring_color") is not None, "expected ring_color to be set after picking a swatch"
    assert after.get("name_color") is not None, "expected name_color to be set after picking a swatch"


def test_request_verification_sets_pending_flag(page, live_web, live_backend, api_client):
    """Clicking "Request verification" flags the account as pending review.

    Assertion: GET /auth/me's `verification_requested` flips False -> True.
    """
    username = register_and_login(api_client, live_backend)
    before = api_client.me()
    assert before.get("verification_requested") is False

    _login_and_open_premium(page, live_web, live_backend, username)

    page.mouse.click(124, 685)  # Request verification
    page.wait_for_timeout(1500)  # backend POST + reload

    after = api_client.me()
    assert after.get("verification_requested") is True, "expected verification_requested to flip true after the click"
