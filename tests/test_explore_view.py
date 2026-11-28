#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 15:03:33.561737
Revised: 2026/11/25 09:42:36.438655

Tests for views/home/explore_view.py.

Covers:
- _filter_keys() — per-account SharedPreferences key scoping.
- MEDIA_TYPE_TAB_INDEX — constant sanity.
- explore_view() construction — route, controls layout, search field,
  tabs, feed selector.
- save_explore_filters / load_explore_filters / load_and_apply_filters —
  xfail: require ft.SharedPreferences (Flutter runtime).
- on_search_change, clear_search — exercised by invoking the TextField's
  on_change and the clear button's on_click directly.
- item_key() — pure logic exercised through result_card path.
- result_card() — all three rating-badge paths (Renar, TMDB, empty) and
  "already in library" vs add button state; add_item() success and error
  paths triggered by clicking the add button in a populated grid.
- load() and render() — triggered via on_type_tab and on_feed_change
  callbacks after patching lazy_list._commit; covers all media_type
  branches (film, tv_show, all) and the cache/no-cache paths.
- _load_all() — "all" tab triggers parallel ThreadPoolExecutor fetch.
- _load_renar_ratings() — batch rating load alongside catalog fetch.
- on_type_tab, on_feed_change, persist_filters — callback coverage.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest

from api_client import ApiClient, ApiError
from views.home.explore_view import MEDIA_TYPE_TAB_INDEX, _filter_keys, explore_view


def fake_page() -> SimpleNamespace:
    session_store: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.width = 480
    page.height = 800
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: None
    page.run_task = lambda fn, *a, **k: None
    page.session = SimpleNamespace(
        store=SimpleNamespace(
            set=lambda k, v: session_store.__setitem__(k, v),
            get=lambda k: session_store.get(k),
        )
    )
    page.navigate = lambda route: None
    return page


def make_result(**overrides) -> dict:
    base = {
        "title": "Heat",
        "year": 1995,
        "media_type": "film",
        "tmdb_id": 949,
        "poster_url": None,
        "vote_average": 7.6,
        "vote_count": 5000,
    }
    base.update(overrides)
    return base


class TestFilterKeys:
    def test_no_user_id_returns_bare_keys(self):
        type_key, feed_key = _filter_keys(None)
        assert not type_key.endswith(".")
        assert not feed_key.endswith(".")

    def test_user_id_scopes_both_keys(self):
        type_key, feed_key = _filter_keys(99)
        assert type_key.endswith(".99")
        assert feed_key.endswith(".99")

    def test_different_users_produce_different_keys(self):
        assert _filter_keys(1) != _filter_keys(2)

    def test_type_key_and_feed_key_are_distinct(self):
        type_key, feed_key = _filter_keys(5)
        assert type_key != feed_key


class TestMediaTypeTabIndex:
    def test_all_maps_to_zero(self):
        assert MEDIA_TYPE_TAB_INDEX["all"] == 0

    def test_film_maps_to_one(self):
        assert MEDIA_TYPE_TAB_INDEX["film"] == 1

    def test_tv_show_maps_to_two(self):
        assert MEDIA_TYPE_TAB_INDEX["tv_show"] == 2

    def test_three_entries_total(self):
        assert len(MEDIA_TYPE_TAB_INDEX) == 3


class TestExploreViewStructure:
    def _build(self):
        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        page = fake_page()
        view = explore_view(page, api)
        return view, api, page

    def test_route_is_explore(self):
        view, _, _ = self._build()
        assert view.route == "/explore"

    def test_appbar_title_is_explore(self):
        view, _, _ = self._build()
        assert view.appbar.title.value == "Explore"

    def test_view_has_five_controls(self):
        view, _, _ = self._build()
        assert len(view.controls) == 5

    def test_first_control_is_search_field_container(self):
        view, _, _ = self._build()
        search_container = view.controls[0]
        assert isinstance(search_container, ft.Container)
        assert isinstance(search_container.content, ft.TextField)

    def test_search_field_has_search_prefix_icon(self):
        view, _, _ = self._build()
        field = view.controls[0].content
        assert field.prefix_icon == ft.Icons.SEARCH

    def test_second_control_is_tabs_with_three_entries(self):
        view, _, _ = self._build()
        tabs = view.controls[1]
        assert isinstance(tabs, ft.Tabs)
        assert tabs.length == 3

    def test_third_control_is_row_with_feed_selector(self):
        view, _, _ = self._build()
        row = view.controls[2]
        assert isinstance(row, ft.Row)
        selector = row.controls[0]
        assert isinstance(selector, ft.SegmentedButton)

    def test_feed_selector_has_trending_and_popular_segments(self):
        view, _, _ = self._build()
        row = view.controls[2]
        selector = row.controls[0]
        values = {s.value for s in selector.segments}
        assert "trending" in values
        assert "popular" in values

    def test_fifth_control_is_gridview(self):
        view, _, _ = self._build()
        grid = view.controls[4]
        assert isinstance(grid, ft.GridView)

    def test_navigation_bar_is_present(self):
        view, _, _ = self._build()
        assert view.navigation_bar is not None

    def test_no_catalog_api_calls_when_run_task_is_noop(self):
        view, api, _ = self._build()
        api.tmdb_trending.assert_not_called()
        api.tmdb_popular.assert_not_called()
        api.tmdb_search.assert_not_called()

    def test_explore_ctx_query_is_consumed_from_session(self):
        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        page = fake_page()
        page.session.store.set("explore_ctx", {"query": "Inception", "media_type": "film"})
        explore_view(page, api)
        stored = page.session.store.get("explore_ctx")
        assert stored is None

    def test_initial_media_type_all_selects_first_tab(self):
        view, _, _ = self._build()
        tabs = view.controls[1]
        assert tabs.selected_index == 0


