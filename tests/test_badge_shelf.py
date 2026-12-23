#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 16:12:02.116610
Revised: 2026/12/23 18:36:07.359662

The badge shelf and the badge screen: tiles, the empty shelf, a failed or
refused load, the rest in place, and what a tap hands over.
"""

import flet as ft
import pytest
from tests_support_social import fake_page, make_api

from api_client import ApiError
from badge_queue import CONTEXT_KEY
from branding.badge_art import DRAWN, TIER_COLORS, _art, badge_art
from views.profile.badge_detail_view import badge_detail_view
from views.profile.badge_shelf import SHOWN_AT_FIRST, BadgeShelf

STREAK = {"current": 2, "longest": 9}


def _badge(tier: int = 1, title_id: int = 1, code: str = "binge") -> dict:
    title = {"id": title_id, "title": f"Show {title_id}"}
    earned = "2026-03-02T21:00:00+00:00"
    return {"id": title_id * 10 + tier, "code": code, "tier": tier, "count": 5, "title": title, "earned_at": earned}


def _shelf(fetch) -> tuple[BadgeShelf, ft.Page]:
    page = fake_page()
    shelf = BadgeShelf(page, make_api(), fetch)
    shelf.load()
    return shelf, page


def _with(*earned: dict):
    return _shelf(lambda: {"badges": list(earned), "streak": STREAK})


def _texts(control) -> list[str]:
    own = [control.value] if isinstance(control, ft.Text) else []
    inner = getattr(control, "content", None)
    children = [*(getattr(control, "controls", None) or []), *([inner] if isinstance(inner, ft.Control) else [])]
    children += [c for c in (getattr(control, n, None) for n in ("title", "subtitle")) if isinstance(c, ft.Control)]
    return own + [text for child in children for text in _texts(child)]


def _tiles(shelf) -> list[ft.Container]:
    return next(c for c in shelf.content.controls if isinstance(c, ft.Row) and c.wrap).controls


def test_an_empty_shelf_says_so_and_keeps_the_streak():
    shelf, _page = _with()
    assert _texts(shelf) == ["Badges", "Daily streak: 2 days · longest 9", "No badges yet"]


def test_a_tile_shows_the_best_tier_and_opens_the_badge():
    shelf, page = _with(_badge(1), _badge(3), _badge(2))
    (tile,) = _tiles(shelf)
    assert _texts(tile) == ["Binge", "Show 1"]
    assert tile.tooltip == "Gold"
    page.route = "/user"
    tile.on_click(None)
    assert page.navigated == ["/badge"]
    context = page.session.store.get(CONTEXT_KEY)
    assert [b["tier"] for b in context["tiers"]] == [3, 2, 1]
    assert context["back"] == "/user"


def test_a_long_shelf_opens_in_place():
    shelf, _page = _with(*(_badge(title_id=n) for n in range(SHOWN_AT_FIRST + 3)))
    button = shelf.content.controls[-1]
    assert len(_tiles(shelf)) == SHOWN_AT_FIRST
    button.on_click(None)
    assert len(_tiles(shelf)) == SHOWN_AT_FIRST + 3
    assert not button.visible


def test_a_failed_load_offers_a_retry_inside_the_shelf():
    answers = [ApiError(500, "boom"), {"badges": [_badge()], "streak": STREAK}]

    def fetch():
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    shelf, _page = _shelf(fetch)
    retry = shelf.content.controls[1].controls[1]
    assert isinstance(retry, ft.OutlinedButton)
    retry.on_click(None)
    assert len(_tiles(shelf)) == 1


@pytest.mark.parametrize("status", [404, 410])
def test_a_profile_the_viewer_may_not_see_has_no_shelf(status):
    def fetch():
        raise ApiError(status, "no")

    shelf, _page = _shelf(fetch)
    assert shelf.visible is False


def test_an_expired_session_signs_out(monkeypatch):
    signed_out = []
    monkeypatch.setattr("views.profile.badge_shelf.handle_401", lambda *args: signed_out.append(args) or True)

    def fetch():
        raise ApiError(401, "expired")

    _shelf(fetch)
    assert len(signed_out) == 1


def test_the_badge_screen_lists_the_day_of_every_tier():
    page = fake_page()
    page.session.store.set(CONTEXT_KEY, {"tiers": [_badge(2), _badge(1)], "back": "/user"})
    texts = _texts(badge_detail_view(page, make_api()).controls[0])
    assert texts[:3] == ["Binge", "Show 1", "5 episodes in 24 hours"]
    assert [t for t in texts if t in {"Silver", "Bronze"}] == ["Silver", "Bronze"]
    assert sum(t.startswith("Earned ") for t in texts) == 2


def test_the_badge_screen_opened_without_a_badge_is_not_blank():
    assert _texts(badge_detail_view(fake_page(), make_api()).controls[0]) == ["No badges yet"]


def test_every_drawing_is_there_and_an_unknown_badge_gets_a_medal():
    assert all(_art(code) for code in DRAWN)
    medal = badge_art("from_later", 56, 1)
    assert isinstance(medal.content, ft.Icon)
    assert medal.border.top.color == TIER_COLORS[1]
    assert badge_art("binge", 56).border.top.color == ft.Colors.TRANSPARENT
