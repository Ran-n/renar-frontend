#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/02 00:00:00.000000
Revised: 2026/12/23 16:26:56.536763

E2E coverage for account-management flows — password change and account
deletion — driving the real Flet web renderer with Playwright the same way
test_e2e_profile.py does (pixel-coordinate clicks against a fixed 1280x800
viewport; see conftest.py's `page` fixture and
memory/renar-frontend-ui-verification-workflow.md for why: the canvas is a
Flutter surface, not real DOM).

Both flows are reachable from the same Profile screen; account deletion goes
one level deeper via the Edit profile view. Each test creates its own
throwaway account so a failed-or-partial run leaves no side effects on any
other test's data.

Pixel coordinates discovered by screenshot iteration against a live 1280x800
Chromium + Flet session on 2026-09-02:

  Login form:       username (639,423), password (639,481), submit (639,559)
  Skip tour:        (52,628)
  Profile nav tab:  (1152,745)
  "Change password" tile in Account section: (640,436)
  Change-password dialog (AlertDialog, actions-row at bottom):
    "Current password" field:         (630,364)
    "New password (min 8 chars)" field: (630,421)
    ✓ save IconButton:                (781,491)
    X cancel IconButton:              (730,491)
  "Edit profile" tile in Account section: (640,380)
  "Delete account…" red TextButton at bottom of Edit-profile view: (640,612)
  Delete-account dialog (AlertDialog, actions-row at bottom):
    username confirm TextField:       (630,428)
    DELETE_FOREVER red IconButton:    (779,491)
    X cancel IconButton:              (730,491)

Account deletion model: DEFERRED (grace-period), NOT immediate hard-delete.
`DELETE /auth/me` sets `deletion_requested_at` on the user row; the account
stays fully usable until the backend's account_purge task removes it after
`SiteSettings.deletion_grace_days` (default 30). The session token remains
valid — the UI navigates back to /profile and shows a cancel-deletion banner.
Verification therefore asserts `GET /auth/me` returns a non-null
`deletion_requested_at`, NOT a 404 or a 401.
"""

import httpx
import pytest

from .conftest import TEST_PASSWORD, register_and_login
from .visual_support import scroll_past_badges

pytestmark = [pytest.mark.ui, pytest.mark.regression]

NEW_PASSWORD = "NewPass789!"


# Size reason: over the limits until BACKLOG B63 splits it.
def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def _navigate_to_profile(page, live_web, username):
    """Log in via UI, skip the welcome tour, and land on the Profile screen.

    Mirrors the same helper pattern used in test_e2e_profile.py — login
    coordinates, tour-skip coordinate and Profile nav tab position are
    identical to that file's _navigate_to_edit_profile(), just stopping one
    step earlier (no tile click here; callers choose what to click next)."""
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
    page.wait_for_timeout(2000)
    scroll_past_badges(page)


def test_password_change_takes_effect(page, live_web, live_backend, api_client):
    """Changing the password through the UI dialog causes the new password to
    work and the old one to be rejected — verified through the backend login
    endpoint rather than a second full UI round-trip, which would add fragile
    scroll-to-sign-out steps without testing anything the backend call doesn't.

    The flow exercises the complete client-side path: tile click → dialog
    open → fill current + new password fields → ✓ save → backend PATCH →
    token swap in api_client → dialog dismiss. The api_client.change_password
    method already stores the fresh token so the session stays valid after the
    change; the test then uses httpx directly to prove the credential change is
    durable at the backend level.
    """
    username = register_and_login(api_client, live_backend)

    _navigate_to_profile(page, live_web, username)

    # "Change password" is the second tile in the Account section, below
    # "Edit profile" (y=380). Tile center confirmed by screenshot: y=436.
    page.mouse.click(640, 436)
    page.wait_for_timeout(1500)  # wait for AlertDialog animation to settle

    # Fill both fields in the dialog.  Coordinates confirmed from screenshot:
    # "Current password" field at (630,364), "New password" at (630,421).
    _fill(page, 630, 364, TEST_PASSWORD)
    _fill(page, 630, 421, NEW_PASSWORD)
    page.wait_for_timeout(300)

    # ✓ save IconButton at (781,491) — bottom-right of the dialog actions row.
    page.mouse.click(781, 491)
    page.wait_for_timeout(2500)  # backend round-trip + dialog dismiss

    # New password must work.
    r_new = httpx.post(
        f"{live_backend}/auth/login",
        data={"username": username, "password": NEW_PASSWORD},
        timeout=10,
    )
    assert r_new.status_code == 200, f"login with new password after UI change failed: HTTP {r_new.status_code}"

    # Old password must now be rejected.
    r_old = httpx.post(
        f"{live_backend}/auth/login",
        data={"username": username, "password": TEST_PASSWORD},
        timeout=10,
    )
    assert r_old.status_code == 401, f"old password still accepted after password change: HTTP {r_old.status_code}"


def test_account_deletion_schedules_grace_period(page, live_web, live_backend, api_client):
    """Triggering deletion through the Edit-profile UI schedules the account
    for removal (grace-period model) rather than deleting it immediately.

    The flow: Profile → Edit profile tile → "Delete account…" red button →
    AlertDialog → type username to confirm → DELETE_FOREVER button →
    dialog dismisses → navigate back to /profile.

    Assertion: GET /auth/me returns `deletion_requested_at` set to a non-null
    timestamp.  The account is NOT hard-deleted (the session token stays valid
    and the endpoint still returns 200), consistent with the backend's
    accounts.request_deletion / DELETE /auth/me contract documented in
    accounts.py and auth.py.
    """
    username = register_and_login(api_client, live_backend)

    _navigate_to_profile(page, live_web, username)

    # "Edit profile" tile — first in Account section, y=380 (same coordinate
    # as test_e2e_profile.py).  Navigates to /edit-profile view.
    page.mouse.click(640, 380)
    page.wait_for_timeout(1500)

    # "Delete account…" red TextButton at the bottom of the edit-profile view,
    # below a Divider.  The view fits in the 800px viewport without scrolling.
    # Button center confirmed from screenshot: y=612.
    page.mouse.click(640, 612)
    page.wait_for_timeout(1000)  # AlertDialog animation

    # Confirm field: must type the exact username to unlock the delete button.
    _fill(page, 630, 428, username)
    page.wait_for_timeout(300)

    # DELETE_FOREVER red IconButton at (779,491) — bottom-right of dialog.
    page.mouse.click(779, 491)
    page.wait_for_timeout(2500)  # backend DELETE /auth/me + dialog dismiss + navigate

    # Grace-period model: account still exists, token still valid, but
    # deletion_requested_at is now set.
    me = api_client.me()
    assert me.get("deletion_requested_at") is not None, (
        "expected deletion_requested_at to be set after UI deletion request, "
        f"but GET /auth/me returned deletion_requested_at={me.get('deletion_requested_at')!r}"
    )
