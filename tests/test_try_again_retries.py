#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:05:10.639637
Revised: 2026/12/14 19:41:20.857298

"Try again" on the failed-load lines of the library, social feed and following,
diary, user profile, stats detail pages, the add-to-list picker and the premium
page. Each retry shows the loading row, runs the load on a worker (run_thread)
and does not call the API on the click itself; a second swatch or withdraw tap
while one save is running sends nothing.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest
from test_diary_view import fake_page as diary_page
from test_diary_view import make_entry
from test_library_view import fake_page as library_page
from test_library_view import make_item
from test_lists_view import _run_queued
from test_lists_view import fake_page as lists_page
from test_premium_view import PREMIUM_USER
from test_premium_view import fake_page as premium_page
from test_premium_view import make_api as premium_api
from test_social_view import MINIMAL_ENTRY
from test_social_view import build_view as social_build_view
from test_social_view import make_api as social_make_api
from test_stats_activity_view import fake_page as stats_page
from test_user_profile_view import MINIMAL_USER
from test_user_profile_view import build_view as profile_build_view
from tests_support_library import pages_as_asked

from api_client import ApiClient, ApiError
from views.library.library_view import library_view
from views.library.lists_view import open_add_to_list_dialog
from views.premium.premium_view import premium_view
from views.stats.diary_view import diary_view
from views.stats.stats_activity_view import stats_activity_view
from views.stats.stats_genres_view import stats_genres_view
from views.stats.stats_ratings_view import stats_ratings_view
from views.stats.stats_shows_view import stats_shows_view

_TRY_AGAIN = "Try again"
_SERVER_500 = "The server returned an error (HTTP 500). Please try again."
_COMMIT = "views.lazy_list._commit"


def _walk(root):
    stack = [root]
    while stack:
        ctrl = stack.pop()
        yield ctrl
        stack.extend(getattr(ctrl, "controls", None) or [])
        child = getattr(ctrl, "content", None)
        if child is not None and not isinstance(child, str):
            stack.append(child)


def _try_again(root) -> list:
    return [c for c in _walk(root) if isinstance(c, ft.OutlinedButton) and c.content == _TRY_AGAIN]


def _texts(root) -> list[str]:
    return [c.value for c in _walk(root) if isinstance(c, ft.Text) and c.value]


def _queue_workers(page) -> list:
    """Worker calls go to the returned list instead of running at once: the test runs them when it says so."""
    queued: list = []
    page.run_thread = lambda fn, *a, **k: queued.append((fn, a, k))
    return queued


def _run(queued: list) -> None:
    """Runs the queued worker calls, in order, with the UI-thread commit run inline (no page loop in tests)."""
    with patch(_COMMIT, lambda pg, mutate: mutate()):
        while queued:
            fn, args, kwargs = queued.pop(0)
            fn(*args, **kwargs)


