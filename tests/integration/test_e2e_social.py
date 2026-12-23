#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/03 00:00:00.000000
Revised: 2026/12/23 16:26:57.174602

E2E coverage for the social follow/unfollow journey and activity feed,
driving the real Flet web renderer with Playwright the same way
test_e2e_journey.py does (pixel-coordinate clicks against a fixed 1280x800
viewport — see conftest.py's `page` fixture and
memory/renar-frontend-ui-verification-workflow.md for why: the canvas is a
Flutter surface, not real DOM, so role/text locators don't work here).

Two accounts are needed — unlike every other E2E test in the suite which
uses a single account:

  User A (the follower): created through the standard register_and_login
  helper (API registration + _itest email confirmation + api_client login) —
  this account also drives the Playwright browser session.

  User B (the followee): created purely via a second ApiClient instance (no
  second browser session needed). It only exists to appear in search results
  and to have one library entry that populates A's feed after A follows it.

B's library entry ("completed" film, seeded via POST /media before the UI
journey starts) is what makes the feed non-empty — GET /feed returns entries
for all users A follows ordered by updated_at desc.

Pixel coordinates were discovered by screenshot iteration against a live
1280x800 Chromium + Flet session on 2026-09-03:

  Login form:      username (639,423), password (639,481), submit (639,559)
  Skip tour:       (52,628)
  Profile nav tab: (1152,745)
  Profile → Social section (scroll 5×wheel(0,150) after hover at 640,400):
    "Activity feed" tile at screen y=116 after 750px scroll: (640,116)
  Social view tab bar (y≈100):
    Feed tab:       (41,100)
    Find tab:       (101,100)
    Following tab:  (177,100)
  Find tab:
    Search field:   (590,165)   [click to focus; submit via Enter / on_submit]
    Follow button in first search result (ADD_CIRCLE_OUTLINE or CHECK_CIRCLE):
                    (1225,240)  [same position for both follow and unfollow toggle]

Assertions go through the backend API (GET /users/{id}/following and
GET /feed) rather than pixel colour reads — consistent with the rest of the
E2E suite's pattern of "UI drives the action, API confirms the effect".

