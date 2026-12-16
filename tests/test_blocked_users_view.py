#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/15 00:30:55.208281
Revised: 2026/12/14 18:36:04.817616

Tests for views/profile/blocked_users_view.py: the list, the empty state,
inline unblock (row removed in place) and the error paths.
"""

import logging

import flet as ft
import httpx
import pytest
from tests_support_social import fake_page, make_api, snackbar_texts, snackbars

from api_client import ApiError
from views.profile.blocked_users_view import BLOCKED_USERS_ICON, ROUTE, blocked_users_view
from views.social.block_action import BLOCK_ICON

pytestmark = pytest.mark.usefixtures("inline_lazy_commit")  # the rows are a lazy list; these fake pages have no loop


def _user(user_id: int, username: str) -> dict:
    return {
        "id": user_id,
        "username": username,
        "avatar": None,
        "badge": None,
        "ring_color": None,
        "name_color": None,
        "background": None,
        "is_reviewer": False,
    }


def _build(users=None, error=None):
    page = fake_page()
    api = make_api()
    if error is not None:
        api.blocked_users.side_effect = error
    else:
        api.blocked_users.return_value = users or []
    view = blocked_users_view(page, api)
    return view, api, page


def _rows(view) -> list:
    return view.controls[0].controls


def _unblock_button(row) -> ft.OutlinedButton:
    return row.content.controls[-1]


def _texts(control) -> list[str]:
    found = []

    def walk(c):
        if isinstance(c, ft.Text) and c.value:
            found.append(c.value)
        for child in getattr(c, "controls", None) or []:
            walk(child)
        if getattr(c, "content", None) is not None and not isinstance(c.content, str):
            walk(c.content)

    walk(control)
    return found


def test_route_title_and_back_button():
    view, _api, page = _build()
    assert view.route == ROUTE == "/profile/blocked"
    assert view.appbar.title.value == "Blocked users"
    view.appbar.leading.on_click(None)
    assert page.navigated == ["/profile"]


def test_blocked_users_icon_differs_from_the_block_action_icon():
    assert BLOCKED_USERS_ICON == ft.Icons.PERSON_OFF_OUTLINED
    assert BLOCKED_USERS_ICON != BLOCK_ICON


def test_lists_each_blocked_user_with_an_unblock_button():
    view, api, _page = _build([_user(2, "bob"), _user(3, "carol")])
    rows = _rows(view)
    assert len(rows) == 2
    assert "bob" in _texts(rows[0]) and "carol" in _texts(rows[1])
    assert all(_unblock_button(r).content == "Unblock" for r in rows)
    api.blocked_users.assert_called_once_with()


def test_empty_list_shows_the_empty_state():
    view, _api, _page = _build([])
    assert _texts(view.controls[0]) == ["You haven't blocked anyone"]


def test_never_uses_a_progress_ring():
    view, _api, _page = _build([_user(2, "bob")])
    assert not any(isinstance(c, ft.ProgressRing) for c in _rows(view))


def test_unblock_removes_the_row_in_place_and_notifies():
    view, api, page = _build([_user(2, "bob"), _user(3, "carol")])
    bob_row, _carol_row = _rows(view)
    _unblock_button(bob_row).on_click(None)
    api.unblock_user.assert_called_once_with(2)
    remaining = _rows(view)  # the list is painted again from the users left, so only the text is compared
    assert len(remaining) == 1 and "carol" in _texts(remaining[0])
    assert snackbar_texts(page) == ["bob unblocked"]
    assert api.blocked_users.call_count == 1  # no reload: the row is removed locally


def test_unblocking_the_last_user_shows_the_empty_state():
    view, _api, _page = _build([_user(2, "bob")])
    _unblock_button(_rows(view)[0]).on_click(None)
    assert _texts(view.controls[0]) == ["You haven't blocked anyone"]


def test_unblock_error_notifies_and_keeps_the_row():
    view, api, page = _build([_user(2, "bob")])
    api.unblock_user.side_effect = ApiError(500, "The server is busy, please try again")
    row = _rows(view)[0]
    _unblock_button(row).on_click(None)
    assert _rows(view) == [row]
    assert snackbar_texts(page) == ["The server is busy, please try again"]
    assert snackbars(page)[0].bgcolor == ft.Colors.ERROR
    assert _unblock_button(row).disabled is False  # can be retried


def test_load_api_error_shows_its_message():
    view, _api, _page = _build(error=ApiError(500, "The server is busy, please try again"))
    assert _texts(view.controls[0]) == ["The server is busy, please try again"]
    assert _rows(view)[0].controls[0].color == ft.Colors.ERROR  # the failure line, in the error colour


def test_load_401_logs_out():
    view, api, _page = _build(error=ApiError(401, "Unauthorized"))
    api.logout.assert_called_once()
    assert "Unauthorized" not in _texts(view.controls[0])  # no error text: the user is sent to sign in


def test_load_unreachable_is_logged_and_shown_generic(caplog):
    with caplog.at_level(logging.WARNING, logger="views.profile.blocked_users_view"):
        view, _api, _page = _build(error=httpx.ConnectError("connection reset"))
    assert _texts(view.controls[0]) == ["Cannot reach server"]
    assert caplog.records, "the failure must be logged, not swallowed"