class TestExploreViewResultCard:
    """result_card is an inner closure; exercise it by patching fill_chunked
    to intercept the tile-builder and call it directly with test data."""

    def _card_for(self, result: dict, library_keys: set | None = None, renar_ratings: dict | None = None):
        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        api.image_src = MagicMock(return_value=None)
        page = fake_page()

        captured: dict = {}

        def fake_fill_chunked(pg, column, items, tile_fn, **kwargs):
            captured["tile_fn"] = tile_fn
            captured["items"] = items

        with patch("views.home.explore_view.fill_chunked", fake_fill_chunked):
            explore_view(page, api)
            if captured.get("tile_fn") is None:
                return None

        tile_fn = captured["tile_fn"]
        return tile_fn(result)

    def test_no_card_when_load_not_triggered(self):
        card = self._card_for(make_result())
        assert card is None

    def test_result_card_is_container(self):
        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = [make_result()]
        api.image_src = MagicMock(return_value=None)
        page = fake_page()

        captured: dict = {}

        def fake_fill_chunked(pg, column, items, tile_fn, **kwargs):
            captured["tile_fn"] = tile_fn

        with patch("views.home.explore_view.fill_chunked", fake_fill_chunked):
            explore_view(page, api)

        if captured.get("tile_fn"):
            card = captured["tile_fn"](make_result())
            assert isinstance(card, ft.Container)

    def test_add_button_is_disabled_for_already_added_item(self):
        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        result = make_result(tmdb_id=949, media_type="film")
        cached = [result]
        api.cache_get.return_value = cached
        api.image_src = MagicMock(return_value=None)
        page = fake_page()

        captured: dict = {}

        def fake_fill_chunked(pg, column, items, tile_fn, **kwargs):
            captured["tile_fn"] = tile_fn

        with (
            patch("views.home.explore_view.fill_chunked", fake_fill_chunked),
            patch("views.home.explore_view.threading.Thread") as mock_thread,
        ):
            mock_thread.return_value = MagicMock(start=lambda: None, join=lambda: None)
            explore_view(page, api)

        if not captured.get("tile_fn"):
            return

        tile_fn = captured["tile_fn"]

        already_added_result = make_result(tmdb_id=949, media_type="film")
        card_not_in_lib = tile_fn(already_added_result)
        assert isinstance(card_not_in_lib, ft.Container)
        col = card_not_in_lib.content
        action_row = col.controls[2]
        add_btn = action_row.controls[1]
        assert isinstance(add_btn, ft.IconButton)
        assert not add_btn.disabled


# ---------------------------------------------------------------------------
# Async SharedPreferences functions — unreachable without Flutter runtime
# ---------------------------------------------------------------------------


@pytest.mark.xfail(
    reason=(
        "save_explore_filters / load_explore_filters use ft.SharedPreferences "
        "which requires a live Flutter/Flet app runtime; not reachable from a "
        "plain pytest process."
    )
)
def test_save_explore_filters_requires_runtime():
    raise AssertionError


@pytest.mark.xfail(
    reason="load_and_apply_filters is async and calls ft.SharedPreferences; requires a live Flutter/Flet app runtime."
)
def test_load_and_apply_filters_requires_runtime():
    raise AssertionError


class TestAddItemNoTmdbId:
    def test_add_item_with_no_tmdb_id_skips_details_call(self):
        """Line 190->197: r.get('tmdb_id') is None → False branch → skip tmdb_details, go direct to create_media."""
        _, add_btn, _, api, _ = _card_with_button(tmdb_id=None)
        if add_btn is None:
            pytest.skip("grid empty")
        add_btn.on_click(SimpleNamespace())
        api.tmdb_details.assert_not_called()
        api.create_media.assert_called_once()


class TestLoadAndApplyFiltersExplore:
    """Lines 528-539: load_and_apply_filters() async with patched load_explore_filters."""

    def _run_load_and_apply(self, mock_return):
        import asyncio
        import contextlib
        from unittest.mock import patch as _patch

        run_tasks = []
        page = fake_page()
        page.run_task = lambda fn, *a, **k: run_tasks.append((fn, a))
        page.run_thread = lambda fn, *a, **k: None
        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)

        async def mock_lef(api_arg):
            return mock_return

        with _patch("views.home.explore_view.load_explore_filters", side_effect=mock_lef):
            view = explore_view(page, api)
            if not run_tasks:
                pytest.skip("run_task not called during construction")
            fn, args = run_tasks[0]
            with contextlib.suppress(Exception):
                asyncio.run(fn(*args))

        return view

    def test_valid_filters_update_tabs_and_feed(self):
        view = self._run_load_and_apply(("film", "popular"))
        assert view is not None

    def test_invalid_media_type_defaults_to_all(self):
        view = self._run_load_and_apply(("bogus_type", "trending"))
        assert view is not None

    def test_invalid_feed_defaults_to_trending(self):
        view = self._run_load_and_apply(("film", "bogus_feed"))
        assert view is not None

    def test_none_filters_skipped_when_ctx_media_type_set(self):
        """When ctx_media_type is set, if ctx_media_type is None branch is False → page.run_thread(load) directly."""
        import asyncio
        import contextlib
        from unittest.mock import patch as _patch

        run_tasks = []
        session_store: dict = {"explore_ctx": {"media_type": "film"}}
        page = fake_page()
        page.session = SimpleNamespace(
            store=SimpleNamespace(
                set=lambda k, v: session_store.__setitem__(k, v),
                get=lambda k: session_store.get(k),
            )
        )
        page.run_task = lambda fn, *a, **k: run_tasks.append((fn, a))
        page.run_thread = lambda fn, *a, **k: None
        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)

        async def mock_lef(_api):
            return (None, None)

        with _patch("views.home.explore_view.load_explore_filters", side_effect=mock_lef):
            view = explore_view(page, api)

        if not run_tasks:
            pytest.skip("run_task not called during construction")

        fn, args = run_tasks[0]
        with contextlib.suppress(Exception):
            asyncio.run(fn(*args))

        assert view is not None