Exists because the backlog flagged social follow/unfollow and the activity
feed as features with zero E2E browser coverage, and this is the first test
in the suite to exercise a two-account interaction pattern.
"""

import time

import pytest

from .conftest import TEST_PASSWORD, register_and_login
from .visual_support import scroll_past_badges


# Size reason: over the limits until BACKLOG B63 splits it.
def _wait_for_ids(read, wanted: bool, user_id: int, seconds: float = 20):
    """Poll the server's list of ids until `user_id` is in it (or not, when `wanted` is False): a follow or unfollow
    the page just sent lands on the server a moment later, so one read right after the click can race it."""
    deadline = time.monotonic() + seconds
    while True:
        ids = read()
        if (user_id in ids) == wanted or time.monotonic() > deadline:
            return ids
        time.sleep(0.5)


pytestmark = [pytest.mark.ui, pytest.mark.regression]

FEED_FILM_TITLE = "E2E Social Feed Film"


# Size reason: over the limits until BACKLOG B63 splits it.
def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def _navigate_to_social(page, live_web, username):
    """Log in as username via UI, skip tour, open Profile, scroll to Social
    section, click "Activity feed" to land on /social (Feed tab selected).

    The Social section is not visible without scrolling — Account, Premium
    sections fill the first screen. Five wheel events of 150px each (750px
    total), preceded by a hover at (640,400) to give the Flutter canvas a
    scroll target, bring the Social section into view."""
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

    # Hover over the scrollable content area first — Flutter canvas requires
    # this before mouse.wheel events register.
    page.mouse.move(640, 400)
    page.wait_for_timeout(200)
    for _ in range(5):
        page.mouse.wheel(0, 150)
        page.wait_for_timeout(200)
    page.wait_for_timeout(300)

    # "Activity feed" tile is at screen y≈180 after the 750px scroll.
    # Confirmed by screenshot (2026-12-16, 64px lower than before: the Account
    # section gained the "Security" tile): SOCIAL section header at y≈149,
    # tile centre at y≈180, Notifications tile below at y≈228.
    page.mouse.click(640, 180)
    page.wait_for_timeout(2000)


def test_follow_search_feed_unfollow(page, live_web, live_backend, api_client):
    """Follow user B via the Find-tab search UI, confirm the follow via API,
    confirm B's activity appears in A's feed via API, then unfollow via UI
    and confirm the follow relationship is gone via API.

    Two-account setup: user A uses the shared `api_client` fixture plus the
    UI browser session; user B is created via a second ApiClient inline —
    no second Playwright session needed because B is only supporting cast.
    """
    # --- user A: the browsing / follower account ---
    username_a = register_and_login(api_client, live_backend)
    user_id_a = api_client.me()["id"]

    # --- user B: API-only setup (no browser session) ---
    username_b, user_id_b = _seed_user_b(live_backend)

    # --- navigate to /social as user A ---
    _navigate_to_social(page, live_web, username_a)

    # ==================== FOLLOW ====================
    _follow_user_b_in_ui(page, username_b)

    # --- API assertion: A now follows B ---
    ids_following = _wait_for_ids(lambda: [u["id"] for u in api_client.following(user_id_a)], True, user_id_b)
    assert user_id_b in ids_following, (
        f"expected user_id_b ({user_id_b}) in A's following list after follow click; got ids={ids_following}"
    )

    # ==================== FEED ====================

    # API assertion: B's film appears in A's feed immediately after following.
    # GET /feed returns entries for all users A follows; B seeded one entry
    # with status "completed" (shown as "finished" in the UI) before the test.
    feed = api_client.feed()
    feed_titles = [e["title"] for e in feed]
    assert FEED_FILM_TITLE in feed_titles, (
        f"expected '{FEED_FILM_TITLE}' in A's feed after following B; got titles={feed_titles}"
    )
    # Also confirm the feed entry belongs to B
    feed_entry = next(e for e in feed if e["title"] == FEED_FILM_TITLE)
    assert feed_entry["user_id"] == user_id_b, (
        f"feed entry for '{FEED_FILM_TITLE}' has user_id={feed_entry['user_id']}, expected user_id_b={user_id_b}"
    )

    # ==================== UNFOLLOW ====================
    _unfollow_user_b_in_ui(page, username_b)

    # --- API assertion: A no longer follows B ---
    ids_after = _wait_for_ids(lambda: [u["id"] for u in api_client.following(user_id_a)], False, user_id_b)
    assert user_id_b not in ids_after, (
        f"expected user_id_b ({user_id_b}) to be absent from A's following "
        f"list after unfollow click; got ids={ids_after}"
    )


def _seed_user_b(live_backend):
    """Register user B through the API, seed one completed film for the feed, and log B out; returns (username, id)."""
    from api_client import ApiClient

    client_b = ApiClient(base_url=live_backend)
    username_b = register_and_login(client_b, live_backend)
    user_id_b = client_b.me()["id"]
    # Seed one completed film so B has feed-eligible activity that A will see
    # after following.  "completed" maps to WatchStatus.completed in the backend
    # (models.py:59); "watched" is not a valid status and 422s.
    client_b.create_media({"media_type": "film", "title": FEED_FILM_TITLE, "status": "completed"})
    client_b.logout()
    return username_b, user_id_b


def _follow_user_b_in_ui(page, username_b):
    """Search B's exact username on the Find tab and tap the follow button on the first result."""
    # Switch to the Find tab.
    # Tab bar is at y≈100: Feed at x=41, Find at x=101, Following at x=177.
    # Confirmed by screenshot — the tabs are icon+label inside the tab bar
    # that starts just below the AppBar.
    page.mouse.click(101, 100)  # Find tab
    page.wait_for_timeout(1000)

    # Click the search field (expanded TextField at y≈165), type user B's
    # full username for an exact match, then press Enter to trigger on_submit.
    _fill(page, 590, 165, username_b)
    page.keyboard.press("Enter")
    page.wait_for_timeout(2000)

    # Click the follow button (ADD_CIRCLE_OUTLINE) on the first result.
    # The trailing IconButton in the ListTile is at x≈1225, tile centre y≈240.
    # Clicking the tile body (x<1200, y≈240) would navigate to the user
    # profile instead — the button must be the target.
    page.mouse.click(1225, 240)
    page.wait_for_timeout(1500)


def _unfollow_user_b_in_ui(page, username_b):
    """Search B again on the Find tab and tap the trailing button, which now unfollows."""
    # Switch back to Find tab and re-search.  After following, the trailing
    # button is now CHECK_CIRCLE (tooltip "Unfollow") at the same screen
    # position — clicking it again toggles back to unfollowed.
    page.mouse.click(101, 100)  # Find tab (may already be active)
    page.wait_for_timeout(500)
    _fill(page, 590, 165, username_b)
    page.keyboard.press("Enter")
    page.wait_for_timeout(2000)

    page.mouse.click(1225, 240)  # CHECK_CIRCLE → unfollow
    page.wait_for_timeout(1500)
