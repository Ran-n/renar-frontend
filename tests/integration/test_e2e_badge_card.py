#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 18:41:29.196502
Revised: 2026/12/23 18:53:49.433011

The full-screen badge card over a screen in use, in the real app: a comment half
typed survives the card, however it is left, and the browser's Back never ends
on an empty card. Pixel coordinates as in test_e2e_comments.py (1280x800).
"""

import pytest

from api_params import EpisodeKey, ThreadRef

from .conftest import register_and_login
from .visual_baseline import ink_in_band, settled_png
from .visual_support import login_and_skip_tour

pytestmark = pytest.mark.ui

_FILM = "E2E Badge Card Film"
_LIBRARY, _FIRST_CARD = (128, 745), (224, 490)
_COMMENT_FIELD, _SEND = (620, 510), (1244, 510)
_VIEW_BADGE, _CLOSE = (640, 694), (640, 752)
_EPISODES = 10  # a silver Binge: one card


def _binge(client) -> None:
    show = client.create_media({"media_type": "tv_show", "title": "Dark", "total_episodes": 26})
    for number in range(1, _EPISODES + 1):
        client.set_episode(EpisodeKey(show["id"], 1, number))


def _typing_when_the_card_opens(page, live_web, live_backend, *, client, film: str = _FILM) -> None:
    """A film's screen with a comment half typed, then the card over it."""
    username = register_and_login(client, live_backend)
    client.create_media({"media_type": "film", "title": film, "status": "want_to_watch"})
    login_and_skip_tour(page, live_web, username)
    page.mouse.click(*_LIBRARY)
    settled_png(page)
    page.mouse.click(*_FIRST_CARD)
    settled_png(page)
    page.mouse.click(*_COMMENT_FIELD)
    page.keyboard.type("half a")

    _binge(client)
    page.wait_for_function("location.pathname === '/badge-earned'", timeout=20000)
    settled_png(page)


def _send_the_rest(page, client, film: str) -> str:
    page.mouse.click(*_COMMENT_FIELD)
    page.keyboard.press("End")
    page.keyboard.type(" thought")
    page.mouse.click(*_SEND)
    page.wait_for_timeout(1500)
    [comment] = client.comments(ThreadRef(media_type="film", title_id=None, title=film))
    return comment["text"]


@pytest.mark.parametrize("leave", ["close", "back"])
def test_a_half_typed_comment_survives_the_card(page, live_web, live_backend, api_client, leave):
    film = f"{_FILM} {leave}"  # every account shares a film's comments
    _typing_when_the_card_opens(page, live_web, live_backend, client=api_client, film=film)
    if leave == "close":
        page.mouse.click(*_CLOSE)
    else:
        page.go_back()
    page.wait_for_function("location.pathname !== '/badge-earned'", timeout=10000)
    settled_png(page)
    assert _send_the_rest(page, api_client, film) == "half a thought"
    assert api_client.unseen_badges() == [], "a card that was left is seen"


def test_the_browsers_back_after_a_closed_card_shows_a_real_screen(page, live_web, live_backend, api_client):
    _typing_when_the_card_opens(page, live_web, live_backend, client=api_client)
    page.mouse.click(*_CLOSE)
    page.wait_for_function("location.pathname !== '/badge-earned'", timeout=10000)
    settled_png(page)
    page.go_back()
    page.wait_for_timeout(1500)
    assert ink_in_band(settled_png(page), 60, 600) > 2000, "an empty card"


def test_view_badge_opens_the_badges_own_screen(page, live_web, live_backend, api_client):
    _typing_when_the_card_opens(page, live_web, live_backend, client=api_client)
    page.mouse.click(*_VIEW_BADGE)
    page.wait_for_function("location.pathname === '/badge'", timeout=10000)
    assert ink_in_band(settled_png(page), 60, 600) > 2000, "the badge's own screen is empty"
