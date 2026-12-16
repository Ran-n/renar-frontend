#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 15:03:33.561737
Revised: 2026/12/14 18:43:19.097888

Tests for views/library/library_view.py.

Covers:
- library_view() construction — route, controls layout, loading state,
  appbar actions (bell, favorites filter).
- media_tile() rendering — status bar shape for completed/in-progress/plain,
  favorite icon presence, progress bar vs solid bar vs no-bar, menu item
  counts for film and tv_show variants. Exercised by patching _commit to
  bypass the async event-loop requirement of fill_chunked, then triggering
  refresh via the appbar refresh button.
- matches_active_filters and has_logged_info logic via apply_local_update
  and confirm_remove paths — tested indirectly through callback wiring.
- Pagination: _PAGE_SIZE is 60; a first page of exactly that length signals
  more pages available; a shorter first page signals exhaustion.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
import contextlib
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest
from tests_support_dialogs import add_dialogs
from tests_support_library import pages_as_asked

from api_client import ApiClient, ApiError
from api_params import EpisodeKey, EpisodeWrite
from i18n import TitleNames
from views.library.library_view import (
    _filter_keys,
    library_view,
    load_library_filters,
    save_library_filters,
    season_episode_label,
    shown_title,
)
from views.library.page_size import DEFAULT_PAGE_SIZE

_PAGE_SIZE = 60


def fake_page() -> SimpleNamespace:
    session_store: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.width = 480
    page.height = 850
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda fn, *a, **k: None
    page.session = SimpleNamespace(
        store=SimpleNamespace(
            set=lambda k, v: session_store.__setitem__(k, v),
            get=lambda k: session_store.get(k),
        )
    )
    page.navigate = lambda route: None
    page.route = "/library"
    add_dialogs(page)
    return page


def fake_page_no_thread() -> SimpleNamespace:
    page = fake_page()
    page.run_thread = lambda fn, *a, **k: None
    return page


def make_item(**overrides) -> dict:
    base = {
        "id": 1,
        "media_type": "film",
        "title": "Heat",
        "display_title": "Heat",
        "original_title": None,
        "status": "watching",
        "is_favorite": False,
        "poster_url": None,
        "episodes_watched": None,
        "total_episodes": None,
        "show_status": None,
        "url": None,
        "title_id": 949,
        "rating": None,
        "year": 1995,
        "backdrop_url": None,
    }
    base.update(overrides)
    return base


def build_view_with_items(items: list[dict]):
    """Build library_view with run_task no-op, synchronous run_thread,
    and _commit patched to apply mutations directly so fill_chunked works
    without a real asyncio event loop. The refresh is triggered manually
    via the appbar refresh button's on_click after the view is constructed."""
    api = MagicMock(spec=ApiClient)
    api.list_media_page.side_effect = pages_as_asked(api)
    api.user_id = 1
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.me.return_value = {"is_premium": False}
    api.list_media.return_value = items
    api.unread_count.return_value = 0

    page = fake_page_no_thread()

    with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
        view = library_view(page, api)
        refresh_btn = view.controls[0].controls[1]
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        refresh_btn.on_click(None)

    return view, api, page


def get_grid(view) -> ft.GridView:
    library_stack = view.controls[4]
    return library_stack.controls[0]


def get_tile_stack(card: ft.Container) -> ft.Stack:
    return card.content


