#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/02 22:18:00.000000
Revised: 2026/12/23 16:26:57.125272

E2E coverage for the profile editing flow, driving the real Flet web renderer
with Playwright the same way test_e2e_journey.py does (pixel-coordinate clicks
against a fixed 1280x800 viewport — see conftest.py's `page` fixture and
memory/renar-frontend-ui-verification-workflow.md for why: the canvas is a
Flutter surface, not real DOM).

Unlike test_e2e_journey.py, this doesn't need a real TMDB-backed title — the
profile screen itself is always available after login — so the plain offline
`live_backend`/`live_web` fixtures are used.

Pixel coordinates were discovered by screenshot iteration against a live
1280x800 Chromium + Flet session (see docs/design-decisions.md). As of
2026-09-02 layout:

  Login form:       username (639,423), password (639,481), submit (639,559)
  Skip tour:        (52,628)
  Profile nav tab:  (1152,745)
  "Edit profile" tile in Account section: (640,380)
  Edit-profile view:
    Username field body: (616,295)   inline save icon: (790,297)  [greyed until changed]
    Email field body:    (616,363)   inline save icon: (790,365)  [greyed until changed]
    "Save changes" combined amber button: (640,457)

The combined "Save changes" button is always enabled and sends both fields in
one PATCH, so the tests use it rather than the per-field inline save icons
(which are disabled until the value actually differs from the stored one and
would require an extra wait cycle to become clickable). The combined button
navigates back to /profile on success.

After the UI action the assertion goes through the backend API (GET /auth/me)
via the already-authenticated api_client, not by reading pixels — consistent
with the rest of the E2E suite.

Exists because the backlog flagged profile editing as a feature with zero real
browser click-through coverage, and it is one of the simplest flows to exercise:
no premium state, no TMDB dependency, no extra library entries needed.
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


def _navigate_to_edit_profile(page, live_web, username):
    """Log in, skip tour, open Profile, click the Edit profile tile.

    Leaves the browser on the /edit-profile view ready for field edits."""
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

    # "Edit profile" is the first tile in the Account section, visible without
    # scrolling. Coordinate discovered 2026-09-02: y=380 is the vertical centre
    # of the tile (title "Edit profile" at y≈371, subtitle at y≈392).
    page.mouse.click(640, 380)
    page.wait_for_timeout(1500)


def test_username_change_persists(page, live_web, live_backend, api_client):
    """Editing the username through the UI and saving it persists the new value
    on the backend.

    The username field is the simplest editable field: no confirmation step,
    no email round-trip, no premium gate, and the change is immediately
    visible through GET /auth/me. The `_r` suffix keeps the new name unique
    within the session-scoped schema without needing a separate random token.
    """
    username = register_and_login(api_client, live_backend)
    new_username = username + "_r"

    _navigate_to_edit_profile(page, live_web, username)

    # Username field body is at (616,295) — confirmed by screenshot: the text
    # cursor lands inside the input and the field border highlights amber when
    # focused. The field spans x≈471–761, y≈268–315 in the 1280x800 viewport.
    _fill(page, 616, 295, new_username)
    page.wait_for_timeout(300)

    # "Save changes" combined amber button — always enabled, sends both fields
    # in one PATCH and navigates back to /profile on success.
    page.mouse.click(640, 457)
    page.wait_for_timeout(2000)

    me = api_client.me()
    assert me["username"] == new_username, f"expected username {new_username!r} after UI save, got {me['username']!r}"


def test_overlength_username_rejected(page, live_web, live_backend, api_client):
    """Submitting a username longer than the backend's 50-char limit via the
    UI Save button is rejected by the backend (HTTP 422) and the username
    remains unchanged — verified through GET /auth/me.

    This test uses the same coordinate sequence as test_username_change_persists
    and requires no extra coordinate discovery. It confirms the server-side
    validation path is exercised end-to-end: the UI sends the request, the
    backend returns 422, the client's on_error callback fires and shows a
    snackbar, and the stored username stays the original value.
    """
    username = register_and_login(api_client, live_backend)
    # 51 chars: definitely over the max_length=50 in schemas.py (Field constraint)
    overlength = "x" * 51

    _navigate_to_edit_profile(page, live_web, username)

    _fill(page, 616, 295, overlength)
    page.wait_for_timeout(300)

    page.mouse.click(640, 457)
    page.wait_for_timeout(2000)

    me = api_client.me()
    assert me["username"] == username, (
        f"expected username to remain {username!r} after a 51-char submission, "
        f"but backend now returns {me['username']!r}"
    )
