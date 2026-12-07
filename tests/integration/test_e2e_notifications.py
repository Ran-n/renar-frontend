#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/05 16:12:48.753093
Revised: 2026/12/07 16:22:44.852384

E2E coverage for the notification center, driving the real Flet web renderer
with Playwright the same way test_e2e_journey.py does (pixel-coordinate
clicks against a fixed 1280x800 viewport — see conftest.py's `page` fixture
and memory/renar-frontend-ui-verification-workflow.md for why: the canvas is
a Flutter surface, not real DOM, so role/text locators don't work here).

Unlike test_e2e_journey.py, this doesn't need TMDB — the plain offline
`live_backend`/`live_web` fixtures are used.

Notifications are normally created only by the backend's new-episode
background job (social/notifier.py's check_new_episodes), which needs a real
TMDB round-trip and a wait for a periodic task — not viable to drive from a
UI test. Instead this seeds a notification row directly via a new test-only
endpoint, `POST /_itest/seed_notification/{username}` (renar-backend's
_test_server.py), the same shortcut `_itest/confirm_email` takes for email
confirmation.

Pixel coordinates discovered by screenshot iteration against a live 1280x800
Chromium + Flet session (2026-09-05). Coordinate map:

  Login form:            username (639,423), password (639,481), submit (639,559)
  Skip tour:              (52,628)
  Bell icon (Home appbar): (1260,28)
  Notifications list:
    Mark-as-read check icon (per-tile): (1184,100)
    Delete X icon (per-tile):           (1224,100)
    Mark-all-read icon (appbar):        (1220,28)
    Delete-all icon (appbar):           (1260,28)

The landing page after login is Home, not Library — the bell icon lives in
Home's appbar, not Library's (both render one, at the same top-right spot).
"""

import httpx
import pytest

from .conftest import TEST_PASSWORD, register_and_login

pytestmark = [pytest.mark.ui, pytest.mark.regression]


# Size reason: over the limits until BACKLOG B63 splits it.
def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def _login_and_open_notifications(page, live_web, username):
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

    page.mouse.click(1260, 28)  # bell icon, top-right of Home appbar
    page.wait_for_timeout(1500)


def test_mark_notification_read_via_tile_icon(page, live_web, live_backend, api_client):
    """Clicking a notification tile's check icon marks it read on the backend.

    Assertion: GET /notifications returns the seeded notification with
    `read: true` (presence + flag, not just absence from an "unread" filter).
    """
    username = register_and_login(api_client, live_backend)
    seed_r = httpx.post(f"{live_backend}/_itest/seed_notification/{username}", timeout=5)
    seed_r.raise_for_status()
    assert seed_r.json()["ok"] is True
    notif_id = seed_r.json()["id"]

    _login_and_open_notifications(page, live_web, username)

    # Mark-as-read check icon — only rendered while the notification is
    # unread, at the leftmost of the two trailing icons in the tile.
    page.mouse.click(1184, 100)
    page.wait_for_timeout(1500)  # backend POST /notifications/{id}/read + UI re-render

    auth_headers = {"Authorization": f"Bearer {api_client.token}"}
    notifs = httpx.get(f"{live_backend}/notifications", headers=auth_headers, timeout=10).json()
    by_id = {n["id"]: n for n in notifs}
    assert notif_id in by_id, f"seeded notification {notif_id} missing from GET /notifications: {notifs!r}"
    assert by_id[notif_id]["read"] is True, f"expected read=true after clicking the check icon, got {by_id[notif_id]!r}"


def test_delete_notification_via_tile_icon(page, live_web, live_backend, api_client):
    """Clicking a notification tile's X icon deletes it on the backend.

    Assertion: GET /notifications no longer contains the seeded notification's id.
    """
    username = register_and_login(api_client, live_backend)
    seed_r = httpx.post(f"{live_backend}/_itest/seed_notification/{username}", timeout=5)
    seed_r.raise_for_status()
    assert seed_r.json()["ok"] is True
    notif_id = seed_r.json()["id"]

    _login_and_open_notifications(page, live_web, username)

    # Delete X icon — rightmost trailing icon in the tile, present whether
    # read or unread.
    page.mouse.click(1224, 100)
    page.wait_for_timeout(1500)  # backend DELETE /notifications/{id} + UI re-render

    auth_headers = {"Authorization": f"Bearer {api_client.token}"}
    notifs = httpx.get(f"{live_backend}/notifications", headers=auth_headers, timeout=10).json()
    ids = [n["id"] for n in notifs]
    assert notif_id not in ids, (
        f"expected notification {notif_id} deleted, but it's still in GET /notifications: {notifs!r}"
    )