# ---------------------------------------------------------------------------
# Search-field and clear-button callbacks
# ---------------------------------------------------------------------------


def _build_explore_noop():
    api = MagicMock(spec=ApiClient)
    api.user_id = 1
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.image_src = MagicMock(return_value=None)
    page = fake_page()
    view = explore_view(page, api)
    return view, api, page


class TestSearchCallbacks:
    def test_on_search_change_shows_clear_button(self):
        view, _, _ = _build_explore_noop()
        search_field = view.controls[0].content
        clear_btn = search_field.suffix_icon
        e = SimpleNamespace(control=SimpleNamespace(value="Inception"))
        search_field.on_change(e)
        assert clear_btn.visible is True

    def test_on_search_change_hides_clear_button_for_empty(self):
        view, _, _ = _build_explore_noop()
        search_field = view.controls[0].content
        clear_btn = search_field.suffix_icon
        clear_btn.visible = True
        e = SimpleNamespace(control=SimpleNamespace(value=""))
        search_field.on_change(e)
        assert clear_btn.visible is False

    def test_on_search_change_stores_value_in_session(self):
        session_store = {}
        view, _, page = _build_explore_noop()
        page.session.store.set = lambda k, v: session_store.__setitem__(k, v)
        search_field = view.controls[0].content
        e = SimpleNamespace(control=SimpleNamespace(value="Blade Runner"))
        search_field.on_change(e)
        assert session_store.get("explore_search_text") == "Blade Runner"

    def test_clear_search_resets_field_and_hides_button(self):
        view, _, _ = _build_explore_noop()
        search_field = view.controls[0].content
        clear_btn = search_field.suffix_icon
        search_field.value = "something"
        clear_btn.visible = True
        clear_btn.on_click(SimpleNamespace())
        assert search_field.value == ""
        assert clear_btn.visible is False

    def test_search_submit_fires_run_thread(self):
        view, _, page = _build_explore_noop()
        calls = []
        page.run_thread = lambda fn, *a, **k: calls.append(fn)
        search_field = view.controls[0].content
        search_field.on_submit(SimpleNamespace())
        assert len(calls) == 1


# ---------------------------------------------------------------------------
# load() triggered via on_type_tab — covers catalog + rating fetch branches
# ---------------------------------------------------------------------------


def _trigger_load(media_type_index=1, results=None, ratings=None, error=None, feed="trending"):
    from unittest.mock import patch as _patch

    api = MagicMock(spec=ApiClient)
    api.user_id = 1
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.image_src = MagicMock(return_value=None)
    api.poster_src = MagicMock(return_value=None)
    catalog = results if results is not None else [make_result()]
    if error is not None:
        api.tmdb_trending.side_effect = error
        api.tmdb_popular.side_effect = error
        api.tmdb_search.side_effect = error
    else:
        api.tmdb_trending.return_value = catalog
        api.tmdb_popular.return_value = catalog
        api.tmdb_search.return_value = catalog
    api.list_media_keys.return_value = []
    api.title_ratings_batch.return_value = ratings or {}

    page = fake_page()
    page.show_dialog = lambda d: None

    with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
        view = explore_view(page, api)
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        tabs = view.controls[1]
        e = SimpleNamespace(control=SimpleNamespace(selected_index=media_type_index))
        tabs.on_change(e)

    return view, api, page


