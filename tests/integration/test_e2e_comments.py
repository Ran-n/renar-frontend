#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/21 20:13:20.315287
Revised: 2026/12/11 14:14:26.229851

E2E coverage for the comment thread's post/delete/like/reply round trips,
driving the real Flet web renderer with Playwright the same way
test_e2e_journey.py does (pixel-coordinate clicks against a fixed 1280x800
viewport — see conftest.py's `page` fixture and memory/renar-frontend-ui-
verification-workflow.md for why: the canvas is a Flutter surface, not real
DOM).

Unlike test_e2e_journey.py, this doesn't need a real TMDB-backed title —
comments key on (media_type, title_id-or-title), and `ApiClient.post_comment`
already falls back to `title` when `title_id` is falsy — so the media item is
seeded directly via `POST /media` (offline `live_backend`/`live_web`, no
TMDB dependency) and only the login + comment-thread interaction goes
through the real UI.

Pixel coordinates were discovered by screenshot iteration against a live
1280x800 Chromium + Flet session (see docs/design-decisions.md). As of
2026-09-02 layout:

  Login form:  username (639,423), password (639,481), submit (639,559)
  Skip tour:   (52,628)
  Library nav: (128,745)
  Card (top-left of grid): (224,490)
  Comment compose field:   (620,510)   send button: (1244,510)
  Comment tile actions row (y=618):
    like pill:     (83,618)
    dislike pill:  (137,618)
    reply button:  (200,618)
    share icon:    (1214,618)
    delete button: (1248,618)   [own comments only]
  Reply sub-field (appears below actions row after clicking Reply):
    field:       (620,661)   send button: (1244,661)

Each test uses a distinct title constant so comment threads don't cross-
contaminate across tests (all three share a single session-scoped schema).