class TestLibraryColdFilterRetry:
    def test_try_again_reloads_the_filter_on_a_worker(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.side_effect = ApiError(500, "db")
        api.unread_count.return_value = 0
        page = library_page()
        with patch(_COMMIT, lambda pg, mutate: mutate()):
            view = library_view(page, api)
            view.controls[0].controls[1].on_click(None)  # the cold filter fails
            assert _SERVER_500 in _texts(view)
            (button,) = _try_again(view)
            queued = _queue_workers(page)
            api.list_media.side_effect = None
            api.list_media.return_value = [make_item()]
            loads = api.list_media.call_count
            button.on_click(None)
            assert api.list_media.call_count == loads, "nothing ran on the click itself"
            assert _SERVER_500 not in _texts(view), "the error line gives way to the loading row"
            _run(queued)
        assert api.list_media.call_count == loads + 1
        assert _try_again(view) == []


class TestSocialFeedRetry:
    def test_try_again_reloads_the_feed_on_a_worker(self):
        view, api, page = social_build_view(api=social_make_api(feed=ApiError(503, "down")))
        (button,) = _try_again(view)
        queued = _queue_workers(page)
        api.feed.side_effect = None
        api.feed.return_value = [MINIMAL_ENTRY]
        loads = api.feed.call_count
        button.on_click(None)
        assert api.feed.call_count == loads
        _run(queued)
        assert api.feed.call_count == loads + 1
        assert _try_again(view) == []


class TestDiaryRetry:
    def test_try_again_reloads_the_first_page_on_a_worker(self):
        api = MagicMock(spec=ApiClient)
        api.user_id = 7
        api.image_src.return_value = None
        api.poster_src.return_value = None
        api.me.return_value = {"is_premium": False}
        api.diary.side_effect = ApiError(500, "The server is busy, please try again")
        page = diary_page()
        view = diary_view(page, api)
        assert "The server is busy, please try again" in _texts(view)
        (button,) = _try_again(view)
        queued = _queue_workers(page)
        api.diary.side_effect = [[make_entry()]]
        loads = api.diary.call_count
        button.on_click(None)
        assert api.diary.call_count == loads
        _run(queued)
        assert api.diary.call_count == loads + 1
        assert _try_again(view) == []


class TestUserProfileRetry:
    def test_try_again_reloads_the_profile_on_a_worker(self):
        view, api, page = profile_build_view(error=ApiError(500, "boom"))
        (button,) = _try_again(view)
        queued = _queue_workers(page)
        api.get_user.side_effect = None
        api.get_user.return_value = {**MINIMAL_USER, "is_me": False}
        loads = api.get_user.call_count
        button.on_click(None)
        assert api.get_user.call_count == loads
        _run(queued)
        assert api.get_user.call_count == loads + 1
        assert _try_again(view) == []


STATS_ANSWER = {
    "episodes_last_7_days": 0,
    "episodes_last_30_days": 0,
    "current_streak_days": 0,
    "longest_streak_days": 0,
    "avg_rating": None,
    "rating_distribution": {},
    "top_genres": [],
    "most_watched_shows": [],
}


@pytest.mark.parametrize("detail_view", [stats_activity_view, stats_genres_view, stats_ratings_view, stats_shows_view])
class TestStatsDetailRetry:
    def test_try_again_reloads_the_stats_on_a_worker(self, detail_view):
        api = MagicMock(spec=ApiClient)
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.image_src.return_value = None
        api.stats.side_effect = ApiError(500, "boom")
        page = stats_page()
        view = detail_view(page, api)
        assert "Could not load stats" in _texts(view)
        (button,) = _try_again(view)
        queued = _queue_workers(page)
        api.stats.side_effect = None
        api.stats.return_value = STATS_ANSWER
        loads = api.stats.call_count
        button.on_click(None)
        assert api.stats.call_count == loads
        _run(queued)
        assert api.stats.call_count == loads + 1
        assert "Could not load stats" not in _texts(view)


class TestListsPickerRetry:
    def test_try_again_reloads_the_lists_on_a_worker(self):
        api = MagicMock(spec=ApiClient)
        api.all_lists.side_effect = ApiError(500, "boom")  # the picker reads every page of the lists
        page = lists_page()
        queued = _queue_workers(page)
        open_add_to_list_dialog(page, api, MagicMock(), "film", 949, "Heat")
        _run_queued(queued)
        dialog = page._dialogs[-1]
        (button,) = _try_again(dialog.content)
        api.all_lists.side_effect = None
        api.all_lists.return_value = []
        loads = api.all_lists.call_count
        button.on_click(None)
        assert api.all_lists.call_count == loads
        _run_queued(queued)
        assert api.all_lists.call_count == loads + 1


def _premium_ring_swatch(view) -> ft.Container:
    style_card = view.controls[0].controls[2]
    return style_card.content.controls[1].controls[1].controls[1]


class TestPremiumDoubleTap:
    def test_a_second_ring_swatch_tap_while_one_is_saving_is_dropped(self):
        api = premium_api(PREMIUM_USER)
        page = premium_page()
        shown: list = []
        page.show_dialog = shown.append  # the refused tap says so
        view = premium_view(page, api)
        swatch = _premium_ring_swatch(view)
        taps: list = []

        def save(style):
            taps.append(style)
            swatch.on_click(SimpleNamespace(control=swatch))  # the second tap lands while the first is in flight
            return PREMIUM_USER

        api.update_premium_style.side_effect = save
        swatch.on_click(SimpleNamespace(control=swatch))
        assert len(taps) == 1
        assert [bar.content.value for bar in shown] == ["Still saving the last change."]

    def test_a_second_withdraw_tap_while_one_is_running_is_dropped(self):
        user = {**PREMIUM_USER, "verification_requested": True}
        api = premium_api(user)
        view = premium_view(premium_page(), api)
        withdraw = next(c for c in _walk(view) if isinstance(c, ft.IconButton) and c.tooltip == "Withdraw request")
        calls: list = []

        def withdraw_call():
            calls.append(1)
            withdraw.on_click(None)

        api.withdraw_verification_request.side_effect = withdraw_call
        withdraw.on_click(None)
        assert len(calls) == 1
