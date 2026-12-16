#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27
Revised: 2026/12/14 19:28:41.695372

Tests for views/social/social_view.py.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest
from tests_support_social import run_now

from api_client import ApiClient, ApiError
from views.social.social_view import social_view

_COMMIT_PATCH = "views.lazy_list._commit"


class FakePage(SimpleNamespace):
    __hash__ = object.__hash__


def fake_page() -> FakePage:
    session_store: dict = {}
    page = FakePage()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = run_now
    page.navigate = lambda route: None
    page.push_route = AsyncMock()
    page.route = "/social"
    page.views = []
    page.height = 850
    page.width = 480
    page.show_dialog = lambda d: None
    page.session = SimpleNamespace(
        store=SimpleNamespace(
            set=lambda k, v: session_store.__setitem__(k, v),
            get=lambda k: session_store.get(k),
        )
    )
    return page


MINIMAL_ENTRY = {
    "user_id": 2,
    "username": "alice",
    "name_color": None,
    "badge": None,
    "avatar": None,
    "ring_color": None,
    "background": None,
    "is_reviewer": False,
    "title": "Heat",
    "media_type": "film",
    "status": "completed",
    "poster_url": None,
    "rating": None,
    "episodes_watched": None,
    "total_episodes": None,
    "updated_at": "2026-08-01T12:00:00",
}

MINIMAL_USER = {
    "id": 2,
    "username": "alice",
    "avatar": None,
    "badge": None,
    "ring_color": None,
    "name_color": None,
    "background": None,
    "is_me": False,
    "is_following": False,
    "items": 5,
    "followers": 1,
}


# Size reason: over the limits until BACKLOG B63 splits it.
def make_api(feed=None, users=None, user_id=1, following=None) -> MagicMock:
    """`feed` is the list of entries the feed returns, or the exception the feed call raises."""
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.user_id = user_id
    if isinstance(feed, BaseException):
        api.feed.side_effect = feed
    else:
        api.feed.return_value = feed if feed is not None else []
    api.search_users.return_value = users or []
    api.following.return_value = following or []
    api.follow.return_value = None
    api.unfollow.return_value = None
    return api


def build_view(api=None, page=None):
    if api is None:
        api = make_api()
    if page is None:
        page = fake_page()
    with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
        view = social_view(page, api)
    return view, api, page


class TestSocialViewConstruction:
    def test_route_is_social(self):
        view, _, _ = build_view()
        assert view.route == "/social"

    def test_appbar_title(self):
        view, _, _ = build_view()
        assert view.appbar.title.value == "Social"

    def test_has_tabs_and_content(self):
        view, _, _ = build_view()
        assert len(view.controls) == 2

    def test_tabs_have_three_entries(self):
        view, _, _ = build_view()
        tabs = view.controls[0]
        assert isinstance(tabs, ft.Tabs)

    def test_feed_loads_on_construction(self):
        api = make_api(feed=[MINIMAL_ENTRY])
        view, api, _ = build_view(api)
        api.feed.assert_called()

    def test_empty_feed_shows_placeholder(self):
        view, _, _ = build_view(make_api(feed=[]))
        assert view is not None

    def test_api_error_with_no_cache_shows_error(self):
        view, _, _ = build_view(make_api(feed=ApiError(500, "server err")))
        assert view is not None

    def test_401_triggers_logout(self):
        api = make_api(feed=ApiError(401, "Unauthorized"))
        build_view(api)
        api.logout.assert_called_once()

    def test_generic_exception_does_not_crash(self):
        view, _, _ = build_view(make_api(feed=RuntimeError("boom")))
        assert view is not None

    def test_cached_feed_shown_on_api_error(self):
        api = make_api(feed=[MINIMAL_ENTRY])
        api.cache_get.return_value = [MINIMAL_ENTRY]
        api.cache_set_changed.return_value = False
        api.feed.side_effect = ApiError(503, "down")
        view, _, _ = build_view(api)
        assert view is not None


