#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/15 02:41:09.226800
Revised: 2026/12/23 16:26:56.603381

E2E coverage for blocking a user from their comment and unblocking them
from Profile → Blocked users, driving the real Flet web renderer with
Playwright (pixel-coordinate clicks against a fixed 1280x800 viewport, like
test_e2e_comments.py: the canvas is a Flutter surface, not real DOM).

Two accounts, like test_e2e_social.py: A drives the browser, B exists only
through the API and posts the one comment A blocks them from.

Pixel coordinates, discovered by screenshot iteration on 2026-11-15:

  Login form:  username (639,423), password (639,481), submit (639,559)
  Skip tour:   (52,628)
  Library nav: (128,745)      Card (top-left of grid): (224,490)
  Comment tile (first, someone else's): overflow menu ⋮ (1248,618)
    menu entries: Report (1180,633), Block author (1180,681)
  Block dialog: Cancel (838,448), Block (909,448)
  Title page back arrow: (28,28)
  Profile nav tab: (1152,745); after 5×wheel(0,150) the Social section
    shows Activity feed (640,180), Notifications (640,228),
    Blocked users (640,276) (64px lower since the Account section gained the
    "Security" tile, 2026-12-16)
  Blocked users page: first row's Unblock button (1214,98)

Assertions go through the backend API ("UI drives the action, API confirms
the effect"), as in the rest of the E2E suite. Both accounts are deleted at
the end.
"""

import httpx
import pytest

from api_params import ThreadRef

from .conftest import TEST_PASSWORD, register_and_login
from .visual_support import scroll_past_badges

pytestmark = [pytest.mark.ui, pytest.mark.regression]

BLOCK_TITLE = "E2E Block Author Film"
COMMENT_TEXT = "comment by the account that gets blocked"


# Size reason: over the limits until BACKLOG B63 splits it.
def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def _open_comment_thread(page, live_web, username):
    """Log in, skip the tour, open the only library card's title page."""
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

    page.mouse.click(128, 745)  # bottom nav: Library
    page.wait_for_timeout(1500)
    page.mouse.click(224, 490)  # the seeded card (only entry, top-left)
    page.wait_for_timeout(2000)


def _open_blocked_users(page):
    page.mouse.click(28, 28)  # back from the title page to the Library
    page.wait_for_timeout(1500)
    page.mouse.click(1152, 745)  # bottom nav: Profile
    page.wait_for_timeout(2000)
    scroll_past_badges(page)
    # hover first: the Flutter canvas only takes wheel events over a target
    page.mouse.move(640, 400)
    page.wait_for_timeout(200)
    for _ in range(5):
        page.mouse.wheel(0, 150)
        page.wait_for_timeout(200)
    page.wait_for_timeout(300)
    page.mouse.click(640, 276)  # Social section: Blocked users
    page.wait_for_timeout(2000)


def _blocked_names_settle(page, api_client, expected: list[str], *, timeout_ms: int = 10_000) -> list[str]:
    """The blocked usernames once they equal ``expected``, or as they are at the deadline.

    A fixed wait failed under load (a 43-minute ``-m ui`` run, 2026-12-08): the click had landed but the
    request hadn't reached the server two seconds later. Polling keeps the test fast when the app is.
    """
    names: list[str] = []
    for _ in range(timeout_ms // 250):
        names = [u["username"] for u in api_client.blocked_users()]
        if names == expected:
            return names
        page.wait_for_timeout(250)
    return names


def test_block_author_from_comment_then_unblock_from_profile(page, live_web, live_backend, api_client):  # noqa: PLR0915 until BACKLOG B63 splits it
    from api_client import ApiClient

    other = ApiClient(base_url=live_backend)
    try:
        other_name = register_and_login(other, live_backend)
        other.post_comment(ThreadRef("film", None, BLOCK_TITLE), COMMENT_TEXT)

        username = register_and_login(api_client, live_backend)
        api_client.create_media({"media_type": "film", "title": BLOCK_TITLE, "status": "want_to_watch"})

        def visible_comments() -> list[str]:
            return [
                c["text"] for c in api_client.comments(ThreadRef(media_type="film", title_id=None, title=BLOCK_TITLE))
            ]

        assert visible_comments() == [COMMENT_TEXT], "seeding failed: the other account's comment isn't visible"

        _open_comment_thread(page, live_web, username)

        # ---------- block the author from their comment's overflow menu ----------
        page.mouse.click(1248, 618)  # ⋮ on the comment
        page.wait_for_timeout(1000)
        page.mouse.click(1180, 681)  # Block author
        page.wait_for_timeout(1000)
        assert api_client.blocked_users() == [], "blocked before the confirmation dialog was answered"
        page.mouse.click(909, 448)  # Block, in the confirmation dialog
        blocked = _blocked_names_settle(page, api_client, [other_name])
        assert blocked == [other_name], "confirming didn't block the author"
        assert visible_comments() == [], "the blocked author's comment is still served"

        # ---------- unblock from Profile → Blocked users ----------
        _open_blocked_users(page)
        page.mouse.click(1214, 98)  # Unblock on the only row
        assert _blocked_names_settle(page, api_client, []) == [], "the inline Unblock button didn't unblock"
        assert visible_comments() == [COMMENT_TEXT], "the comment didn't come back after unblocking"
    finally:
        # both throwaway accounts go, whatever happened above
        for client in (other, api_client):
            if client.token is None:
                continue
            headers = {"Authorization": f"Bearer {client.token}"}
            httpx.request("DELETE", f"{live_backend}/auth/me", headers=headers, timeout=10)
        other.logout()