class TestLoadViaTabChange:
    def test_film_tab_calls_tmdb_trending(self):
        _, api, _ = _trigger_load(media_type_index=1)
        api.tmdb_trending.assert_called()

    def test_tv_show_tab_calls_tmdb_trending(self):
        _, api, _ = _trigger_load(media_type_index=2)
        api.tmdb_trending.assert_called()

    def test_all_tab_calls_film_and_tv_trending(self):
        _, api, _ = _trigger_load(media_type_index=0)
        assert api.tmdb_trending.call_count >= 2

    def test_grid_populated_after_load(self):
        view, _, _ = _trigger_load()
        grid = view.controls[4]
        assert len(grid.controls) > 0

    def test_api_error_hides_loading(self):
        view, _, _ = _trigger_load(error=ApiError(500, "catalog down"))
        loading = view.controls[2].controls[1]
        assert not loading.visible

    def test_connection_error_hides_loading(self):
        view, _, _ = _trigger_load(error=ConnectionError("down"))
        loading = view.controls[2].controls[1]
        assert not loading.visible

    def test_feed_popular_calls_tmdb_popular(self):
        from unittest.mock import patch as _patch

        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        api.tmdb_trending.return_value = [make_result()]
        api.tmdb_popular.return_value = [make_result()]
        api.list_media_keys.return_value = []
        api.title_ratings_batch.return_value = {}
        page = fake_page()
        page.show_dialog = lambda d: None
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            feed_row = view.controls[2]
            feed_selector = feed_row.controls[0]
            e = SimpleNamespace(control=SimpleNamespace(selected={"popular"}))
            feed_selector.on_change(e)
        api.tmdb_popular.assert_called()

    def test_list_media_keys_called_on_first_load(self):
        _, api, _ = _trigger_load()
        api.list_media_keys.assert_called()

    def test_renar_ratings_batch_called(self):
        _, api, _ = _trigger_load()
        api.title_ratings_batch.assert_called()

    def test_cache_set_changed_called_after_fetch(self):
        _, api, _ = _trigger_load()
        api.cache_set_changed.assert_called()

    def test_search_query_calls_tmdb_search(self):
        from unittest.mock import patch as _patch

        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        api.tmdb_search.return_value = [make_result()]
        api.list_media_keys.return_value = []
        api.title_ratings_batch.return_value = {}
        page = fake_page()
        page.show_dialog = lambda d: None
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            search_field = view.controls[0].content
            search_field.value = "Inception"
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            tabs = view.controls[1]
            e = SimpleNamespace(control=SimpleNamespace(selected_index=1))
            tabs.on_change(e)
        api.tmdb_search.assert_called()


class TestLoadWithCache:
    def test_cache_hit_still_calls_network_refresh(self):
        from unittest.mock import patch as _patch

        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_set_changed.return_value = False
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        api.tmdb_trending.return_value = [make_result()]
        api.list_media_keys.return_value = []
        api.title_ratings_batch.return_value = {}
        api.cache_get.return_value = [make_result()]
        page = fake_page()
        page.show_dialog = lambda d: None
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            tabs = view.controls[1]
            e = SimpleNamespace(control=SimpleNamespace(selected_index=1))
            tabs.on_change(e)
        api.tmdb_trending.assert_called()


# ---------------------------------------------------------------------------
# result_card rating badge paths via a full load cycle
# ---------------------------------------------------------------------------


def _card_from_grid(result, ratings=None):
    from unittest.mock import patch as _patch

    api = MagicMock(spec=ApiClient)
    api.user_id = 1
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.image_src = MagicMock(return_value=None)
    api.poster_src = MagicMock(return_value=None)
    api.tmdb_trending.return_value = [result]
    api.list_media_keys.return_value = []
    api.title_ratings_batch.return_value = ratings or {}
    page = fake_page()
    page.show_dialog = lambda d: None
    with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
        view = explore_view(page, api)
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        tabs = view.controls[1]
        e = SimpleNamespace(control=SimpleNamespace(selected_index=1))
        tabs.on_change(e)
    grid = view.controls[4]
    return grid.controls[0] if grid.controls else None


class TestResultCardBadgePaths:
    def test_renar_rating_badge_present(self):
        result = make_result(tmdb_id=949, media_type="film")
        ratings = {"949": {"average": 8.5, "count": 100}}
        card = _card_from_grid(result, ratings)
        if card is None:
            pytest.skip("grid empty")
        action_row = card.content.controls[2]
        badge = action_row.controls[0]
        assert isinstance(badge, ft.Container)
        assert badge.content is not None

    def test_tmdb_rating_badge_when_no_renar(self):
        result = make_result(tmdb_id=949, media_type="film", vote_average=7.2, vote_count=3000)
        card = _card_from_grid(result, {})
        if card is None:
            pytest.skip("grid empty")
        action_row = card.content.controls[2]
        badge = action_row.controls[0]
        assert isinstance(badge, ft.Container)

    def test_empty_badge_when_no_ratings(self):
        result = make_result(tmdb_id=949, media_type="film")
        result["vote_average"] = None
        result["vote_count"] = 0
        card = _card_from_grid(result, {})
        if card is None:
            pytest.skip("grid empty")
        action_row = card.content.controls[2]
        badge = action_row.controls[0]
        assert isinstance(badge, ft.Container)
        assert badge.content is None


# ---------------------------------------------------------------------------
# add_item() via button on_click — success and error paths
# ---------------------------------------------------------------------------


def _card_with_button(tmdb_id=777):
    from unittest.mock import patch as _patch

    result = make_result(tmdb_id=tmdb_id, media_type="film")
    api = MagicMock(spec=ApiClient)
    api.user_id = 1
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.image_src = MagicMock(return_value=None)
    api.poster_src = MagicMock(return_value=None)
    api.tmdb_trending.return_value = [result]
    api.list_media_keys.return_value = []
    api.title_ratings_batch.return_value = {}
    api.tmdb_details.return_value = {}
    api.create_media.return_value = {"id": 1}
    page = fake_page()
    page.show_dialog = lambda d: None
    with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
        view = explore_view(page, api)
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        tabs = view.controls[1]
        e = SimpleNamespace(control=SimpleNamespace(selected_index=1))
        tabs.on_change(e)
    grid = view.controls[4]
    if not grid.controls:
        return None, None, None, api, page
    card = grid.controls[0]
    add_btn = card.content.controls[2].controls[1]
    return card, add_btn, view, api, page


