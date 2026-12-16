#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/14 00:22:45.396863
Revised: 2026/12/14 00:16:36.272853

Unit tests for views/title/reactions.py — the like/dislike pills shared by
the comments thread and the reviews list: the local state a tap implies
(apply_reaction), the pill's look, and the wiring of each pill to its API
call, including the error path. Fake synchronous Page, MagicMock calls.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import httpx
import pytest
from hypothesis import given
from hypothesis import strategies as st

from api_client import ApiClient, ApiError
from views.title.reactions import (
    DISLIKE,
    LIKE,
    PENDING_OPACITY,
    ReactionCalls,
    action_button,
    apply_reaction,
    build_reaction_pills,
    reaction_pill,
)


def fake_page() -> SimpleNamespace:
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    return page


def make_item(**overrides) -> dict:
    base = {"id": 5, "likes": 0, "dislikes": 0, "liked_by_me": False, "disliked_by_me": False}
    base.update(overrides)
    return base


def build(item: dict):
    calls = ReactionCalls(MagicMock(), MagicMock(), MagicMock(), MagicMock())
    notify = MagicMock()
    on_changed = MagicMock()
    like, dislike = build_reaction_pills(
        fake_page(), MagicMock(spec=ApiClient), notify, lambda s: s, item, calls, on_changed
    )
    return like, dislike, calls, notify, on_changed


class TestApplyReaction:
    def test_like_from_neutral(self):
        item = make_item()
        apply_reaction(item, LIKE)
        assert item == make_item(likes=1, liked_by_me=True)

    def test_like_again_removes_it(self):
        item = make_item(likes=3, liked_by_me=True)
        apply_reaction(item, LIKE)
        assert item == make_item(likes=2)

    def test_like_moves_an_existing_dislike(self):
        item = make_item(likes=1, dislikes=4, disliked_by_me=True)
        apply_reaction(item, LIKE)
        assert item == make_item(likes=2, dislikes=3, liked_by_me=True)

    def test_dislike_from_neutral(self):
        item = make_item()
        apply_reaction(item, DISLIKE)
        assert item == make_item(dislikes=1, disliked_by_me=True)

    def test_dislike_again_removes_it(self):
        item = make_item(dislikes=1, disliked_by_me=True)
        apply_reaction(item, DISLIKE)
        assert item == make_item()

    def test_dislike_moves_an_existing_like(self):
        item = make_item(likes=2, liked_by_me=True)
        apply_reaction(item, DISLIKE)
        assert item == make_item(likes=1, dislikes=1, disliked_by_me=True)

    @pytest.mark.property
    @given(taps=st.lists(st.sampled_from([LIKE, DISLIKE]), max_size=30), others=st.integers(0, 50))
    def test_any_tap_sequence_keeps_state_consistent(self, taps, others):
        """Whatever is tapped, the viewer holds at most one reaction and the
        counts are exactly other users' reactions plus the viewer's own."""
        item = make_item(likes=others, dislikes=others)
        for kind in taps:
            apply_reaction(item, kind)
            assert not (item["liked_by_me"] and item["disliked_by_me"])
            assert item["likes"] == others + item["liked_by_me"]
            assert item["dislikes"] == others + item["disliked_by_me"]


class TestPillLook:
    def test_active_pill_is_tinted_and_shows_count(self):
        pill = reaction_pill(
            active_icon=ft.Icons.THUMB_UP,
            inactive_icon=ft.Icons.THUMB_UP_OUTLINED,
            active=True,
            count=3,
            color=ft.Colors.PRIMARY,
            text_color=ft.Colors.PRIMARY,
            tooltip="Unlike",
            on_click=None,
        )
        icon, count = pill.content.controls
        assert icon.icon == ft.Icons.THUMB_UP
        assert count.value == "3"
        assert pill.bgcolor is not None

    def test_inactive_pill_with_zero_count_is_a_bare_outline_icon(self):
        pill = reaction_pill(
            active_icon=ft.Icons.THUMB_UP,
            inactive_icon=ft.Icons.THUMB_UP_OUTLINED,
            active=False,
            count=0,
            color=ft.Colors.PRIMARY,
            text_color=ft.Colors.PRIMARY,
            tooltip="Like",
            on_click=None,
        )
        assert [c.icon for c in pill.content.controls] == [ft.Icons.THUMB_UP_OUTLINED]
        assert pill.bgcolor is None

    def test_action_button_is_dense(self):
        button = action_button(icon=ft.Icons.SHARE_OUTLINED)
        assert (button.width, button.height, button.icon_size) == (32, 32, 18)