Exists because comments_widget.py's own-comment "more" menu was reworked
from a single-item PopupMenuButton into a direct delete icon button (see
docs/design-decisions.md) with no prior test coverage of the delete path at
all — the backlog's testing entry flagged comments as one of the features
with zero real-browser click-through coverage.
"""

import pytest

from api_params import ThreadRef

from .conftest import TEST_PASSWORD, register_and_login

pytestmark = [pytest.mark.ui, pytest.mark.regression]

# Separate titles per test so comment threads don't cross-contaminate when
# the session-scoped backend schema accumulates rows across all three tests.
DELETE_TITLE = "E2E Comment Film"
LIKE_TITLE = "E2E Like Comment Film"
REPLY_TITLE = "E2E Reply Comment Film"

COMMENT_TEXT = "temporary e2e comment"
LIKE_COMMENT_TEXT = "temporary e2e like comment"
REPLY_COMMENT_TEXT = "temporary e2e parent comment"
REPLY_TEXT = "temporary e2e reply"


# Size reason: over the limits until BACKLOG B63 splits it.
def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


# Size reason: over the limits until BACKLOG B63 splits it.
def _navigate_to_comment_thread(page, live_web, username, title):
    """Log in, skip tour, open the seeded title's comment thread.

    The title must be the only library entry for the account so the
    top-left card click (224,490) hits it reliably."""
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
    page.wait_for_timeout(1500)


def test_post_and_delete_own_comment(page, live_web, live_backend, api_client):
    username = register_and_login(api_client, live_backend)
    api_client.create_media({"media_type": "film", "title": DELETE_TITLE, "status": "want_to_watch"})

    _navigate_to_comment_thread(page, live_web, username, DELETE_TITLE)

    # ---------- post a comment, for real, through the UI ----------
    _fill(page, 620, 510, COMMENT_TEXT)
    page.mouse.click(1244, 510)  # send
    page.wait_for_timeout(1500)

    posted = api_client.comments(ThreadRef(media_type="film", title_id=None, title=DELETE_TITLE))
    assert len(posted) == 1, "the comment field's send button didn't create exactly one comment"
    assert posted[0]["text"] == COMMENT_TEXT
    assert posted[0]["mine"] is True

    # ---------- delete it via the own-comment delete icon button ----------
    # A direct IconButton, not a menu with a single "Delete" entry. It asks
    # first: "Delete this comment?", Cancel (650,448), Delete (724,448).
    def comments_left_after(x: int, y: int) -> list:
        page.mouse.click(1248, 618)
        page.wait_for_timeout(1000)
        page.mouse.click(x, y)
        page.wait_for_timeout(1500)
        return api_client.comments(ThreadRef(media_type="film", title_id=None, title=DELETE_TITLE))

    assert len(comments_left_after(650, 448)) == 1, "Cancel deleted the comment"
    assert comments_left_after(724, 448) == [], "the confirmed delete didn't remove the comment"


def test_like_comment_reflects_in_backend(page, live_web, live_backend, api_client):
    """Clicking the like pill on a rendered comment tile records a like on the
    backend.

    The backend response shape checked here: `GET /comments` returns each
    comment with `likes` (int count) and `liked_by_me` (bool for the
    requesting user). Unlike test_post_and_delete_own_comment, this test does
    not clean up — the liked comment stays in the schema, which is fine
    because LIKE_TITLE is unique to this test and the schema is dropped at
    session end.

    Note: liking one's own comment is permitted server-side (_set_reaction has
    no self-like guard) and is the simplest way to keep this test to a single
    account/single Playwright session.
    """
    username = register_and_login(api_client, live_backend)
    api_client.create_media({"media_type": "film", "title": LIKE_TITLE, "status": "want_to_watch"})

    _navigate_to_comment_thread(page, live_web, username, LIKE_TITLE)

    # ---------- post a comment through the UI so a tile is rendered ----------
    _fill(page, 620, 510, LIKE_COMMENT_TEXT)
    page.mouse.click(1244, 510)  # send
    page.wait_for_timeout(1500)

    pre_like = api_client.comments(ThreadRef(media_type="film", title_id=None, title=LIKE_TITLE))
    assert len(pre_like) == 1, "comment post step failed — no comment found before like"

    # ---------- click the like pill (leftmost item in the actions row) ----------
    # Coordinate discovered 2026-09-02: screenshot confirmed the thumbs-up
    # reaction pill renders at x=83, actions row y=618 in the 1280x800 viewport.
    page.mouse.click(83, 618)
    page.wait_for_timeout(1500)

    post_like = api_client.comments(ThreadRef(media_type="film", title_id=None, title=LIKE_TITLE))
    assert len(post_like) == 1, "comment disappeared after like click"
    assert post_like[0]["likes"] == 1, f"expected likes=1 after clicking the like pill, got {post_like[0]['likes']}"
    assert post_like[0]["liked_by_me"] is True, "liked_by_me is False after clicking the like pill"


def test_reply_to_comment_reflects_in_backend(page, live_web, live_backend, api_client):
    """Clicking the Reply button, typing in the sub-thread field, and
    submitting creates a reply comment (parent_id set) on the backend.

    The Reply UI is an inline sub-field — NOT the main compose box.
    Clicking the 'Reply' TextButton at (200,618) toggles a separate
    TextField + send button below the actions row (reply_holder in
    comments_widget.py:194-223). The field appears at y=661; the reply send
    button is at (1244,661). The main compose field at (620,510)/(1244,510)
    is untouched by this flow.

    Backend representation: the reply is a Comment row with parent_id = the
    root comment's id. The GET /comments response returns it nested inside
    the root comment's `replies` list rather than as a separate root entry,
    so `len(root_comments)` stays 1 after a reply is posted.
    """
    username = register_and_login(api_client, live_backend)
    api_client.create_media({"media_type": "film", "title": REPLY_TITLE, "status": "want_to_watch"})

    _navigate_to_comment_thread(page, live_web, username, REPLY_TITLE)

    # ---------- post the parent comment ----------
    _fill(page, 620, 510, REPLY_COMMENT_TEXT)
    page.mouse.click(1244, 510)  # send
    page.wait_for_timeout(1500)

    pre_reply = api_client.comments(ThreadRef(media_type="film", title_id=None, title=REPLY_TITLE))
    assert len(pre_reply) == 1, "parent comment post step failed"
    parent_id = pre_reply[0]["id"]

    # ---------- open the inline reply sub-field ----------
    # Coordinate discovered 2026-09-02: the 'Reply' TextButton sits in the
    # actions row at x=170, y=618 (x=200 before Flet 1.1 narrowed text buttons). Clicking it toggles a TextField +
    # send button into reply_holder below the actions row. A second click
    # would collapse it again, so this must be exactly one click.
    page.mouse.click(170, 618)
    page.wait_for_timeout(1000)

    # ---------- type the reply text and submit ----------
    # The reply field renders at y=661 (confirmed by screenshot); the send
    # button is at (1244,661), matching the same x as the main compose send.
    _fill(page, 620, 661, REPLY_TEXT)
    page.mouse.click(1244, 661)  # reply send
    page.wait_for_timeout(1500)

    post_reply = api_client.comments(ThreadRef(media_type="film", title_id=None, title=REPLY_TITLE))
    assert len(post_reply) == 1, "reply should not create a new root comment — GET /comments should still return 1 root"
    replies = post_reply[0].get("replies", [])
    assert len(replies) == 1, f"expected 1 reply nested under the root comment, got {len(replies)}"
    assert replies[0]["parent_id"] == parent_id, (
        f"reply's parent_id {replies[0]['parent_id']!r} != expected {parent_id!r}"
    )
    assert replies[0]["text"] == REPLY_TEXT, f"reply text mismatch: got {replies[0]['text']!r}"