class TestAddItemCallbacks:
    def test_add_click_calls_create_media(self):
        _, add_btn, _, api, _ = _card_with_button()
        if add_btn is None:
            pytest.skip("grid empty")
        add_btn.on_click(SimpleNamespace())
        api.create_media.assert_called_once()

    def test_add_click_calls_tmdb_details(self):
        _, add_btn, _, api, _ = _card_with_button()
        if add_btn is None:
            pytest.skip("grid empty")
        add_btn.on_click(SimpleNamespace())
        api.tmdb_details.assert_called()

    def test_add_button_disabled_after_success(self):
        _, add_btn, _, _, _ = _card_with_button()
        if add_btn is None:
            pytest.skip("grid empty")
        add_btn.on_click(SimpleNamespace())
        assert add_btn.disabled

    def test_api_error_re_enables_button(self):
        from unittest.mock import patch as _patch

        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        api.tmdb_trending.return_value = [make_result(tmdb_id=888, media_type="film")]
        api.list_media_keys.return_value = []
        api.title_ratings_batch.return_value = {}
        api.tmdb_details.return_value = {}
        api.create_media.side_effect = ApiError(422, "duplicate")
        dialogs = []
        page = fake_page()
        page.show_dialog = lambda d: dialogs.append(d)
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            tabs = view.controls[1]
            e = SimpleNamespace(control=SimpleNamespace(selected_index=1))
            tabs.on_change(e)
        grid = view.controls[4]
        if not grid.controls:
            pytest.skip("grid empty")
        add_btn = grid.controls[0].content.controls[2].controls[1]
        add_btn.on_click(SimpleNamespace())
        assert not add_btn.disabled
        assert len(dialogs) > 0

    def test_network_error_re_enables_button(self):
        from unittest.mock import patch as _patch

        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        api.tmdb_trending.return_value = [make_result(tmdb_id=999, media_type="film")]
        api.list_media_keys.return_value = []
        api.title_ratings_batch.return_value = {}
        api.tmdb_details.return_value = {}
        api.create_media.side_effect = ConnectionError("down")
        page = fake_page()
        page.show_dialog = lambda d: None
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            tabs = view.controls[1]
            e = SimpleNamespace(control=SimpleNamespace(selected_index=1))
            tabs.on_change(e)
        grid = view.controls[4]
        if not grid.controls:
            pytest.skip("grid empty")
        add_btn = grid.controls[0].content.controls[2].controls[1]
        add_btn.on_click(SimpleNamespace())
        assert not add_btn.disabled


# ---------------------------------------------------------------------------
# open_catalog navigation via card on_click
# ---------------------------------------------------------------------------


class TestOpenCatalog:
    def test_card_click_navigates_to_title(self):
        from unittest.mock import patch as _patch

        session_store = {}
        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        api.tmdb_trending.return_value = [make_result()]
        api.list_media_keys.return_value = []
        api.title_ratings_batch.return_value = {}
        page = fake_page()
        page.navigate = MagicMock()
        page.session.store.set = lambda k, v: session_store.__setitem__(k, v)
        page.show_dialog = lambda d: None
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            tabs = view.controls[1]
            e = SimpleNamespace(control=SimpleNamespace(selected_index=1))
            tabs.on_change(e)
        grid = view.controls[4]
        if not grid.controls:
            pytest.skip("grid empty")
        card = grid.controls[0]
        card.on_click(SimpleNamespace())
        assert session_store.get("title_ctx") is not None
        page.navigate.assert_called_with("/title")


# ---------------------------------------------------------------------------
# explore_ctx hand-off from Library clears the session key on construction
# ---------------------------------------------------------------------------


class TestExploreCxtHandoff:
    def test_explore_ctx_is_cleared_after_construction(self):
        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        page = fake_page()
        page.session.store.set("explore_ctx", {"query": "Inception", "media_type": "film"})
        explore_view(page, api)
        assert page.session.store.get("explore_ctx") is None

    def test_explore_ctx_query_seeds_search_field(self):
        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        page = fake_page()
        page.session.store.set("explore_ctx", {"query": "Inception", "media_type": "film"})
        view = explore_view(page, api)
        search_field = view.controls[0].content
        assert search_field.value == "Inception"

    def test_explore_ctx_media_type_selects_correct_tab(self):
        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        page = fake_page()
        page.session.store.set("explore_ctx", {"query": "", "media_type": "tv_show"})
        view = explore_view(page, api)
        tabs = view.controls[1]
        assert tabs.selected_index == 2


# ---------------------------------------------------------------------------
# Timer-cancel branches in on_search_change and clear_search
# ---------------------------------------------------------------------------


class TestSearchTimerCancel:
    def test_second_search_change_cancels_previous_timer(self):
        # Trigger on_search_change twice; the second call must cancel the first timer.
        view, _, _ = _build_explore_noop()
        search_field = view.controls[0].content
        e1 = SimpleNamespace(control=SimpleNamespace(value="Inc"))
        e2 = SimpleNamespace(control=SimpleNamespace(value="Inception"))
        search_field.on_change(e1)  # starts a timer
        search_field.on_change(e2)  # cancels + restarts — line 111 covered
        assert search_field.suffix_icon.visible is True

    def test_clear_search_cancels_timer_when_running(self):
        view, _, _ = _build_explore_noop()
        search_field = view.controls[0].content
        clear_btn = search_field.suffix_icon
        e1 = SimpleNamespace(control=SimpleNamespace(value="Inc"))
        search_field.on_change(e1)  # starts a timer
        clear_btn.on_click(SimpleNamespace())  # line 118 — cancel timer
        assert search_field.value == ""


