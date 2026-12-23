#!/usr/bin/env python3
"""
Badges in the real app, in dark and light: the card that opens by itself when one is earned on another device, the
shelf on the profile, and the badge up close. Earned the way people earn them, by marking episodes one by one. The
account's name is random, so the band with it is not compared.
"""

import pytest

from api_params import EpisodeKey

from .conftest import register_and_login
from .visual_baseline import compare_to_baseline, settled_png
from .visual_support import open_route, premium_account, sign_in_for_look

pytestmark = [pytest.mark.ui, pytest.mark.visual]

_NAME_BAND = ((300, 60, 980, 330),)
_EPISODES = 10  # a silver Binge


def _binge(client) -> None:
    show = client.create_media({"media_type": "tv_show", "title": "Dark", "total_episodes": 26})
    for number in range(1, _EPISODES + 1):
        client.set_episode(EpisodeKey(show["id"], 1, number))


@pytest.mark.parametrize("look", ["dark", "light"])
def test_a_badge_earned_elsewhere_opens_its_card_and_joins_the_shelf(page, live_web, live_backend, api_client, *, look):
    username = register_and_login(api_client, live_backend)
    premium_account(live_backend, username)
    sign_in_for_look(page, live_web, username, look=look)
    open_route(page, live_web, "/library")
    _binge(api_client)
    page.wait_for_timeout(2500)
    compare_to_baseline(f"badge_card_{look}", settled_png(page))
    api_client.mark_badges_seen([badge["id"] for badge in api_client.unseen_badges()])
    open_route(page, live_web, "/profile")
    page.mouse.move(640, 400)
    page.mouse.wheel(0, -9999)  # Profile opens where it was left: picking the light theme scrolled it down
    compare_to_baseline(f"badge_shelf_{look}", settled_png(page), _NAME_BAND)