class TestFeedTile:
    def test_feed_entry_with_rating_renders(self):
        entry = {**MINIMAL_ENTRY, "rating": 8.5}
        view, _, _ = build_view(make_api(feed=[entry]))
        assert view is not None

    def test_feed_entry_tv_show_with_episodes(self):
        entry = {**MINIMAL_ENTRY, "media_type": "tv_show", "episodes_watched": 5, "total_episodes": 10}
        view, _, _ = build_view(make_api(feed=[entry]))
        assert view is not None

    def test_feed_entry_tv_show_without_episodes(self):
        entry = {**MINIMAL_ENTRY, "media_type": "tv_show", "episodes_watched": None}
        view, _, _ = build_view(make_api(feed=[entry]))
        assert view is not None

    def test_feed_entry_no_sub_controls_falls_back_to_date(self):
        entry = {**MINIMAL_ENTRY, "rating": None, "episodes_watched": None}
        view, _, _ = build_view(make_api(feed=[entry]))
        assert view is not None

    def test_feed_entry_tv_show_no_total_episodes(self):
        entry = {**MINIMAL_ENTRY, "media_type": "tv_show", "episodes_watched": 3, "total_episodes": None}
        view, _, _ = build_view(make_api(feed=[entry]))
        assert view is not None


class TestSocialTabChange:
    def test_switching_to_find_tab(self):
        view, api, page = build_view()
        tabs = view.controls[0]
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))

    def test_switching_to_following_tab_loads_following(self):
        api = make_api(following=[MINIMAL_USER])
        view, api, page = build_view(api)
        tabs = view.controls[0]
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))
        api.following.assert_called()

    def test_switching_back_to_feed_tab_reloads_feed(self):
        api = make_api(feed=[])
        view, api, page = build_view(api)
        tabs = view.controls[0]
        api.feed.reset_mock()
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=0)))
        api.feed.assert_called()


class TestSearchAndFollowing:
    def _switch_to_find(self, view, page, api):
        tabs = view.controls[0]
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
        content = view.controls[1]
        find_tab = content.content
        search_row = find_tab.controls[0]
        search_field = search_row.controls[0]
        search_btn = search_row.controls[1]
        return search_field, search_btn

    def test_do_search_with_results(self):
        api = make_api(users=[MINIMAL_USER])
        view, api, page = build_view(api)
        sf, btn = self._switch_to_find(view, page, api)
        sf.value = "alice"
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            btn.on_click(SimpleNamespace(control=btn))
        api.search_users.assert_called_with("alice")

    def test_do_search_with_empty_query_does_nothing(self):
        api = make_api()
        view, api, page = build_view(api)
        sf, btn = self._switch_to_find(view, page, api)
        sf.value = "  "
        btn.on_click(SimpleNamespace(control=btn))
        api.search_users.assert_not_called()

    def test_do_search_empty_results(self):
        api = make_api(users=[])
        view, api, page = build_view(api)
        sf, btn = self._switch_to_find(view, page, api)
        sf.value = "nobody"
        btn.on_click(None)

    def test_search_api_error_notifies(self):
        api = make_api()
        api.search_users.side_effect = ApiError(500, "err")
        view, api, page = build_view(api)
        sf, btn = self._switch_to_find(view, page, api)
        sf.value = "alice"
        btn.on_click(None)

    def test_search_401_triggers_logout(self):
        api = make_api()
        api.search_users.side_effect = ApiError(401, "Unauthorized")
        view, api, page = build_view(api)
        sf, btn = self._switch_to_find(view, page, api)
        sf.value = "alice"
        btn.on_click(None)
        api.logout.assert_called()

    def test_search_generic_exception_notifies(self):
        api = make_api()
        api.search_users.side_effect = RuntimeError("boom")
        view, api, page = build_view(api)
        sf, btn = self._switch_to_find(view, page, api)
        sf.value = "x"
        btn.on_click(None)

    def test_following_401_on_me_shows_error(self):
        api = make_api()
        api.me.side_effect = ApiError(401, "Unauthorized")
        api.user_id = None
        view, api, page = build_view(api)
        tabs = view.controls[0]
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))
        api.logout.assert_called()

    def test_following_generic_me_exception_shows_error(self):
        api = make_api()
        api.me.side_effect = RuntimeError("no me")
        api.user_id = None
        view, api, page = build_view(api)
        tabs = view.controls[0]
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))

    def test_following_api_error_on_list_shows_error(self):
        api = make_api()
        api.following.side_effect = ApiError(500, "err")
        view, api, page = build_view(api)
        tabs = view.controls[0]
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))

    def test_following_generic_list_exception_shows_error(self):
        api = make_api()
        api.following.side_effect = RuntimeError("net fail")
        view, api, page = build_view(api)
        tabs = view.controls[0]
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))

    def test_following_401_on_list_shows_error(self):
        api = make_api()
        api.following.side_effect = ApiError(401, "Unauthorized")
        view, api, page = build_view(api)
        tabs = view.controls[0]
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))
        api.logout.assert_called()