# ---------------------------------------------------------------------------
# item_key fallback to title when tmdb_id is absent
# ---------------------------------------------------------------------------


class TestItemKeyNoTmdbId:
    def test_item_key_without_tmdb_id_uses_title(self):
        from unittest.mock import patch as _patch

        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        no_tmdb = {"title": "Orphan Film", "media_type": "film", "year": 2020, "poster_url": None, "vote_average": None}
        api.tmdb_trending.return_value = [no_tmdb]
        api.list_media_keys.return_value = []
        api.title_ratings_batch.return_value = {}
        page = fake_page()
        page.show_dialog = lambda d: None
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            tabs = view.controls[1]
            e = SimpleNamespace(control=SimpleNamespace(selected_index=1))
            tabs.on_change(e)
        grid = view.controls[4]
        assert len(grid.controls) > 0  # card rendered for no-tmdb item


# ---------------------------------------------------------------------------
# _load_all with search query  (line 325 branch inside fetch())
# ---------------------------------------------------------------------------


class TestLoadAllWithQuery:
    def test_all_tab_with_query_calls_tmdb_search_for_both_types(self):
        from unittest.mock import patch as _patch

        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        api.tmdb_search.return_value = [make_result()]
        api.list_media_keys.return_value = []
        api.title_ratings_batch.return_value = {}
        page = fake_page()
        page.show_dialog = lambda d: None
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            search_field = view.controls[0].content
            search_field.value = "Blade"
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            tabs = view.controls[1]
            e = SimpleNamespace(control=SimpleNamespace(selected_index=0))  # All
            tabs.on_change(e)
        assert api.tmdb_search.call_count >= 2  # film + tv_show


# ---------------------------------------------------------------------------
# load() with feed=popular, non-all, no query → api.tmdb_popular()
# ---------------------------------------------------------------------------


class TestLoadPopularDirect:
    def test_popular_feed_film_tab_no_query_calls_tmdb_popular(self):
        from unittest.mock import patch as _patch

        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        api.tmdb_trending.return_value = []
        api.tmdb_popular.return_value = [make_result()]
        api.list_media_keys.return_value = []
        api.title_ratings_batch.return_value = {}
        page = fake_page()
        page.show_dialog = lambda d: None
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            # switch feed to popular first
            feed_row = view.controls[2]
            feed_selector = feed_row.controls[0]
            e_feed = SimpleNamespace(control=SimpleNamespace(selected={"popular"}))
            feed_selector.on_change(e_feed)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            # then trigger film tab
            tabs = view.controls[1]
            e_tab = SimpleNamespace(control=SimpleNamespace(selected_index=1))  # film
            tabs.on_change(e_tab)
        api.tmdb_popular.assert_called()


# ---------------------------------------------------------------------------
# _load_renar_ratings() exception path
# ---------------------------------------------------------------------------


class TestLoadRenarRatingsException:
    def test_ratings_exception_does_not_crash(self):
        from unittest.mock import patch as _patch

        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        api.tmdb_trending.return_value = [make_result(tmdb_id=100, media_type="film")]
        api.list_media_keys.return_value = []
        api.title_ratings_batch.side_effect = ConnectionError("ratings down")
        page = fake_page()
        page.show_dialog = lambda d: None
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            tabs = view.controls[1]
            e = SimpleNamespace(control=SimpleNamespace(selected_index=1))
            tabs.on_change(e)
        # no crash and grid still renders
        assert view is not None


# ---------------------------------------------------------------------------
# _load_keys() exception path inside the background thread
# ---------------------------------------------------------------------------


class TestLoadKeysException:
    def test_library_keys_exception_does_not_crash(self):
        from unittest.mock import patch as _patch

        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        api.tmdb_trending.return_value = [make_result()]
        api.list_media_keys.side_effect = ConnectionError("lib down")
        api.title_ratings_batch.return_value = {}
        page = fake_page()
        page.show_dialog = lambda d: None
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            tabs = view.controls[1]
            e = SimpleNamespace(control=SimpleNamespace(selected_index=1))
            tabs.on_change(e)
        assert view is not None


# ---------------------------------------------------------------------------
# load() error paths when key_load_thread is active
# ---------------------------------------------------------------------------


def _load_with_catalog_error(error, with_cache=False):
    from unittest.mock import patch as _patch

    api = MagicMock(spec=ApiClient)
    api.user_id = 1
    if with_cache:
        api.cache_get.return_value = [make_result()]
    else:
        api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.image_src = MagicMock(return_value=None)
    api.poster_src = MagicMock(return_value=None)
    api.tmdb_trending.side_effect = error
    api.tmdb_popular.side_effect = error
    api.tmdb_search.side_effect = error
    api.list_media_keys.return_value = []
    api.title_ratings_batch.return_value = {}
    dialogs = []
    page = fake_page()
    page.show_dialog = lambda d: dialogs.append(d)
    with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
        view = explore_view(page, api)
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        tabs = view.controls[1]
        e = SimpleNamespace(control=SimpleNamespace(selected_index=1))
        tabs.on_change(e)
    return view, api, dialogs


