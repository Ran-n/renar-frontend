#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/05 16:45:15.694432
Revised: 2026/12/23 16:26:56.901487

E2E coverage for the language switcher (Profile > Language dialog), driving
the real Flet web renderer with Playwright the same way test_e2e_journey.py
does (pixel-coordinate clicks against a fixed 1280x800 viewport — see
conftest.py's `page` fixture and
memory/renar-frontend-ui-verification-workflow.md for why: the canvas is a
Flutter surface, not real DOM, so role/text locators don't work here).

Unlike test_e2e_journey.py, this doesn't need TMDB — the plain offline
`live_backend`/`live_web` fixtures are used.

`profile_view.py`'s `open_language_dialog`'s `choose(code)` persists the
pick with `api.update_profile(ProfileUpdate(language=code))` and then rebuilds the whole
view stack in the new language — a UI-visible effect (the page text
actually re-renders in the new language) with no reliable DOM/pixel way to
read the *text itself* back (Flutter canvas, no text nodes to inspect), so
the assertion goes through the backend API (GET /auth/me) instead, same
pattern as test_e2e_premium.py's color pickers.

Pixel coordinates discovered by screenshot iteration against a live 1280x800
Chromium + Flet session (2026-09-05). Coordinate map:

  Login form:            username (639,423), password (639,481), submit (639,559)
  Skip tour:              (52,628)
  Bottom nav Profile:     (1152,745)
  Profile scroll (mouse over (640,400), wheel(0,150) x7) reveals:
    Language tile:        (640,640) — subtitle shows the current language's native name
                          (re-measured 2026-11-14: the "Library page size" and "My rating
                          on share cards" rows above it moved it down by 128px)
                          re-measured 2026-11-15: one more wheel step and y=576, after
                          the "Blocked users" tile above moved it down another 48px
                          re-measured 2026-12-16: y=640, the Account section's new
                          "Security" tile (authenticator) moved it down 64px
  Language dialog rows (x≈600 for any of them):
    English:  y=326   Galego: y=372   Português: y=418   Español: y=464   Esperanto: y=510
"""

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


def test_picking_a_language_persists_to_backend(page, live_web, live_backend, api_client):  # noqa: PLR0915 until BACKLOG B63 splits it
    """Picking "Español" in the Language dialog saves it as the account's
    language on the backend.

    Assertion: GET /auth/me's `language` field flips from the default ("en"
    or null) to "es" after the click.
    """
    username = register_and_login(api_client, live_backend)
    before = api_client.me()
    assert before.get("language") in (None, "en")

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
    # 7 wheels and y=576 (was 6 and 678): the Social section above gained the
    # Blocked users tile (48px), which pushed the Language tile under the
    # navigation bar at the old scroll position
    for _ in range(7):
        page.mouse.wheel(0, 150)
        page.wait_for_timeout(150)
    # 1500 ms, not 500: a tap while the wheel scroll is still settling only
    # stops the scroll (Flet 1.1), so the Language dialog never opened
    page.wait_for_timeout(1500)

    page.mouse.click(640, 640)  # Language tile (below the Security tile since 2026-12)
    page.wait_for_timeout(1000)

    page.mouse.click(600, 464)  # Español row
    page.wait_for_timeout(2000)  # backend PATCH + view-stack rebuild in the new language

    after = api_client.me()
    assert after.get("language") == "es", f"expected language='es' after picking Español, got {after.get('language')!r}"