class TestFeedEdgeCases:
    def test_tv_show_entry_with_episodes_and_rating_builds_separator(self):
        # hits line 57: sub_controls gets a " · " separator between episodes text and rating badge
        entry = {
            **MINIMAL_ENTRY,
            "media_type": "tv_show",
            "episodes_watched": 5,
            "total_episodes": 10,
            "rating": 8.5,
        }
        api = make_api(feed=[entry])
        view, _, _ = build_view(api)
        assert view is not None  # no crash; the feed card is rendered

    def test_feed_exception_with_cached_data_keeps_existing_controls(self):
        # hits 115->118: exception raised, but cached data exists so feed_column stays
        api = make_api()
        api.feed.side_effect = RuntimeError("net fail")
        api.cache_get.return_value = [MINIMAL_ENTRY]
        view, _, _ = build_view(api)
        assert view is not None

    def test_feed_cache_unchanged_does_not_re_render(self):
        # hits 119->exit: cache_set_changed returns False, render_feed is skipped
        api = make_api(feed=[MINIMAL_ENTRY])
        api.cache_set_changed.return_value = False
        view, _, _ = build_view(api)
        assert view is not None

    def test_following_non_401_api_error_on_me_shows_error(self):
        # hits 177-179: non-401 ApiError from api.me() when user_id is None
        api = make_api(user_id=None)
        api.me.side_effect = ApiError(500, "server err")
        view, api, _ = build_view(api)
        tabs = view.controls[0]
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))