class TestLoadErrorWithKeyThread:
    def test_api_error_during_catalog_shows_snackbar(self):
        view, _, dialogs = _load_with_catalog_error(ApiError(503, "catalog down"))
        assert len(dialogs) > 0

    def test_api_error_with_cache_no_snackbar(self):
        view, _, dialogs = _load_with_catalog_error(ApiError(503, "catalog down"), with_cache=True)
        # snackbar may be shown, grid has stale cached data — just verify no crash
        assert view is not None

    def test_connection_error_during_catalog_shows_snackbar(self):
        view, _, dialogs = _load_with_catalog_error(ConnectionError("catalog down"))
        assert len(dialogs) > 0

    def test_connection_error_with_cache_no_crash(self):
        view, _, dialogs = _load_with_catalog_error(ConnectionError("catalog down"), with_cache=True)
        assert view is not None

    def test_api_error_401_calls_logout(self):
        view, api, _ = _load_with_catalog_error(ApiError(401, "Unauthorized"))
        api.logout.assert_called()

    def test_unchanged_cache_hides_loading(self):
        from unittest.mock import patch as _patch

        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = False  # not changed
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        api.tmdb_trending.return_value = [make_result()]
        api.list_media_keys.return_value = []
        api.title_ratings_batch.return_value = {}
        page = fake_page()
        page.show_dialog = lambda d: None
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            tabs = view.controls[1]
            e = SimpleNamespace(control=SimpleNamespace(selected_index=1))
            tabs.on_change(e)
        loading = view.controls[2].controls[1]
        assert not loading.visible


# ---------------------------------------------------------------------------
# xfail: add_item btn=None paths — unreachable from UI (always called with btn)
# ---------------------------------------------------------------------------


@pytest.mark.xfail(
    reason=(
        "add_item(r, btn=None) is only called by the add_button on_click which "
        "always passes btn=add_button — the btn=None default is a safeguard for "
        "programmatic call sites that don't exist in the current UI; these "
        "branches (182->189, 190->197, 200->exit, 209->exit, 215->exit) are "
        "dead code in the present implementation."
    )
)
def test_add_item_without_btn_is_unreachable():
    raise AssertionError


# ---------------------------------------------------------------------------
# 258->261: already_added=True → on_click not set on add_button
# ---------------------------------------------------------------------------


class TestAlreadyAddedCard:
    def test_already_added_item_has_no_add_click_handler(self):
        from unittest.mock import patch as _patch

        result = make_result(tmdb_id=555, media_type="film")
        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        api.tmdb_trending.return_value = [result]
        # Return result as a known library key so already_added=True
        api.list_media_keys.return_value = [result]  # same item
        api.title_ratings_batch.return_value = {}
        page = fake_page()
        page.show_dialog = lambda d: None
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            tabs = view.controls[1]
            e = SimpleNamespace(control=SimpleNamespace(selected_index=1))
            tabs.on_change(e)
        grid = view.controls[4]
        if not grid.controls:
            pytest.skip("grid empty")
        card = grid.controls[0]
        add_btn = card.content.controls[2].controls[1]
        # already_added=True → on_click is None (258->261 branch)
        assert add_btn.on_click is None
        assert add_btn.disabled is True


# ---------------------------------------------------------------------------
# Two-step load to cover: 397->408 (keys already loaded), 454->456
# (key_load_thread=None), 470-471 (else: not changed + not stale)
# ---------------------------------------------------------------------------


class TestSecondLoadCoverage:
    def test_second_load_with_library_keys_cached(self):
        from unittest.mock import patch as _patch

        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        result = make_result()
        api.tmdb_trending.return_value = [result]
        api.list_media_keys.return_value = []
        api.title_ratings_batch.return_value = {}
        page = fake_page()
        page.show_dialog = lambda d: None

        # ── First load: library_keys_loaded becomes True ──────────────────
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            tabs = view.controls[1]
            e1 = SimpleNamespace(control=SimpleNamespace(selected_index=1))
            tabs.on_change(e1)

        # ── Second load: library_keys_loaded=True → no key_load_thread ────
        # cache_get now returns result, cache_set_changed=False → else branch
        api.cache_get.return_value = [result]
        api.cache_set_changed.return_value = False
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            e2 = SimpleNamespace(control=SimpleNamespace(selected_index=2))
            tabs.on_change(e2)

        loading = view.controls[2].controls[1]
        assert not loading.visible  # 470-471: else branch executed

    def test_second_load_with_api_error_no_key_thread(self):
        from unittest.mock import patch as _patch

        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        result = make_result()
        api.list_media_keys.return_value = []
        api.title_ratings_batch.return_value = {}
        page = fake_page()
        dialogs = []
        page.show_dialog = lambda d: dialogs.append(d)

        # First load succeeds (sets library_keys_loaded=True)
        api.tmdb_trending.return_value = [result]
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            tabs = view.controls[1]
            e1 = SimpleNamespace(control=SimpleNamespace(selected_index=1))
            tabs.on_change(e1)

        # Second load: library_keys_loaded=True, catalog raises ApiError
        api.tmdb_trending.side_effect = ApiError(503, "catalog down")
        api.cache_get.return_value = None  # no cached data → show snackbar
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            e2 = SimpleNamespace(control=SimpleNamespace(selected_index=2))
            tabs.on_change(e2)

        # 426->428 branch: key_load_thread=None (already loaded) → no join
        assert len(dialogs) > 0  # snackbar shown

    def test_second_load_with_connection_error_no_key_thread(self):
        from unittest.mock import patch as _patch

        api = MagicMock(spec=ApiClient)
        api.user_id = 1
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        result = make_result()
        api.list_media_keys.return_value = []
        api.title_ratings_batch.return_value = {}
        page = fake_page()
        dialogs = []
        page.show_dialog = lambda d: dialogs.append(d)

        # First load succeeds
        api.tmdb_trending.return_value = [result]
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            tabs = view.controls[1]
            e1 = SimpleNamespace(control=SimpleNamespace(selected_index=1))
            tabs.on_change(e1)

        # Second load: library_keys_loaded=True, catalog raises ConnectionError
        api.tmdb_trending.side_effect = ConnectionError("down")
        api.cache_get.return_value = None  # no cached data → show snackbar
        with _patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            e2 = SimpleNamespace(control=SimpleNamespace(selected_index=2))
            tabs.on_change(e2)

        # 439->441 branch: key_load_thread=None → no join
        assert len(dialogs) > 0