class TestPillTextShade:
    def test_the_count_takes_the_text_shade_and_the_icon_keeps_the_fill(self):
        pill = reaction_pill(
            active_icon=ft.Icons.THUMB_DOWN,
            inactive_icon=ft.Icons.THUMB_DOWN_OUTLINED,
            active=True,
            count=2,
            color=ft.Colors.ERROR,
            text_color="TEXT_SHADE",
            tooltip="Remove dislike",
            on_click=None,
        )
        icon, count = pill.content.controls
        assert count.color == "TEXT_SHADE"
        assert icon.color == ft.Colors.ERROR

    def test_the_like_and_dislike_counts_use_the_primary_and_error_text_shades(self, monkeypatch):
        from views.title import reactions as reactions_mod

        monkeypatch.setattr(reactions_mod, "text_primary", lambda: "TEXT_PRIMARY")
        monkeypatch.setattr(reactions_mod, "text_error", lambda: "TEXT_ERROR")
        like, dislike, *_ = build(make_item(likes=1, liked_by_me=True, dislikes=1, disliked_by_me=True))
        assert like.content.controls[1].color == "TEXT_PRIMARY"
        assert like.content.controls[0].color == ft.Colors.PRIMARY
        assert dislike.content.controls[1].color == "TEXT_ERROR"
        assert dislike.content.controls[0].color == ft.Colors.ERROR


class TestWiring:
    def test_tooltips_follow_the_state(self):
        like, dislike, *_ = build(make_item())
        assert (like.tooltip, dislike.tooltip) == ("Like", "Dislike")
        like, dislike, *_ = build(make_item(likes=1, liked_by_me=True))
        assert like.tooltip == "Unlike"
        like, dislike, *_ = build(make_item(dislikes=1, disliked_by_me=True))
        assert dislike.tooltip == "Remove dislike"

    def test_like_tap_calls_like_then_updates_and_repaints(self):
        item = make_item()
        like, _dislike, calls, notify, on_changed = build(item)
        like.on_click(None)
        calls.like.assert_called_once_with(5)
        calls.unlike.assert_not_called()
        assert item["liked_by_me"] is True
        on_changed.assert_called_once_with()
        notify.assert_not_called()

    def test_tap_on_active_like_calls_unlike(self):
        item = make_item(likes=1, liked_by_me=True)
        like, _dislike, calls, _notify, _on_changed = build(item)
        like.on_click(None)
        calls.unlike.assert_called_once_with(5)
        assert item["likes"] == 0

    def test_dislike_tap_calls_dislike(self):
        item = make_item()
        _like, dislike, calls, _notify, on_changed = build(item)
        dislike.on_click(None)
        calls.dislike.assert_called_once_with(5)
        assert item["disliked_by_me"] is True
        on_changed.assert_called_once_with()

    def test_tap_on_active_dislike_calls_undislike(self):
        item = make_item(dislikes=1, disliked_by_me=True)
        _like, dislike, calls, _notify, _on_changed = build(item)
        dislike.on_click(None)
        calls.undislike.assert_called_once_with(5)
        assert item["dislikes"] == 0

    def test_api_error_notifies_and_leaves_state_untouched(self):
        """A refused reaction is reported, never applied locally."""
        item = make_item()
        like, _dislike, calls, notify, on_changed = build(item)
        calls.like.side_effect = ApiError(500, "The server is busy, please try again")
        like.on_click(None)
        notify.assert_called_once_with("The server is busy, please try again", error=True)
        on_changed.assert_not_called()
        assert item == make_item()

    def test_unreachable_server_notifies(self):
        item = make_item()
        _like, dislike, calls, notify, on_changed = build(item)
        calls.dislike.side_effect = httpx.ConnectError("down")
        dislike.on_click(None)
        notify.assert_called_once_with("Cannot reach server", error=True)
        on_changed.assert_not_called()

    def test_pill_is_re_enabled_after_its_request(self):
        """busy_control disables the pill during the call (double-tap guard)
        and re-enables it afterwards, also when the call fails."""
        item = make_item()
        like, _dislike, calls, _notify, _on_changed = build(item)
        seen = []
        calls.like.side_effect = lambda _id: seen.append(like.disabled)
        like.on_click(None)
        assert seen == [True]
        assert like.disabled is False

    def test_pill_is_dimmed_while_its_request_runs_and_restored_after(self):
        """The pill looks unavailable during the request, not only refuses the tap (see reactions._request)."""
        item = make_item()
        like, _dislike, calls, _notify, _on_changed = build(item)
        seen = []
        calls.like.side_effect = lambda _id: seen.append(like.opacity)
        like.on_click(None)
        assert seen == [PENDING_OPACITY]
        assert like.opacity == 1.0

    def test_pill_is_restored_when_the_request_fails(self):
        item = make_item()
        like, _dislike, calls, notify, _on_changed = build(item)
        calls.like.side_effect = ApiError(500, "The server is busy, please try again")
        like.on_click(None)
        notify.assert_called_once_with("The server is busy, please try again", error=True)
        assert like.opacity == 1.0
