#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:11:12.051799
Revised: 2026/12/14 18:12:12.221874

The follow button's own state after a tap. A successful follow or unfollow flips the button's icon and tooltip and the
user's record, whether or not the list it sits in repaints (a search with its box cleared repaints nothing): a second
tap then unfollows rather than following again.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError
from views.ui import make_follow_button


def _page() -> SimpleNamespace:
    page = SimpleNamespace(update=lambda: None, run_thread=lambda fn, *a, **k: fn(*a, **k))
    page.run_task = lambda coro: None
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.navigate = lambda route: None
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None, get=lambda *a, **k: None))
    add_dialogs(page)
    return page


def _button(is_following: bool, api: MagicMock | None = None):
    api = api or MagicMock(spec=ApiClient)
    api.token = None
    user = {"is_following": is_following}
    notify, on_done = MagicMock(), MagicMock()
    btn = make_follow_button(user, 42, api, _page(), lambda s: s, notify, on_done)
    return btn, user, api, notify, on_done


def test_a_follow_flips_the_icon_tooltip_and_record_even_when_nothing_repaints():
    btn, user, api, _notify, on_done = _button(is_following=False)
    btn.on_click(None)
    api.follow.assert_called_once_with(42)
    assert btn.icon == ft.Icons.CHECK_CIRCLE
    assert btn.tooltip == "Unfollow"
    assert user["is_following"] is True
    on_done.assert_called_once()


def test_an_unfollow_flips_the_icon_tooltip_and_record_back():
    btn, user, api, _notify, _on_done = _button(is_following=True)
    btn.on_click(None)
    api.unfollow.assert_called_once_with(42)
    assert btn.icon == ft.Icons.ADD_CIRCLE_OUTLINE
    assert btn.tooltip == "Follow"
    assert user["is_following"] is False


def test_a_second_tap_after_a_follow_unfollows_instead_of_following_again():
    btn, _user, api, _notify, _on_done = _button(is_following=False)
    btn.on_click(None)
    btn.on_click(None)
    api.follow.assert_called_once_with(42)
    api.unfollow.assert_called_once_with(42)


def test_a_failed_follow_leaves_the_button_and_the_record_as_they_were():
    api = MagicMock(spec=ApiClient)
    api.follow.side_effect = ApiError(500, "boom")
    btn, user, _api, notify, on_done = _button(is_following=False, api=api)
    btn.on_click(None)
    assert btn.icon == ft.Icons.ADD_CIRCLE_OUTLINE
    assert user["is_following"] is False
    notify.assert_called_once()
    on_done.assert_not_called()
