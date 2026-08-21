#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/21 20:13:20.315287
Revised: 2026/08/21 20:13:36.234306

E2E coverage for the comment thread's post/delete round trip, driving the
real Flet web renderer with Playwright the same way test_e2e_journey.py
does (pixel-coordinate clicks against a fixed 1280x800 viewport — see
conftest.py's `page` fixture and memory/renar-frontend-ui-verification-
workflow.md for why: the canvas is a Flutter surface, not real DOM).

Unlike test_e2e_journey.py, this doesn't need a real TMDB-backed title —
comments key on (media_type, tmdb_id-or-title), and `ApiClient.post_comment`
already falls back to `title` when `tmdb_id` is falsy — so the media item is
seeded directly via `POST /media` (offline `live_backend`/`live_web`, no
TMDB dependency) and only the login + comment-thread interaction goes
through the real UI.

Exists because comments_widget.py's own-comment "more" menu was reworked
from a single-item PopupMenuButton into a direct delete icon button (see
docs/design-decisions.md) with no prior test coverage of the delete path at
all — the backlog's testing entry flagged comments as one of the features
with zero real-browser click-through coverage.
"""

import pytest

from .conftest import TEST_PASSWORD, register_and_login

pytestmark = [pytest.mark.ui, pytest.mark.regression]

TITLE = "E2E Comment Film"
COMMENT_TEXT = "temporary e2e comment"


def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def test_post_and_delete_own_comment(page, live_web, live_backend, api_client):
    username = register_and_login(api_client, live_backend)
    api_client.create_media({"media_type": "film", "title": TITLE, "status": "want_to_watch"})

    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(1500)

    # ---------- log in (account already exists and is confirmed, via the API above) ----------
    _fill(page, 639, 423, username)
    _fill(page, 639, 481, TEST_PASSWORD)
    page.mouse.click(639, 559)  # Log in
    page.wait_for_timeout(2000)

    page.mouse.click(52, 628)  # "Skip" the first-run welcome tour
    page.wait_for_timeout(1000)

    # ---------- open the seeded title (only entry, top-left of the grid) ----------
    page.mouse.click(128, 745)  # bottom nav: Library
    page.wait_for_timeout(1500)
    page.mouse.click(224, 490)  # the seeded card
    page.wait_for_timeout(1500)

    # ---------- post a comment, for real, through the UI ----------
    _fill(page, 620, 466, COMMENT_TEXT)
    page.mouse.click(1244, 466)  # send
    page.wait_for_timeout(1500)

    posted = api_client.comments(media_type="film", tmdb_id=None, title=TITLE)
    assert len(posted) == 1, "the comment field's send button didn't create exactly one comment"
    assert posted[0]["text"] == COMMENT_TEXT
    assert posted[0]["mine"] is True

    # ---------- delete it via the own-comment delete icon button ----------
    # (comments_widget.py:225-231 — a direct IconButton, not a PopupMenuButton
    # with a single "Delete" entry; no confirmation step, fires on click)
    page.mouse.click(1248, 576)
    page.wait_for_timeout(1500)

    remaining = api_client.comments(media_type="film", tmdb_id=None, title=TITLE)
    assert remaining == [], "the delete icon button didn't remove the comment"