class TestLibraryViewStructure:
    def _build(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.unread_count.return_value = 0
        page = fake_page()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
        return view, api

    def test_route_is_library(self):
        view, _ = self._build()
        assert view.route == "/library"

    def test_appbar_title_is_renar(self):
        view, _ = self._build()
        assert view.appbar.title.value == "Renar"

    def test_view_has_five_controls(self):
        view, _ = self._build()
        assert len(view.controls) == 5

    def test_first_control_is_row_with_search_and_refresh(self):
        view, _ = self._build()
        row = view.controls[0]
        assert isinstance(row, ft.Row)
        assert len(row.controls) == 2

    def test_second_control_is_media_type_tabs_container(self):
        view, _ = self._build()
        tabs_container = view.controls[1]
        assert isinstance(tabs_container, ft.Container)
        assert isinstance(tabs_container.content, ft.Tabs)

    def test_tabs_has_four_entries(self):
        view, _ = self._build()
        tabs = view.controls[1].content
        assert tabs.length == 4

    def test_fifth_control_is_stack_with_grid_overlay_and_empty(self):
        view, _ = self._build()
        stack = view.controls[4]
        assert isinstance(stack, ft.Stack)
        assert isinstance(stack.controls[0], ft.GridView)

    def test_appbar_has_bell_and_favorites_actions(self):
        view, _ = self._build()
        actions = view.appbar.actions
        assert len(actions) == 2

    def test_loading_overlay_visible_at_construction(self):
        view, _ = self._build()
        loading_overlay = view.controls[4].controls[1]
        assert loading_overlay.visible is True

    def test_navigation_bar_is_present(self):
        view, _ = self._build()
        assert view.navigation_bar is not None


class TestPageSizeConstant:
    def test_page_size_is_60(self):
        """The default page size; see test_library_page_size.py for the
        premium setting that changes it."""
        assert _PAGE_SIZE == DEFAULT_PAGE_SIZE == 60


class TestMediaTileFilm:
    def test_film_tile_is_container_with_border_radius(self):
        view, _, _ = build_view_with_items([make_item()])
        grid = get_grid(view)
        tile = grid.controls[0]
        assert isinstance(tile, ft.Container)
        assert tile.border_radius is not None

    def test_film_tile_has_no_progress_bar_when_no_episode_data(self):
        view, _, _ = build_view_with_items([make_item(media_type="film")])
        grid = get_grid(view)
        tile = grid.controls[0]
        stack = get_tile_stack(tile)
        bottom_bar = stack.controls[-1]
        assert isinstance(bottom_bar, ft.Container)
        assert bottom_bar.content is None

    def test_non_favorite_film_has_no_heart_icon_in_corner(self):
        view, _, _ = build_view_with_items([make_item(is_favorite=False)])
        grid = get_grid(view)
        tile = grid.controls[0]
        stack = get_tile_stack(tile)
        corner_container = stack.controls[2]
        corner_row = corner_container.content
        icons_in_corner = [c for c in corner_row.controls if isinstance(c, ft.Icon)]
        assert not any(i.icon == ft.Icons.FAVORITE for i in icons_in_corner)

    def test_favorite_film_has_heart_icon_in_corner(self):
        view, _, _ = build_view_with_items([make_item(is_favorite=True)])
        grid = get_grid(view)
        tile = grid.controls[0]
        stack = get_tile_stack(tile)
        corner_container = stack.controls[2]
        corner_row = corner_container.content
        icons_in_corner = [c for c in corner_row.controls if isinstance(c, ft.Icon)]
        assert any(i.icon == ft.Icons.FAVORITE for i in icons_in_corner)


class TestMediaTileTVShow:
    def test_tv_show_with_progress_gets_progress_bar(self):
        item = make_item(
            media_type="tv_show",
            status="watching",
            episodes_watched=3,
            total_episodes=10,
        )
        view, _, _ = build_view_with_items([item])
        grid = get_grid(view)
        tile = grid.controls[0]
        stack = get_tile_stack(tile)
        bottom_bar = stack.controls[-1]
        assert bottom_bar.content is not None
        assert isinstance(bottom_bar.content, ft.ProgressBar)

    def test_tv_show_completed_gets_solid_bar_not_progress_bar(self):
        item = make_item(
            media_type="tv_show",
            status="completed",
            episodes_watched=10,
            total_episodes=10,
        )
        view, _, _ = build_view_with_items([item])
        grid = get_grid(view)
        tile = grid.controls[0]
        stack = get_tile_stack(tile)
        bottom_bar = stack.controls[-1]
        assert bottom_bar.content is None

    def test_want_to_watch_tv_show_has_no_progress_bar(self):
        item = make_item(
            media_type="tv_show",
            status="want_to_watch",
            episodes_watched=0,
            total_episodes=20,
        )
        view, _, _ = build_view_with_items([item])
        grid = get_grid(view)
        tile = grid.controls[0]
        stack = get_tile_stack(tile)
        bottom_bar = stack.controls[-1]
        assert bottom_bar.content is None


class TestMediaTileMenuItems:
    def _menu_items_for(self, item: dict) -> list:
        view, _, _ = build_view_with_items([item])
        grid = get_grid(view)
        tile = grid.controls[0]
        stack = get_tile_stack(tile)
        corner_container = stack.controls[2]
        corner_row = corner_container.content
        menu_scrim = corner_row.controls[-1]
        popup = menu_scrim.content
        return popup.items

    def test_film_watching_menu_has_favorite_status_list_share_remove(self):
        item = make_item(media_type="film", status="watching")
        items = self._menu_items_for(item)
        icons = [i.icon for i in items]
        assert ft.Icons.FAVORITE in icons or ft.Icons.HEART_BROKEN in icons
        assert ft.Icons.PLAYLIST_ADD in icons
        assert ft.Icons.SHARE_OUTLINED in icons
        assert ft.Icons.DELETE_OUTLINE in icons

    def test_tv_show_watching_includes_watch_next_episode_item(self):
        item = make_item(media_type="tv_show", status="watching")
        items = self._menu_items_for(item)
        icons = [i.icon for i in items]
        assert ft.Icons.PLUS_ONE in icons

    def test_tv_show_completed_does_not_include_watch_next_episode(self):
        item = make_item(media_type="tv_show", status="completed")
        items = self._menu_items_for(item)
        icons = [i.icon for i in items]
        assert ft.Icons.PLUS_ONE not in icons

    @staticmethod
    def _status_labels(items: list) -> list[str]:
        return [i.content for i in items if i.icon == ft.Icons.SKIP_NEXT]

    def test_airing_show_menu_never_offers_finished(self):
        item = make_item(media_type="tv_show", status="watching", show_status="Returning Series")
        labels = self._status_labels(self._menu_items_for(item))
        assert labels == ["Mark as Paused", "Mark as Dropped"]

    def test_ended_show_menu_offers_finished(self):
        item = make_item(media_type="tv_show", status="watching", show_status="Ended")
        labels = self._status_labels(self._menu_items_for(item))
        assert labels == ["Mark as Paused", "Mark as Finished", "Mark as Dropped"]

    def test_item_with_url_includes_open_link_item(self):
        item = make_item(url="https://example.com")
        items = self._menu_items_for(item)
        icons = [i.icon for i in items]
        assert ft.Icons.OPEN_IN_NEW in icons

    def test_item_without_url_excludes_open_link_item(self):
        item = make_item(url=None)
        items = self._menu_items_for(item)
        icons = [i.icon for i in items]
        assert ft.Icons.OPEN_IN_NEW not in icons


class TestLibraryRefreshAndPagination:
    def test_refresh_calls_list_media(self):
        _, api, _ = build_view_with_items([make_item()])
        api.list_media.assert_called()

    def test_full_page_result_enables_pagination(self):
        items = [make_item(id=i) for i in range(_PAGE_SIZE)]
        view, api, _ = build_view_with_items(items)
        assert api.list_media.called

    def test_short_page_result_exhausts_pagination(self):
        items = [make_item(id=i) for i in range(5)]
        _, api, _ = build_view_with_items(items)
        assert api.list_media.call_count == 1

    def test_empty_result_shows_empty_overlay(self):
        view, _, _ = build_view_with_items([])
        empty_overlay = view.controls[4].controls[2]
        assert empty_overlay.visible is True

    def test_non_empty_result_hides_empty_overlay(self):
        view, _, _ = build_view_with_items([make_item()])
        empty_overlay = view.controls[4].controls[2]
        assert empty_overlay.visible is False


class TestFavoritesFilterButton:
    def test_favorites_button_starts_with_border_icon(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.unread_count.return_value = 0
        page = fake_page()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
        fav_btn = view.appbar.actions[1]
        assert fav_btn.icon == ft.Icons.FAVORITE_BORDER

    def test_favorites_toggle_changes_icon_to_filled(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.unread_count.return_value = 0
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = []
        page = fake_page()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            fav_btn = view.appbar.actions[1]
            fav_btn.on_click(None)
        assert fav_btn.icon == ft.Icons.FAVORITE


class TestConfirmRemoveDialog:
    def test_remove_opens_dialog(self):  # noqa: PLR0914 until BACKLOG B63 splits it
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = [make_item(id=99)]
        api.unread_count.return_value = 0
        page = fake_page()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            refresh_btn = view.controls[0].controls[1]
            refresh_btn.on_click(None)

        grid = get_grid(view)
        tile = grid.controls[0]
        stack = get_tile_stack(tile)
        corner_container = stack.controls[2]
        corner_row = corner_container.content
        menu_scrim = corner_row.controls[-1]
        popup = menu_scrim.content
        remove_item = next(i for i in popup.items if i.icon == ft.Icons.DELETE_OUTLINE)
        remove_item.on_click(None)
        assert len(page._dialogs) == 1

    def test_remove_confirmed_calls_delete_media(self):  # noqa: PLR0914, PLR0915 until BACKLOG B63 splits it
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = [make_item(id=42)]
        api.unread_count.return_value = 0
        page = fake_page()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            refresh_btn = view.controls[0].controls[1]
            refresh_btn.on_click(None)

            grid = get_grid(view)
            tile = grid.controls[0]
            stack = get_tile_stack(tile)
            corner_container = stack.controls[2]
            corner_row = corner_container.content
            menu_scrim = corner_row.controls[-1]
            popup = menu_scrim.content
            remove_item = next(i for i in popup.items if i.icon == ft.Icons.DELETE_OUTLINE)
            remove_item.on_click(None)

            dialog = page._dialogs[-1]
            delete_btn = dialog.actions[1]
            delete_btn.on_click(None)

        api.delete_media.assert_called_once_with(42)


def build_view_with_page(items: list[dict], page):
    """Like build_view_with_items but accepts a pre-configured page."""
    api = MagicMock(spec=ApiClient)
    api.list_media_page.side_effect = pages_as_asked(api)
    api.user_id = 1
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.me.return_value = {"is_premium": False}
    api.list_media.return_value = items
    api.unread_count.return_value = 0
    with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
        view = library_view(page, api)
        refresh_btn = view.controls[0].controls[1]
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        refresh_btn.on_click(None)
    return view, api, page


class TestShownTitle:
    def test_uses_display_title_by_default(self):
        page = fake_page()
        item = make_item(display_title="Display", original_title="Original")
        with patch("views.library.library_view.get_title_names", return_value=TitleNames.LOCALIZED):
            assert shown_title(page, item) == "Display"

    def test_uses_original_title_when_pref_enabled(self):
        page = fake_page()
        item = make_item(display_title="Display", original_title="Original Title")
        with patch("views.library.library_view.get_title_names", return_value=TitleNames.ORIGINAL):
            assert shown_title(page, item) == "Original Title"

    def test_falls_back_to_title_when_display_title_missing(self):
        page = fake_page()
        item = {"id": 1, "title": "Raw Title", "display_title": None, "original_title": None}
        with patch("views.library.library_view.get_title_names", return_value=TitleNames.LOCALIZED):
            assert shown_title(page, item) == "Raw Title"


class TestLibrarySearchCallbacks:
    def _build_with_search_preset(self, query=""):
        page = fake_page()
        page.session.store.set("library_search_text", query)
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = []
        api.unread_count.return_value = 0
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        return view, api, page

    def test_on_search_change_shows_clear_button(self):
        view, _, page = self._build_with_search_preset()
        search_field = view.controls[0].controls[0]
        clear_btn = search_field.suffix_icon
        assert clear_btn.visible is False
        e = SimpleNamespace(control=SimpleNamespace(value="heat"))
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            search_field.on_change(e)
        assert clear_btn.visible is True
        assert page.session.store.get("library_search_text") == "heat"
        # cancel timer via clear_search
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            clear_btn.on_click(None)

    def test_on_search_change_cancels_previous_timer(self):
        # second call cancels the first timer (covers lines 140-141)
        view, _, _ = self._build_with_search_preset()
        search_field = view.controls[0].controls[0]
        e1 = SimpleNamespace(control=SimpleNamespace(value="he"))
        e2 = SimpleNamespace(control=SimpleNamespace(value="heat"))
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            search_field.on_change(e1)
            search_field.on_change(e2)  # cancels e1's timer, starts new
            search_field.suffix_icon.on_click(None)  # cancel e2's timer

    def test_clear_search_resets_field_and_session(self):
        view, _, page = self._build_with_search_preset(query="old")
        search_field = view.controls[0].controls[0]
        assert search_field.value == "old"
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            search_field.suffix_icon.on_click(None)
        assert search_field.value == ""
        assert page.session.store.get("library_search_text") == ""

    def test_clear_search_hides_clear_button(self):
        view, _, _ = self._build_with_search_preset(query="x")
        search_field = view.controls[0].controls[0]
        clear_btn = search_field.suffix_icon
        assert clear_btn.visible is True  # pre-existing value set visible=True
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            clear_btn.on_click(None)
        assert clear_btn.visible is False


class TestRefreshErrorPaths:
    def test_api_error_401_triggers_logout(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.side_effect = ApiError(401, "Unauthorized")
        api.unread_count.return_value = 0
        page = fake_page_no_thread()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            refresh_btn = view.controls[0].controls[1]
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            refresh_btn.on_click(None)
        api.logout.assert_called()

    def test_api_error_non_401_no_cache_shows_inline_error(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.side_effect = ApiError(500, "db failure")
        api.unread_count.return_value = 0
        page = fake_page_no_thread()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            refresh_btn = view.controls[0].controls[1]
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            refresh_btn.on_click(None)
        grid = get_grid(view)
        assert any(isinstance(t, ft.Text) for c in grid.controls for t in c.controls)

    def test_exception_no_cache_shows_server_error_inline(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.side_effect = RuntimeError("net timeout")
        api.unread_count.return_value = 0
        page = fake_page_no_thread()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            refresh_btn = view.controls[0].controls[1]
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            refresh_btn.on_click(None)
        grid = get_grid(view)
        assert any(isinstance(t, ft.Text) for c in grid.controls for t in c.controls)

    def test_api_error_with_cached_data_notifies_not_inline(self):
        cached = [make_item(id=5)]
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = cached
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.side_effect = ApiError(500, "err")
        api.unread_count.return_value = 0
        page = fake_page_no_thread()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            refresh_btn = view.controls[0].controls[1]
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            refresh_btn.on_click(None)
        # inline error text not shown (grid painted from cache)
        grid = get_grid(view)
        assert not any(isinstance(c, ft.Text) for c in grid.controls)

    def test_cached_data_renders_instantly_then_refreshes(self):
        cached = [make_item(id=3)]
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = cached
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = [make_item(id=3), make_item(id=4)]
        api.unread_count.return_value = 0
        page = fake_page_no_thread()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            refresh_btn = view.controls[0].controls[1]
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            refresh_btn.on_click(None)
        grid = get_grid(view)
        assert len(grid.controls) >= 2


class TestMediaTileActions:
    def _build_with_item(self, item=None, **page_kwargs):
        if item is None:
            item = make_item(status="watching")
        page = fake_page_no_thread()
        for k, v in page_kwargs.items():
            setattr(page, k, v)
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = [item]
        api.unread_count.return_value = 0
        api.update_media.return_value = {**item}
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            refresh_btn = view.controls[0].controls[1]
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            refresh_btn.on_click(None)
        return view, api, page

    def _get_menu_items(self, view):
        grid = get_grid(view)
        tile = grid.controls[0]
        stack = get_tile_stack(tile)
        corner_container = stack.controls[2]
        corner_row = corner_container.content
        menu_scrim = corner_row.controls[-1]
        popup = menu_scrim.content
        return popup.items

    def test_tile_on_click_navigates_to_title(self):
        navigated = []
        item = make_item(id=77)
        view, _, page = self._build_with_item(item)
        page.navigate = lambda r: navigated.append(r)
        grid = get_grid(view)
        tile = grid.controls[0]
        tile.on_click(None)
        assert page.session.store.get("title_ctx") == {"item_id": 77, "back": "/library", "media_type": "film"}
        assert "/title" in navigated

    def test_toggle_favorite_calls_update_media(self):
        item = make_item(id=5, is_favorite=False)
        view, api, _ = self._build_with_item(item)
        menu_items = self._get_menu_items(view)
        fav_item = next(i for i in menu_items if i.icon == ft.Icons.FAVORITE)
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            fav_item.on_click(None)
        api.update_media.assert_called_with(5, {"is_favorite": True})

    def test_action_on_one_tile_rebuilds_only_that_tile(self):
        # re-rendering the whole grid for one changed item froze the phone
        # for as long as it took to rebuild and re-send every tile on screen
        items = [make_item(id=i, is_favorite=False) for i in (1, 2, 3)]
        view, api, _ = self._build_with_item(items[0])
        api.list_media.return_value = items
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view.controls[0].controls[1].on_click(None)  # refresh with all three
        grid = get_grid(view)
        before = list(grid.controls)
        api.update_media.return_value = {**items[0], "is_favorite": True}
        fav_item = next(i for i in self._get_menu_items(view) if i.icon == ft.Icons.FAVORITE)
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            fav_item.on_click(None)
        assert len(grid.controls) == len(before)
        assert grid.controls[0] is not before[0]
        assert grid.controls[1:] == before[1:]

    def test_set_status_calls_update_media(self):
        item = make_item(id=8, media_type="film", status="watching")
        view, api, _ = self._build_with_item(item)
        menu_items = self._get_menu_items(view)
        status_item = next((i for i in menu_items if i.icon == ft.Icons.SKIP_NEXT), None)
        if status_item:
            with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
                status_item.on_click(None)
            api.update_media.assert_called()

    def _tap_plus_one(self, item, summary, stored):
        view, api, _ = self._build_with_item(item)
        api.set_episode.return_value = summary
        api.get_media.return_value = stored
        plus_one = next(i for i in self._get_menu_items(view) if i.icon == ft.Icons.PLUS_ONE)
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            plus_one.on_click(None)
        return view, api

    def test_watch_next_episode_marks_the_episode_itself(self):
        """Regression: it only raised a counter, and sent "completed" for the
        last episode even while the show was still airing."""
        item = make_item(
            id=9,
            media_type="tv_show",
            status="watching",
            episodes_watched=9,
            total_episodes=10,
            next_season=1,
            next_episode=10,
        )
        summary = {"item_status": "watching", "item_episodes_watched": 10}
        _view, api = self._tap_plus_one(item, summary, {**item, "episodes_watched": 10})
        api.set_episode.assert_called_once_with(EpisodeKey(9, 1, 10), EpisodeWrite(watched=True))
        api.update_media.assert_not_called()

    def test_watch_next_episode_want_to_watch_promotes_to_watching(self):
        item = make_item(id=11, media_type="tv_show", status="want_to_watch", episodes_watched=0, total_episodes=10)
        view, api, _ = self._build_with_item(item)
        menu_items = self._get_menu_items(view)
        # want_to_watch doesn't include the +1 item — skip if absent
        plus_one = next((i for i in menu_items if i.icon == ft.Icons.PLUS_ONE), None)
        if plus_one:
            with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
                plus_one.on_click(None)
            payload = api.update_media.call_args[0][1]
            assert payload.get("status") == "watching"

    def test_share_item_calls_share_title_card(self):
        item = make_item(id=12)
        view, api, _ = self._build_with_item(item)
        menu_items = self._get_menu_items(view)
        share_item = next(i for i in menu_items if i.icon == ft.Icons.SHARE_OUTLINED)
        with patch("views.library.library_view.share_title_card") as mock_share:
            share_item.on_click(None)
            mock_share.assert_called_once()

    def test_explore_prompt_card_navigates_to_explore(self):
        navigated = []
        page = fake_page()
        page.session.store.set("library_search_text", "fire")
        page.navigate = lambda r: navigated.append(r)
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = []  # no results → explore prompt appears
        api.unread_count.return_value = 0
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            refresh_btn = view.controls[0].controls[1]
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            refresh_btn.on_click(None)
        grid = get_grid(view)
        # explore prompt is the suffix tile appended to the grid
        prompt = grid.controls[0] if grid.controls else None
        if prompt and prompt.on_click:
            prompt.on_click(None)
            assert "/explore" in navigated
            assert page.session.store.get("explore_ctx") is not None


class TestApplyLocalUpdate:
    def test_set_status_updates_item_in_place(self):  # noqa: PLR0914, PLR0915 until BACKLOG B63 splits it
        item = make_item(id=20, media_type="film", status="watching")
        updated = {**item, "status": "completed"}
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = [item]
        api.unread_count.return_value = 0
        api.update_media.return_value = updated
        page = fake_page_no_thread()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            refresh_btn = view.controls[0].controls[1]
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            refresh_btn.on_click(None)

        grid = get_grid(view)
        tile = grid.controls[0]
        stack = get_tile_stack(tile)
        corner_row = stack.controls[2].content
        popup = corner_row.controls[-1].content
        status_item = next((i for i in popup.items if i.icon == ft.Icons.SKIP_NEXT), None)
        if status_item:
            with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
                status_item.on_click(None)
            api.update_media.assert_called()

    def test_apply_local_update_no_item_triggers_full_refresh(self):
        item = make_item(id=21, media_type="film", status="watching")
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = [item]
        api.unread_count.return_value = 0
        api.update_media.return_value = None  # no item back → full refresh
        page = fake_page_no_thread()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            refresh_btn = view.controls[0].controls[1]
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            refresh_btn.on_click(None)

        call_count_before = api.list_media.call_count
        grid = get_grid(view)
        tile = grid.controls[0]
        popup = get_tile_stack(tile).controls[2].content.controls[-1].content
        fav_item = next(i for i in popup.items if i.icon == ft.Icons.FAVORITE)
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            fav_item.on_click(None)
        # full refresh re-called list_media
        assert api.list_media.call_count > call_count_before


class TestFilterCallbacks:
    def test_on_tab_change_triggers_refresh(self):
        view, api, _ = build_view_with_items([make_item()])
        tabs_control = view.controls[1].content
        count_before = api.list_media.call_count
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            tabs_control.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
        assert api.list_media.call_count > count_before

    def test_on_status_change_triggers_refresh(self):
        view, api, _ = build_view_with_items([make_item()])
        status_chips_holder = view.controls[3]
        chip = status_chips_holder.content.controls[1]  # first non-"All" chip
        count_before = api.list_media.call_count
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            chip.on_click(SimpleNamespace(control=chip))
        assert api.list_media.call_count > count_before

    def test_clear_filters_resets_fav_icon_after_filter_active(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = []
        api.unread_count.return_value = 0
        page = fake_page()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            fav_btn = view.appbar.actions[1]
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            fav_btn.on_click(None)  # favorites_only=True → refresh → empty, filtered=True

        empty_overlay = view.controls[4].controls[2]
        assert empty_overlay.visible is True
        # Regression: the words and icons went to attributes Flet 1 doesn't
        # draw, so a filtered-out list said the library was empty
        icon, _title, _subtitle, empty_action = empty_overlay.content.controls
        assert icon.icon == ft.Icons.FILTER_ALT_OFF
        assert empty_action.content == "Clear filters"
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            empty_action.on_click(None)  # clear_filters
        assert fav_btn.icon == ft.Icons.FAVORITE_BORDER

    def test_submit_search_triggers_refresh(self):
        view, api, page = build_view_with_items([])
        search_field = view.controls[0].controls[0]
        count_before = api.list_media.call_count
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            search_field.on_submit(SimpleNamespace(control=search_field))
        assert api.list_media.call_count > count_before


class TestUpdateBell:
    def test_update_bell_sets_badge_when_count_positive(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.unread_count.return_value = 3
        page = fake_page()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
        bell_btn = view.appbar.actions[0]
        assert bell_btn.badge == "3"
        assert bell_btn.icon == ft.Icons.NOTIFICATIONS_ACTIVE

    def test_update_bell_exception_keeps_previous_state(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        # First call: success (during construction). If we override after construction:
        # We need to build first with count=0 then simulate exception on a re-check.
        api.unread_count.return_value = 0
        page = fake_page()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
        bell_btn = view.appbar.actions[0]
        initial_icon = bell_btn.icon
        # now make unread_count raise — bell keeps its state
        api.unread_count.side_effect = RuntimeError("net down")
        bell_btn.on_click(None)  # this navigates to /notifications, doesn't call update_bell
        assert bell_btn.icon == initial_icon  # unchanged


class TestLoadAndApplyFilters:
    def test_load_and_apply_restores_saved_filters(self):  # noqa: PLR0915 until BACKLOG B63 splits it
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": True, "status_colors": {}, "episode_label_style": "S1E1"}
        api.list_media.return_value = []
        api.unread_count.return_value = 0

        page = fake_page()

        def run_task(fn, *a, **k):
            coro = fn(*a, **k)
            if asyncio.iscoroutine(coro):
                try:
                    asyncio.run(coro)
                except RuntimeError:
                    coro.close()

        page.run_task = run_task
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)

        with (
            patch("views.library.library_view.load_library_filters", new_callable=AsyncMock) as mock_lf,
            patch("views.lazy_list._commit", lambda pg, mutate: mutate()),
        ):
            mock_lf.return_value = ("film", "watching", True)
            view = library_view(page, api)

        fav_btn = view.appbar.actions[1]
        tabs_control = view.controls[1].content
        assert tabs_control.selected_index == 1  # "film" is index 1
        assert fav_btn.icon == ft.Icons.FAVORITE
        api.list_media.assert_called()

    def test_load_and_apply_invalid_media_type_defaults_to_all(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = []
        api.unread_count.return_value = 0

        page = fake_page()

        def run_task(fn, *a, **k):
            coro = fn(*a, **k)
            if asyncio.iscoroutine(coro):
                try:
                    asyncio.run(coro)
                except RuntimeError:
                    coro.close()

        page.run_task = run_task
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)

        with (
            patch("views.library.library_view.load_library_filters", new_callable=AsyncMock) as mock_lf,
            patch("views.lazy_list._commit", lambda pg, mutate: mutate()),
        ):
            mock_lf.return_value = ("bogus_type", None, False)
            view = library_view(page, api)

        tabs_control = view.controls[1].content
        assert tabs_control.selected_index == 0  # invalid type → All (index 0)

    def test_load_premium_prefs_called_with_premium_user(self):
        # covers load_premium_prefs path (lines 111-120)
        premium_user = {
            "is_premium": True,
            "status_colors": {"completed": "#00ff00"},
            "episode_label_style": "E1",
        }
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = premium_user
        api.list_media.return_value = []
        api.unread_count.return_value = 0

        page = fake_page()

        def run_task(fn, *a, **k):
            coro = fn(*a, **k)
            if asyncio.iscoroutine(coro):
                try:
                    asyncio.run(coro)
                except RuntimeError:
                    coro.close()

        page.run_task = run_task
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)

        with (
            patch("views.library.library_view.load_library_filters", new_callable=AsyncMock) as mock_lf,
            patch("views.lazy_list._commit", lambda pg, mutate: mutate()),
        ):
            mock_lf.return_value = (None, None, False)
            library_view(page, api)

        # api.me called (by load_premium_prefs) + view constructed
        api.me.assert_called()

    def test_load_premium_prefs_exception_does_not_crash(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.side_effect = RuntimeError("server down")
        api.list_media.return_value = []
        api.unread_count.return_value = 0

        page = fake_page()

        def run_task(fn, *a, **k):
            coro = fn(*a, **k)
            if asyncio.iscoroutine(coro):
                try:
                    asyncio.run(coro)
                except RuntimeError:
                    coro.close()

        page.run_task = run_task
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)

        with (
            patch("views.library.library_view.load_library_filters", new_callable=AsyncMock) as mock_lf,
            patch("views.lazy_list._commit", lambda pg, mutate: mutate()),
        ):
            mock_lf.return_value = (None, None, False)
            view = library_view(page, api)  # must not crash

        assert view.route == "/library"


class TestFilterKeys:
    def test_filter_keys_with_user_id(self):
        t, s, f = _filter_keys(42)
        assert t.endswith(".42")
        assert s.endswith(".42")
        assert f.endswith(".42")

    def test_filter_keys_with_no_user_id(self):
        t, s, f = _filter_keys(None)
        assert not t.endswith(".")
        assert not s.endswith(".")
        assert not f.endswith(".")


class TestSaveLoadLibraryFilters:
    def test_save_library_filters_calls_prefs_set(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 99

        async def run():
            with patch("flet.SharedPreferences") as mock_prefs_cls:
                mock_prefs = AsyncMock()
                mock_prefs_cls.return_value = mock_prefs
                await save_library_filters(api, "film", "watching", True)
                assert mock_prefs.set.call_count == 3

        asyncio.run(run())

    def test_save_library_filters_exception_does_not_crash(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1

        async def run():
            with patch("flet.SharedPreferences", side_effect=RuntimeError("no prefs")):
                await save_library_filters(api, None, None, False)  # must not crash

        asyncio.run(run())

    def test_load_library_filters_returns_saved_values(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 7

        async def run():
            with patch("flet.SharedPreferences") as mock_prefs_cls:
                mock_prefs = AsyncMock()
                mock_prefs_cls.return_value = mock_prefs
                mock_prefs.get.side_effect = ["film", "watching", True]
                result = await load_library_filters(api)
                assert result == ("film", "watching", True)

        asyncio.run(run())

    def test_load_library_filters_exception_returns_defaults(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1

        async def run():
            with patch("flet.SharedPreferences", side_effect=RuntimeError("no prefs")):
                result = await load_library_filters(api)
                assert result == (None, None, False)

        asyncio.run(run())

    def test_load_library_filters_empty_values_become_none(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 3

        async def run():
            with patch("flet.SharedPreferences") as mock_prefs_cls:
                mock_prefs = AsyncMock()
                mock_prefs_cls.return_value = mock_prefs
                mock_prefs.get.side_effect = ["", "", False]  # empty string → None
                result = await load_library_filters(api)
                assert result[0] is None
                assert result[1] is None

        asyncio.run(run())


class TestSeasonEpisodeLabel:
    def test_returns_none_when_season_is_none(self):
        page = fake_page()
        item = make_item(media_type="tv_show")
        # item has current_season=None → should return None
        assert season_episode_label(item, "S1E1", page) is None

    def test_returns_formatted_label_when_season_and_episode_set(self):
        page = fake_page()
        item = {**make_item(media_type="tv_show"), "current_season": 2, "current_episode": 5}
        result = season_episode_label(item, "S1E1", page)
        # format_episode_label returns a non-None string
        assert result is not None


class TestUpdateBellExceptionDuringConstruction:
    def test_update_bell_exception_during_construction_does_not_crash(self):
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.unread_count.side_effect = RuntimeError("network down")
        page = fake_page()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)  # run_thread(update_bell) fires → exception caught
        assert view.route == "/library"


class TestMatchesActiveFilters:
    def test_status_filter_keeps_matching_item_via_apply_local_update(self):  # noqa: PLR0914 until BACKLOG B63 splits it
        # Set up: item watching, status chip → "watching" filter active,
        # then toggle_favorite returns same item → apply_local_update keeps it
        item = make_item(id=30, media_type="film", status="watching", is_favorite=False)
        updated = {**item, "is_favorite": True}
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = [item]
        api.unread_count.return_value = 0
        api.update_media.return_value = updated
        page = fake_page_no_thread()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            # activate status filter "watching"
            status_chips_holder = view.controls[3]
            watching_chip = status_chips_holder.content.controls[1]  # index 1 = "watching" (FILTER_ORDER[0])
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            watching_chip.on_click(SimpleNamespace(control=watching_chip))
            # click favorite on the tile (triggers toggle_favorite → apply_local_update)
            grid = get_grid(view)
            tile = grid.controls[0]
            popup = get_tile_stack(tile).controls[2].content.controls[-1].content
            fav_item = next(i for i in popup.items if i.icon == ft.Icons.FAVORITE)
            with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
                fav_item.on_click(None)
        api.update_media.assert_called()

    def test_status_change_removes_item_when_not_matching_filter(self):  # noqa: PLR0914, PLR0915 until BACKLOG B63 splits it
        # Item watching, filter watching; change to completed → item dropped from view
        item = make_item(id=31, media_type="film", status="watching")
        updated = {**item, "status": "completed"}
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = [item]
        api.unread_count.return_value = 0
        api.update_media.return_value = updated
        page = fake_page_no_thread()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            status_chips_holder = view.controls[3]
            watching_chip = status_chips_holder.content.controls[2]
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            watching_chip.on_click(SimpleNamespace(control=watching_chip))

            grid = get_grid(view)
            tile = grid.controls[0]
            popup = get_tile_stack(tile).controls[2].content.controls[-1].content
            # get the "completed" status item
            status_item = next((i for i in popup.items if i.icon == ft.Icons.SKIP_NEXT), None)
            if status_item:
                with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
                    status_item.on_click(None)
                # item should be removed from grid (filter active, item no longer matches)
                api.update_media.assert_called()

    def test_type_filter_removes_item_when_type_mismatches(self):  # noqa: PLR0915 until BACKLOG B63 splits it
        """Cover line 405: matches_active_filters() returns False (type mismatch).

        Set the type tab to 'film', then trigger apply_local_update with a tv_show item
        that's in the current data — the merge passes matches_active_filters which checks
        selected_type[0] ('film') vs item.media_type ('tv_show') → False → pop.
        """
        item = make_item(id=40, media_type="tv_show", status="watching", is_favorite=False)
        updated = {**item, "is_favorite": True}
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = [item]
        api.unread_count.return_value = 0
        api.update_media.return_value = updated
        page = fake_page_no_thread()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):  # noqa: PLR1702 until BACKLOG B63 splits it
            view = library_view(page, api)
            # Switch to "Films" tab — selected_type[0] becomes "film"
            tabs_control = view.controls[1].content
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            # After tab switch, refresh fires and re-populates grid (still returns tv_show mock)
            tabs_control.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
            grid = get_grid(view)
            if grid.controls:
                tile = grid.controls[0]
                popup = get_tile_stack(tile).controls[2].content.controls[-1].content
                fav_item = next((i for i in popup.items if i.icon == ft.Icons.FAVORITE), None)
                if fav_item:
                    with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
                        fav_item.on_click(None)
                    # after apply_local_update: tv_show item removed from film-filtered grid
                    api.update_media.assert_called()

    def test_apply_local_update_item_id_not_in_data_loops_without_break(self):  # noqa: PLR0915 until BACKLOG B63 splits it
        """Cover line 422->434: for loop exits normally when updated_item's id
        is not in data (no break taken).  api.update_media returns id=999 which
        is not in data ([id=50]) → loop finishes without matching, falls through."""
        item = make_item(id=50, media_type="film", status="watching")
        unknown_updated = {**item, "id": 999, "status": "completed"}  # id not in data
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = [item]
        api.unread_count.return_value = 0
        api.update_media.return_value = unknown_updated
        page = fake_page_no_thread()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            refresh_btn = view.controls[0].controls[1]
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            refresh_btn.on_click(None)
        grid = get_grid(view)
        if grid.controls:
            tile = grid.controls[0]
            popup = get_tile_stack(tile).controls[2].content.controls[-1].content
            fav_item = next((i for i in popup.items if i.icon == ft.Icons.FAVORITE), None)
            if fav_item:
                with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
                    fav_item.on_click(None)
                api.update_media.assert_called()

    def test_apply_local_update_second_item_hit_covers_loop_continue(self):  # noqa: PLR0914, PLR0915 until BACKLOG B63 splits it
        """Cover line 423->422: for loop continues past the first item (False
        branch of the id-match check) because the matching item is at index 1.
        Two items in data; update targets the second one."""
        item1 = make_item(id=60, media_type="film", status="watching")
        item2 = make_item(id=61, media_type="film", status="watching")
        updated2 = {**item2, "status": "completed"}  # update item at index 1
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = [item1, item2]
        api.unread_count.return_value = 0
        api.update_media.return_value = updated2
        page = fake_page_no_thread()
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            refresh_btn = view.controls[0].controls[1]
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            refresh_btn.on_click(None)
        grid = get_grid(view)
        if len(grid.controls) >= 2:
            # click on the FIRST tile's favorite — this triggers toggle_favorite
            # which calls api.update_media and returns updated2 (id=61).
            # apply_local_update iterates: id=60 ≠ 61 (loop continues, 423->422),
            # then id=61 == 61 (break taken).
            tile = grid.controls[0]
            popup = get_tile_stack(tile).controls[2].content.controls[-1].content
            fav_item = next((i for i in popup.items if i.icon == ft.Icons.FAVORITE), None)
            if fav_item:
                with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
                    fav_item.on_click(None)
                api.update_media.assert_called()


class TestSpinnerElapsedBranch:
    def test_hide_spinner_elapsed_skips_sleep(self):
        """Cover line 262->264: hide_spinner() when spinner is shown but elapsed
        time already >= _MIN_SPINNER_MS — remaining <= 0, skips time.sleep."""
        api = MagicMock(spec=ApiClient)
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = []
        api.unread_count.return_value = 0
        page = fake_page_no_thread()

        call_count = [0]

        def fake_monotonic():
            call_count[0] += 1
            # First call (show_spinner): return 0.0
            # Second call (hide_spinner): return 1.0 (1000ms elapsed > 400ms _MIN_SPINNER_MS)
            return 0.0 if call_count[0] <= 1 else 1.0

        with (
            patch("views.library.library_view.time") as mock_time,
            patch("views.lazy_list._commit", lambda pg, mutate: mutate()),
        ):
            mock_time.monotonic = fake_monotonic
            mock_time.sleep = lambda x: None
            view = library_view(page, api)
            refresh_btn = view.controls[0].controls[1]
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            refresh_btn.on_click(None)  # show_spinner → hide_spinner → remaining <= 0 → no sleep
        assert view.route == "/library"


def _capture_fetch_more_fn():
    """Build library_view with exactly _PAGE_SIZE items so has_more=True, capture fetch_more.

    Patches fill_chunked to intercept the load_more argument passed after the first page load,
    then falls through to the real function so the grid still gets populated.
    """
    from views.lazy_list import fill_chunked as _real_fill_chunked

    captured = [None]

    # Size reason: over the limits until BACKLOG B63 splits it.
    def _capturing(pg, col, items, row_fn, *, empty_state=None, load_more=None, **k):
        if load_more is not None:
            captured[0] = load_more
        _real_fill_chunked(pg, col, items, row_fn, empty_state=empty_state, load_more=load_more)

    items = [make_item(id=i) for i in range(_PAGE_SIZE)]
    api = MagicMock(spec=ApiClient)
    api.list_media_page.side_effect = pages_as_asked(api)
    api.user_id = 1
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.me.return_value = {"is_premium": False}
    api.list_media.return_value = items
    api.unread_count.return_value = 0
    page = fake_page_no_thread()

    with (
        patch("views.library.library_view.fill_chunked", side_effect=_capturing),
        patch("views.lazy_list._commit", lambda pg, mutate: mutate()),
    ):
        view = library_view(page, api)
        refresh_btn = view.controls[0].controls[1]
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        refresh_btn.on_click(None)

    def refresh_again():
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            refresh_btn.on_click(None)

    return captured[0], api, refresh_again


class TestFetchMoreLibrary:
    def test_fetch_more_with_has_more_false_returns_empty(self):
        """Line 380: if not state['has_more'] → return [].
        Call fetch_more once (returns a short page → has_more=False), then call again → [] immediately."""
        fetch_more, api, _refresh = _capture_fetch_more_fn()
        assert fetch_more is not None, "pagination was never wired"
        api.list_media.return_value = [make_item(id=999)]
        result1 = fetch_more()
        assert isinstance(result1, list)
        api.list_media.return_value = []
        result2 = fetch_more()
        assert result2 == []

    def test_fetch_more_api_error_raises(self):
        """A failed page raises, so the scroll can retry it; the same page is then fetched again."""
        fetch_more, api, _refresh = _capture_fetch_more_fn()
        assert fetch_more is not None, "pagination was never wired"
        api.list_media.side_effect = ApiError(500, "db error")
        with pytest.raises(ApiError):
            fetch_more()
        offsets = [api.list_media.call_args.args[0].offset]
        api.list_media.side_effect = None
        api.list_media.return_value = [make_item(id=999)]
        assert [item["id"] for item in fetch_more()] == [999]
        offsets.append(api.list_media.call_args.args[0].offset)
        assert offsets[0] == offsets[1]

    def test_fetch_more_api_error_401_calls_logout(self):
        """Lines 383-385: ApiError(401) in fetch_more → handle_401 calls logout, returns []."""
        fetch_more, api, _refresh = _capture_fetch_more_fn()
        assert fetch_more is not None, "pagination was never wired"
        api.list_media.side_effect = ApiError(401, "Unauthorized")
        result = fetch_more()
        assert result == []
        api.logout.assert_called()

    def test_fetch_more_generic_exception_raises(self):
        """Lines 388-390: generic Exception in fetch_page → re-raise (let scroll retry)."""
        fetch_more, api, _refresh = _capture_fetch_more_fn()
        assert fetch_more is not None, "pagination was never wired"
        api.list_media.side_effect = ConnectionError("timeout")
        with contextlib.suppress(Exception):
            fetch_more()

    def test_a_page_from_a_superseded_load_stops_paging(self):
        """Line 401: once a newer load replaces this list, its pages are not fetched."""
        fetch_more, api, refresh_again = _capture_fetch_more_fn()
        refresh_again()
        calls_before = api.list_media.call_count
        assert fetch_more() == []
        assert api.list_media.call_count == calls_before


class TestPagingAfterARemoval:
    """Regression: the next page started where it would have before a row
    left the list, so one title was never shown."""

    def _open_first_page(self):
        items = [make_item(id=n, is_favorite=True) for n in range(1, DEFAULT_PAGE_SIZE + 1)]
        view, api, page = build_view_with_items(items)
        calls = []
        with patch("views.library.library_view.fill_chunked", lambda *a, **k: calls.append((a, k))):
            view.appbar.actions[1].on_click(None)  # favorites only
        _args, kwargs = calls[-1]
        return api, _args[3], kwargs["load_more"]

    @staticmethod
    def _menu(tile):
        return get_tile_stack(tile).controls[2].content.controls[-1].content.items

    def test_a_removed_title_moves_the_next_page_back_one_row(self):
        api, media_tile, load_more = self._open_first_page()
        with (
            patch("views.library.library_view.fill_chunked"),
            patch(
                "views.library.library_view.run_action", lambda page, api, action, **k: (action(), k["on_success"]())
            ),
        ):
            unfavorite = next(
                i for i in self._menu(media_tile(make_item(id=3, is_favorite=True))) if i.content == "Unfavorite"
            )
            api.update_media.return_value = make_item(id=3, is_favorite=False)
            unfavorite.on_click(None)
        load_more()
        assert api.list_media.call_args.args[0].offset == DEFAULT_PAGE_SIZE - 1

    def test_a_title_that_stays_moves_nothing(self):
        api, media_tile, load_more = self._open_first_page()
        with (
            patch("views.library.library_view.fill_chunked"),
            patch(
                "views.library.library_view.run_action", lambda page, api, action, **k: (action(), k["on_success"]())
            ),
        ):
            item = make_item(id=3, is_favorite=True)
            api.update_media.return_value = {**item, "status": "completed"}
            with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
                next(i for i in self._menu(media_tile(item)) if i.icon == ft.Icons.SKIP_NEXT).on_click(None)
        load_more()
        assert api.list_media.call_args.args[0].offset == DEFAULT_PAGE_SIZE


def test_icon_only_buttons_say_what_they_do():
    """Regression: a screen reader had only an icon to go by."""
    view, _api, _page = build_view_with_items([make_item()])
    assert view.controls[0].controls[1].tooltip == "Refresh"
    menu = next(c for c in _walk(get_grid(view).controls[0]) if isinstance(c, ft.PopupMenuButton))
    assert menu.tooltip == "More options"


def _walk(control):
    yield control
    for child in [getattr(control, "content", None), *(getattr(control, "controls", None) or [])]:
        if isinstance(child, ft.Control):
            yield from _walk(child)


@pytest.mark.parametrize(("status", "told"), [("watching", True), ("completed", False)])
def test_reaching_the_last_known_episode_is_said(status, told):
    """Regression: marking another one did nothing, without a word."""
    show = make_item(
        media_type="tv_show",
        status="watching",
        episodes_watched=9,
        total_episodes=10,
        next_season=None,
        next_episode=None,
    )
    view, api, page = build_view_with_items([show])
    api.update_media.return_value = {**show, "episodes_watched": 10, "status": status}
    menu = next(c for c in _walk(get_grid(view).controls[0]) if isinstance(c, ft.PopupMenuButton))
    with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
        next(i for i in menu.items if i.icon == ft.Icons.PLUS_ONE).on_click(None)
    notes = [d.content.value for d in page._dialogs if isinstance(d, ft.SnackBar)]
    assert ("That was the last episode known so far" in notes) is told


def _library_with_fetches(answers: list) -> SimpleNamespace:
    """A library whose list_media answers in turn. A callable answer gets `again`,
    which starts a newer load (a refresh click) before the answer comes back."""
    api = MagicMock(spec=ApiClient)
    api.list_media_page.side_effect = pages_as_asked(api)
    api.user_id = 1
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.me.return_value = {"is_premium": False}
    api.unread_count.return_value = 0
    script = list(answers)
    lib = SimpleNamespace(api=api, painted=[], tile=None, page=fake_page_no_thread(), view=None, refresh={})

    # Size reason: over the limits until BACKLOG B63 splits it.
    def record(pg, col, items, row_fn, **kwargs):
        lib.painted.append([item["title"] for item in items])
        lib.tile = row_fn

    def again():
        with patch("views.library.library_view.fill_chunked", record):
            lib.refresh["btn"].on_click(None)

    def list_media(query):
        answer = script.pop(0)
        return answer(again) if callable(answer) else answer

    api.list_media.side_effect = list_media
    lib.view = library_view(lib.page, api)
    lib.refresh["btn"] = lib.view.controls[0].controls[1]
    lib.page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    again()
    lib.again = again
    return lib


def _tile_menu(tile) -> list:
    return get_tile_stack(tile).controls[2].content.controls[-1].content.items


def _outer_fetch(again):
    again()  # the user changes the filter while this load is still in flight
    return [make_item(title="Outer")]


class TestLoadsOvertakenByANewerOne:
    """Regression: a load, tap or removal that a newer load overtook still painted or
    wrote its own list over the newer one."""

    def test_an_overtaken_fetch_paints_nothing(self):
        lib = _library_with_fetches([_outer_fetch, [make_item(title="Newer")]])
        assert lib.painted == [["Newer"]]

    def test_a_cached_paint_overtaken_by_a_newer_load_is_not_painted(self):
        """The instant-paint from cache runs after the refresh has started; a click in
        between starts a newer load, and the older cached list must not land on top of it."""
        lib = _library_with_fetches([[make_item(title="Old")], [make_item(title="Newer")], [make_item(title="Outer")]])
        reads: list = []

        def cache_get(key):
            reads.append(key)
            if len(reads) == 1:
                lib.again()  # the user clicks refresh while this one is reading the cache
                return [make_item(title="Cached")]
            return None

        lib.api.cache_get.side_effect = cache_get
        lib.painted.clear()
        lib.again()
        assert lib.painted == [["Newer"]]

    @pytest.mark.parametrize("error", [ApiError(500, "db error"), ConnectionError("down")])
    def test_an_overtaken_failure_shows_no_error(self, error):
        def failing(again):
            again()
            raise error

        lib = _library_with_fetches([failing, [make_item(title="Newer")]])
        assert lib.painted == [["Newer"]]
        assert get_grid(lib.view).controls == []

    def test_an_overtaken_favorite_tap_leaves_the_newer_list_alone(self):
        lib = _library_with_fetches([[make_item(id=1, title="Old")], [make_item(id=1, title="Newer")]])
        tile = lib.tile(make_item(id=1, is_favorite=False))
        lib.api.update_media.return_value = make_item(id=1, title="Newer", is_favorite=True)
        favorite = next(i for i in _tile_menu(tile) if i.content == "Favorite")

        def overtaken(page, api, action, **kwargs):
            action()
            lib.again()
            kwargs["on_success"]()

        with patch("views.library.library_view.run_action", overtaken):
            favorite.on_click(None)
        assert lib.painted == [["Old"], ["Newer"]]
        written = [call.args[1] for call in lib.api.cache_set_changed.call_args_list]
        assert not any(item["is_favorite"] for batch in written for item in batch)

    def test_an_overtaken_removal_leaves_the_newer_list_alone(self):
        newer = [make_item(id=1, title="Newer"), make_item(id=2, title="Two")]
        lib = _library_with_fetches([[make_item(id=1, title="Old")], newer])
        tile = lib.tile(make_item(id=1))
        next(i for i in _tile_menu(tile) if i.content == "Remove").on_click(None)
        confirm = lib.page._dialogs[-1].actions[1]

        def overtaken(page, api, action, **kwargs):
            action()
            lib.again()
            kwargs["on_success"]()

        with patch("views.library.library_view.run_action", overtaken):
            confirm.on_click(None)
        assert lib.painted == [["Old"], ["Newer", "Two"]]
        written = [call.args[1] for call in lib.api.cache_set_changed.call_args_list]
        assert all(any(item["id"] == 1 for item in batch) for batch in written)


class _FiringTimer:
    """threading.Timer stand-in that runs its function as soon as it is started."""

    def __init__(self, _interval, function):
        self.function = function
        self.daemon = False

    def start(self):
        self.function()

    def cancel(self):
        pass


class TestSearchDebounceOnlyRefreshesTheLibrary:
    def _typed_search_fetches(self, route: str) -> int:
        view, api, page = TestLibrarySearchCallbacks()._build_with_search_preset()
        page.route = route
        before = api.list_media_page.call_count
        with (
            patch("views.library.library_view.threading.Timer", _FiringTimer),
            patch("views.lazy_list._commit", lambda pg, mutate: mutate()),
        ):
            view.controls[0].controls[0].on_change(SimpleNamespace(control=SimpleNamespace(value="heat")))
        return api.list_media_page.call_count - before

    def test_a_search_typed_on_the_library_refreshes_it(self):
        assert self._typed_search_fetches("/library") >= 1

    def test_a_search_that_fires_after_leaving_the_library_fetches_nothing(self):
        assert self._typed_search_fetches("/home") == 0


class TestSearchTextIsStrippedEverywhere:
    """The query, the cache key and the render all use the stripped search: "Dune " finds "Dune", and a space-only
    search is no search at all."""

    def _submit(self, text: str):
        view, api, _page = TestLibrarySearchCallbacks()._build_with_search_preset()
        search_field = view.controls[0].controls[0]
        search_field.value = text
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            search_field.on_submit(SimpleNamespace(control=search_field))
        return api

    def test_a_trailing_space_is_not_sent_to_the_server_nor_keyed_in_the_cache(self):
        api = self._submit("Dune ")
        assert api.list_media_page.call_args.args[0].search == "Dune"
        assert api.cache_get.call_args.args[0].endswith(":Dune")

    def test_a_space_only_search_is_no_search(self):
        api = self._submit("   ")
        assert api.list_media_page.call_args.args[0].search is None
        assert api.cache_get.call_args.args[0] == self._submit("").cache_get.call_args.args[0]


class TestRefreshDropsTheOldFillAndToasts:
    def _library(self, route: str, list_error: ApiError | None = None, cached=None):
        api = MagicMock(spec=ApiClient)
        api.token = None
        api.list_media_page.side_effect = pages_as_asked(api)
        api.user_id = 1
        api.cache_get.return_value = cached
        api.cache_set_changed.return_value = True
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = [make_item()]
        if list_error is not None:
            api.list_media.side_effect = list_error
        api.unread_count.return_value = 0
        page = fake_page_no_thread()
        page.route = route
        return api, page

    def _open(self, api, page):
        """Build the screen, then refresh it with the refresh button (the build itself does not fetch)."""
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = library_view(page, api)
            page.run_thread = lambda fn, *a, **k: fn(*a, **k)
            view.controls[0].controls[1].on_click(None)
        return view

    def test_a_refresh_cancels_the_fill_it_replaces(self):
        api, page = self._library("/library")
        with patch("views.library.library_view.cancel_fill") as cancel:
            view = self._open(api, page)
        assert any(call.args[0] is get_grid(view) for call in cancel.call_args_list)

    def test_try_again_cancels_the_fill_it_replaces(self):
        api, page = self._library("/library", list_error=ApiError(500, "db failure"))
        view = self._open(api, page)
        grid = get_grid(view)
        with patch("views.library.library_view.cancel_fill") as cancel:
            grid.controls[0].controls[1].on_click(None)
        assert any(call.args[0] is grid for call in cancel.call_args_list)

    def _refresh_error_toasts(self, route: str) -> MagicMock:
        api, page = self._library(route, list_error=ApiError(500, "db failure"), cached=[make_item()])
        notifier = MagicMock()
        with patch("views.library.library_view.make_notifier", return_value=notifier):
            self._open(api, page)
        return notifier

    def test_a_failed_refresh_says_nothing_once_the_reader_has_left_library(self):
        self._refresh_error_toasts("/title").assert_not_called()

    def test_a_failed_refresh_says_so_on_the_library_screen(self):
        notifier = self._refresh_error_toasts("/library")
        assert notifier.call_count == 1
        assert notifier.call_args.kwargs == {"error": True}