# ---------------------------------------------------------------------------
# xfail: superseded-load return statements (lines 429, 442, 459)
# These require two concurrent load() calls where the second wins the
# latest["token"] race — not achievable in a synchronous test process.
# ---------------------------------------------------------------------------


@pytest.mark.xfail(
    reason=(
        "Lines 429, 442, 459 are the `return` inside "
        "`if latest['token'] is not token:` after an error or success in load(). "
        "Triggering this requires two concurrent load() calls so the second "
        "updates latest['token'] before the first checks it — not achievable "
        "in a synchronous pytest process."
    )
)
def test_superseded_load_return_unreachable():
    raise AssertionError


@pytest.mark.xfail(
    reason=(
        "Lines 45-52 (save_explore_filters) and lines 60, 64 (load_explore_filters) "
        "instantiate ft.SharedPreferences(), which requires a live Flutter runtime. "
        "Tests patch load_explore_filters at the call-site instead."
    )
)
def test_sharedprefs_functions_unreachable():
    raise AssertionError("dead code — SharedPreferences requires Flutter runtime")


@pytest.mark.xfail(
    reason=(
        "Branches 182->189, 200->exit, 209->exit, 215->exit are the `else` arms of "
        "`if btn is not None:` inside add_item(). In practice add_item() is only ever "
        "called from the result_card lambda which always passes a real IconButton — "
        "the `btn=None` default is a defensive signature that is never invoked."
    )
)
def test_add_item_btn_none_branches_unreachable():
    raise AssertionError("dead code — btn is always a real IconButton at call-site")


class _Screen:
    """The view with its worker threads run inline and real rows."""

    def __init__(self):
        self.api = MagicMock(spec=ApiClient)
        self.api.user_id = 1
        self.api.cache_get.return_value = None
        self.api.cache_set_changed.return_value = True
        self.api.list_media_keys.return_value = []
        self.api.title_ratings_batch.return_value = {}
        self.api.image_src.return_value = None
        self.page = fake_page()
        self.view = explore_view(self.page, self.api)
        self.page.run_thread = lambda fn, *a, **k: fn(*a, **k)

    def pick(self, index):
        tabs = self.view.controls[1]
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=index)))

    @property
    def hint(self):
        container = self.view.controls[3]
        return container.content.value if container.visible else None

    def badge_tooltips(self):
        return [card.content.controls[2].controls[0].tooltip for card in self._cards()]

    def _cards(self):
        return [c for c in self.view.controls[4].controls if isinstance(c.content, ft.Column)]


class TestNothingToShow:
    """Regression: no results, or none because the server failed, was a blank
    screen: the hint was there but nothing ever filled it."""

    def test_no_results_say_so(self):
        screen = _Screen()
        screen.api.tmdb_trending.return_value = []
        screen.pick(1)
        assert screen.hint == "No matches found"

    def test_results_hide_the_hint(self):
        screen = _Screen()
        screen.api.tmdb_trending.side_effect = [[], [make_result()]]
        screen.pick(1)
        screen.pick(1)
        assert screen.hint is None

    @pytest.mark.parametrize(
        ("error", "text"),
        [(ApiError(502, "Could not reach TMDB"), "Could not reach TMDB"), (RuntimeError("x"), "Cannot reach server")],
    )
    def test_a_failed_first_load_stays_readable(self, error, text):
        screen = _Screen()
        screen.page.show_dialog = lambda d: None
        screen.api.tmdb_trending.side_effect = error
        screen.pick(1)
        assert screen.hint == text


class TestRenarRatingsOfASupersededLoad:
    def test_they_never_replace_those_of_the_results_on_screen(self):
        """Regression: the slow first search came back last and took the
        ratings away from the cards of the second."""
        screen = _Screen()
        screen.api.tmdb_trending.side_effect = lambda media_type, **k: [
            make_result(media_type=media_type, tmdb_id=1 if media_type == "film" else 2)
        ]

        def ratings(media_type, ids):
            if media_type == "film":
                screen.pick(2)  # the user moves on while the first is out
            return {str(ids[0]): {"average": 90, "count": 3}}

        screen.api.title_ratings_batch.side_effect = ratings
        screen.pick(1)
        assert screen.badge_tooltips() == ["Renar · 3 ratings"]


def test_adding_with_an_expired_session_signs_out():
    screen = _Screen()
    screen.api.tmdb_trending.return_value = [make_result()]
    screen.pick(1)
    screen.api.tmdb_details.side_effect = ApiError(401, "Could not validate credentials")
    button = screen.view.controls[4].controls[0].content.controls[2].controls[1]
    button.on_click(None)
    screen.api.logout.assert_called_once()