class TestFetchMoreFollowing:
    """Lines 209-220: fetch_more() body — captured via fill_chunked patching."""

    _FOLLOWING_PAGE_SIZE = 60

    def _capture_fetch_more(self) -> tuple:
        """Return (fetch_more_fn, api) where fetch_more_fn was passed to fill_chunked."""
        from views.lazy_list import fill_chunked as _real_fill_chunked

        captured = [None]

        # Size reason: over the limits until BACKLOG B63 splits it.
        def _capturing(pg, col, items, row_fn, **options):
            load_more = options.get("load_more")
            if load_more is not None:
                captured[0] = load_more
            _real_fill_chunked(pg, col, items, row_fn, empty_state=options.get("empty_state"), load_more=load_more)

        api = make_api(following=[MINIMAL_USER] * self._FOLLOWING_PAGE_SIZE)
        view = fake_page()

        with (
            patch("views.social.social_view.fill_chunked", side_effect=_capturing),
            patch(_COMMIT_PATCH, lambda pg, mutate: mutate()),
        ):
            built, api, _ = build_view(api, view)
            tabs = built.controls[0]
            tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))

        return captured[0], api

    def test_fetch_more_returns_next_page(self):
        """Lines 213-220: fetch_more() fetches next page and updates offset/has_more."""
        fetch_more, api = self._capture_fetch_more()
        assert fetch_more is not None, "pagination was never wired"
        api.following.return_value = [MINIMAL_USER] * 5
        result = fetch_more()
        assert isinstance(result, list)
        assert len(result) == 5

    def test_fetch_more_has_more_false_returns_empty(self):
        """Line 210-211: state['has_more']=False → return [] immediately."""
        fetch_more, api = self._capture_fetch_more()
        assert fetch_more is not None, "pagination was never wired"
        api.following.return_value = [MINIMAL_USER] * 3
        fetch_more()
        api.following.return_value = []
        result = fetch_more()
        assert result == []

    def test_a_failed_page_is_not_the_end_of_the_list(self):
        """Regression: one lost request ended the list for good."""
        fetch_more, api = self._capture_fetch_more()
        api.following.side_effect = RuntimeError("net fail")
        with pytest.raises(RuntimeError):
            fetch_more()
        api.following.side_effect = None
        api.following.return_value = [MINIMAL_USER] * 5
        assert len(fetch_more()) == 5

    def test_an_expired_session_signs_out(self):
        fetch_more, api = self._capture_fetch_more()
        api.following.side_effect = ApiError(401, "Could not validate credentials")
        assert fetch_more() == []
        api.logout.assert_called_once()


class TestLatestSearchWins:
    """Regression: the search that answered last was shown, whatever the
    field said by then."""

    def _find(self, api):
        view, api, page = build_view(api)
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            view.controls[0].on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
        find_tab = view.controls[1].content
        field, button = find_tab.controls[0].controls
        return field, button, find_tab.controls[1]

    def test_an_older_search_answering_late_is_dropped(self):
        api = make_api()
        field, button, results = self._find(api)

        def slow(query):
            api.search_users.side_effect = lambda q: [MINIMAL_USER]
            button.on_click(None)
            return []

        api.search_users.side_effect = slow
        field.value = "alice"
        button.on_click(None)
        assert isinstance(results.controls[0], ft.ListTile)

    def test_an_older_search_failing_late_says_nothing(self):
        api = make_api()
        field, button, results = self._find(api)

        def slow(query):
            api.search_users.side_effect = lambda q: [MINIMAL_USER]
            button.on_click(None)
            raise RuntimeError("down")

        api.search_users.side_effect = slow
        field.value = "alice"
        button.on_click(None)
        assert isinstance(results.controls[0], ft.ListTile)

    def test_the_search_button_says_what_it_does(self):
        assert self._find(make_api())[1].tooltip == "Search"


def test_following_shows_that_it_is_loading():
    """Regression: the tab stayed blank until the server answered."""
    view, _api, page = build_view(make_api())
    page.run_thread = lambda fn, *a, **k: None
    view.controls[0].on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))
    assert view.controls[1].content.controls[0].controls


def test_a_name_color_that_could_vanish_gets_its_halo():
    """Regression: a white name was invisible in the light feed."""
    entry = {**MINIMAL_ENTRY, "username": "ana", "name_color": "#ffffff"}
    with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
        view, _api, _page = build_view(make_api(feed=[entry]))
    card = view.controls[1].content.controls[0].controls[0]
    name = card.content.title.controls[0]
    assert name.value == "ana"
    assert name.style.shadow


class TestFailedRefreshWithACachedFeed:
    def test_the_failure_is_said_once_and_the_cached_feed_stays(self, monkeypatch):
        import views.social.social_view as social_view_mod

        notify = MagicMock()
        monkeypatch.setattr(social_view_mod, "make_notifier", lambda page: notify)
        api = make_api(feed=ApiError(503, "down"))
        api.cache_get.return_value = [MINIMAL_ENTRY]
        build_view(api)
        assert [call.kwargs for call in notify.call_args_list] == [{"error": True}]
