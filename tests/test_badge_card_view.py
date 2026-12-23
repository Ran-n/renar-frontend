#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 16:19:57.786655
Revised: 2026/12/23 18:53:45.809641

The full-screen badge card: what it says, closing through the queue, and
opening the badge in the card's place.
"""

from types import SimpleNamespace

import flet as ft
from tests_support_social import fake_page, make_api

from badge_queue import CARD_ROUTE, CONTEXT_KEY, BadgeQueue
from views.profile.badge_card_view import badge_card_view


def _badge(number: int, code: str = "binge", tier: int = 2, *, title: str | None = "Dark") -> dict:
    about = {"id": 1, "title": title} if title else None
    return {"id": number, "code": code, "tier": tier, "count": 10, "title": about}


def _open(*unseen: dict):
    page, api = fake_page(), make_api()
    page.route = "/library"
    page.views = [SimpleNamespace(route="/library"), SimpleNamespace(route=CARD_ROUTE)]
    api.unseen_badges.return_value = list(unseen)
    page.badge_queue = BadgeQueue(page, api, open_card=lambda: None, may_show=lambda route: True)
    page.badge_queue.on_screen("/library")
    page.badge_queue.on_screen(CARD_ROUTE)
    view = badge_card_view(page, api)
    body, buttons = view.controls[0].content.controls
    return page, api, body, buttons.controls


def _texts(body) -> list[str]:
    return [c.value for c in body.controls if isinstance(c, ft.Text)]


def test_the_card_names_the_badge_the_tier_and_the_title():
    _page, _api, body, _buttons = _open(_badge(1))
    assert _texts(body) == ["You earned a badge", "Binge", "Silver", "Dark", "10 episodes in 24 hours"]


def test_a_streak_card_has_no_tier_or_title():
    _page, _api, body, _buttons = _open(_badge(1, "daily_streak", 10, title=None))
    assert _texts(body) == ["You earned a badge", "Daily streak", "10 days in a row"]


def test_close_shows_the_next_card_then_goes_back():
    page, api, body, (_view, close) = _open(_badge(1), _badge(2, title="Lost"))
    close.on_click(None)
    assert "Lost" in _texts(body)
    assert not close.disabled
    assert page.navigated == []
    close.on_click(None)
    assert page.navigated == ["/library"]
    assert [c.args[0] for c in api.mark_badges_seen.call_args_list] == [[1], [2]]


def test_the_buttons_are_grey_while_the_badge_is_marked():
    page, _api, _body, buttons = _open(_badge(1))
    page.run_thread = lambda work: None  # still running
    buttons[1].on_click(None)
    assert all(button.disabled for button in buttons)


def test_back_while_the_badge_is_marked_goes_nowhere_else():
    page, api, _body, (_view, close) = _open(_badge(1))
    api.mark_badges_seen.side_effect = lambda ids: page.badge_queue.on_screen("/library")
    close.on_click(None)
    assert page.navigated == []


def test_view_badge_takes_the_cards_place():
    page, api, _body, (view, _close) = _open(_badge(1), _badge(2))
    view.on_click(None)
    assert page.navigated == ["/badge"]
    assert [v.route for v in page.views] == ["/library"]
    assert page.session.store.get(CONTEXT_KEY)["tiers"] == [_badge(1)]
    api.mark_badges_seen.assert_called_once_with([1])


def test_the_card_opened_with_nothing_to_show_only_closes():
    page, _api, body, (view, close) = _open()
    assert body.controls == []
    assert not view.visible
    close.on_click(None)
    assert page.navigated == ["/library"]
