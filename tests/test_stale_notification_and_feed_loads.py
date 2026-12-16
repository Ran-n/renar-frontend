#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:41:03.714553
Revised: 2026/12/14 03:22:13.471924
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from tests_support_stale_loads import notif, page_with_queue

from api_client import ApiClient, ApiError
from views.social.notifications_view import notifications_view
from views.social.social_view import social_view

_COMMIT = "views.lazy_list._commit"


@pytest.fixture(autouse=True)
def _commit_inline(monkeypatch):
    monkeypatch.setattr(_COMMIT, lambda pg, mutate: mutate())


class TestNotificationsOvertaken:
    def test_mark_all_during_a_fetch_keeps_the_rows_it_fetched_out(self):
        queue: list = []
        page = page_with_queue(queue)
        api = MagicMock(spec=ApiClient)
        view = notifications_view(page, api)
        load = queue.pop(0)  # the view's own first load, not run yet
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)  # from here on the worker calls run at once
        calls: list = []

        def notifications(offset=0):
            calls.append(offset)
            if len(calls) == 1:
                view.appbar.actions[0].on_click(None)  # "Mark all read" while this fetch is still running
                return [notif(id=1)]  # unread, as it was before the mark
            return [notif(id=1, read=True)]

        api.notifications.side_effect = notifications
        api.mark_all_notifications_read.return_value = None
        load()

        column = view.controls[0]
        assert len(column.controls) == 1
        assert column.controls[0].bgcolor is None  # the read row, from the load that ran after the mark

    def test_a_failed_mark_all_leaves_the_loaded_rows_alone(self):
        queue: list = []
        page = page_with_queue(queue)
        api = MagicMock(spec=ApiClient)
        api.notifications.return_value = [notif(id=1)]
        view = notifications_view(page, api)
        queue.pop(0)()  # the first load paints the unread row
        api.mark_all_notifications_read.side_effect = RuntimeError("nope")
        view.appbar.actions[0].on_click(None)  # runs on a worker: queued, then run
        queue.pop(0)()
        column = view.controls[0]
        assert len(column.controls) == 1
        assert column.controls[0].bgcolor is not None  # still the unread tint: nothing was marked


class TestSocialFeedOvertaken:
    def test_an_older_feed_answer_neither_paints_nor_writes_the_cache(self):
        queue: list = []
        page = page_with_queue(queue)
        api = MagicMock(spec=ApiClient)
        api.image_src.return_value = None
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.user_id = 1
        api.following.return_value = []
        api.search_users.return_value = []
        old, new = [{"id": 1, "username": "old"}], [{"id": 2, "username": "new"}]
        with patch(_COMMIT, lambda pg, mutate: mutate()):
            view = social_view(page, api)
            load_feed = queue.pop(0)  # the feed tab's first load
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            calls: list = []

            def feed(offset=0):
                calls.append(offset)
                if len(calls) == 1:
                    # the feed tab is picked again while this fetch runs: a newer load starts and finishes first
                    view.controls[0].on_change(SimpleNamespace(control=SimpleNamespace(selected_index=0)))
                    return old
                return new

            api.feed.side_effect = feed
            load_feed()
        assert [c.args for c in api.cache_set_changed.call_args_list] == [("feed", new)]


class TestFailedFeedRefreshOffSocial:
    def test_a_failed_feed_refresh_says_nothing_once_the_reader_has_left_social(self):
        queue: list = []
        page = page_with_queue(queue)
        page.route = "/title"
        api = MagicMock(spec=ApiClient)
        api.token = None
        api.image_src.return_value = None
        api.cache_get.return_value = []  # a cached feed stays on screen: the failure is only a toast
        api.user_id = 1
        api.following.return_value = []
        api.search_users.return_value = []
        api.feed.side_effect = ApiError(503, "down")
        notifier = MagicMock()
        with patch("views.social.social_view.make_notifier", return_value=notifier):
            social_view(page, api)
        load_feed = queue.pop(0)  # the feed tab's first load
        load_feed()
        notifier.assert_not_called()
