#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/24 12:40:02.278231
Revised: 2026/08/24 12:40:02.278231

Unit tests for views/library/lists_view.py — the "My Lists" overview,
single-list browse screen, and the shared "Add to list…" picker dialog.
Builds the real widget tree with a fake Page (synchronous run_thread, no
real Flutter runtime) and a MagicMock ApiClient instead of a live backend.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft

from api_client import ApiClient, ApiError
from views.library.lists_view import list_detail_view, lists_view, open_add_to_list_dialog


def fake_page() -> SimpleNamespace:
    dialogs: list = []
    session_store: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.session = SimpleNamespace(
        store=SimpleNamespace(set=lambda k, v: session_store.__setitem__(k, v), get=lambda k: session_store.get(k))
    )
    page.navigate = lambda route: None
    page.views = []
    page.show_dialog = lambda d: dialogs.append(d)
    page.pop_dialog = lambda: dialogs.pop() if dialogs else None
    page._dialogs = dialogs
    return page


def make_list(**overrides) -> dict:
    base = {"id": 1, "name": "Favorites", "item_count": 0, "created_at": "2026-08-24T00:00:00", "updated_at": None}
    base.update(overrides)
    return base


def make_item(**overrides) -> dict:
    base = {
        "id": 1,
        "title_id": 1,
        "media_type": "film",
        "tmdb_id": 949,
        "title": "Heat",
        "poster_url": None,
        "position": 0,
    }
    base.update(overrides)
    return base


class TestListsView:
    def test_empty_state(self):
        api = MagicMock(spec=ApiClient)
        api.lists.return_value = []
        page = fake_page()
        view = lists_view(page, api)
        assert "No lists yet" in str(view.controls[0].controls)

    def test_populated_lists_render_as_tiles(self):
        api = MagicMock(spec=ApiClient)
        api.lists.return_value = [make_list(name="Favorites", item_count=3)]
        page = fake_page()
        view = lists_view(page, api)
        content = view.controls[0]
        tile = content.controls[0].content
        assert tile.title.value == "Favorites"
        assert tile.subtitle.value == "3 titles"

    def test_create_dialog_calls_create_list_and_reloads(self):
        api = MagicMock(spec=ApiClient)
        api.lists.return_value = []
        api.create_list.return_value = make_list()
        page = fake_page()
        view = lists_view(page, api)
        create_btn = view.appbar.actions[0]
        create_btn.on_click(None)

        dialog = page._dialogs[-1]
        name_field = dialog.content.controls[0]
        name_field.value = "Rewatch"
        save_btn = dialog.actions[0]
        save_btn.on_click(None)

        api.create_list.assert_called_once_with("Rewatch")
        assert api.lists.call_count == 2  # initial load + reload after create

    def test_create_dialog_rejects_empty_name(self):
        api = MagicMock(spec=ApiClient)
        api.lists.return_value = []
        page = fake_page()
        view = lists_view(page, api)
        view.appbar.actions[0].on_click(None)

        dialog = page._dialogs[-1]
        dialog.actions[0].on_click(None)
        api.create_list.assert_not_called()

    def test_rename_calls_rename_list(self):
        api = MagicMock(spec=ApiClient)
        api.lists.return_value = [make_list(id=7, name="Old")]
        api.rename_list.return_value = make_list(id=7, name="New")
        page = fake_page()
        view = lists_view(page, api)
        tile = view.controls[0].controls[0].content
        rename_item = tile.trailing.items[0]
        rename_item.on_click(None)

        dialog = page._dialogs[-1]
        name_field = dialog.content.controls[0]
        name_field.value = "New"
        dialog.actions[0].on_click(None)

        api.rename_list.assert_called_once_with(7, "New")

    def test_delete_calls_delete_list(self):
        api = MagicMock(spec=ApiClient)
        api.lists.return_value = [make_list(id=7)]
        page = fake_page()
        view = lists_view(page, api)
        tile = view.controls[0].controls[0].content
        delete_item = tile.trailing.items[1]
        delete_item.on_click(None)

        confirm_dialog = page._dialogs[-1]
        confirm_dialog.actions[1].on_click(None)  # Delete button
        api.delete_list.assert_called_once_with(7)


class TestListDetailView:
    def test_empty_list_shows_placeholder(self):
        api = MagicMock(spec=ApiClient)
        api.get_list.return_value = make_list(items=[])
        page = fake_page()
        page.session.store.set("list_id", 1)
        view = list_detail_view(page, api)
        assert "This list is empty" in str(view.controls[0].controls)

    def test_remove_item_calls_remove_list_item(self):
        api = MagicMock(spec=ApiClient)
        api.get_list.return_value = make_list(id=1, items=[make_item(id=5)])
        page = fake_page()
        page.session.store.set("list_id", 1)
        view = list_detail_view(page, api)
        row = view.controls[0].controls[0].content
        remove_btn = row.controls[-1]
        remove_btn.on_click(None)
        api.remove_list_item.assert_called_once_with(1, 5)

    def test_reorder_swaps_item_order(self):
        api = MagicMock(spec=ApiClient)
        items = [make_item(id=1, title="A"), make_item(id=2, title="B")]
        api.get_list.return_value = make_list(id=1, items=items)
        page = fake_page()
        page.session.store.set("list_id", 1)
        view = list_detail_view(page, api)
        second_row = view.controls[0].controls[1].content
        up_btn = second_row.controls[2].controls[0]
        up_btn.on_click(None)
        api.reorder_list_items.assert_called_once_with(1, [2, 1])


class TestAddToListDialog:
    def _open(self, lists):
        api = MagicMock(spec=ApiClient)
        api.lists.return_value = lists
        page = fake_page()
        notify = MagicMock()
        open_add_to_list_dialog(page, api, notify, "film", 949, "Heat")
        return page, api, notify

    def test_selecting_a_list_calls_add_list_item(self):
        page, api, notify = self._open([make_list(id=3, name="Favorites")])
        dialog = page._dialogs[-1]
        row = dialog.content.controls[0]
        row.on_click(None)
        api.add_list_item.assert_called_once_with(3, "film", 949, "Heat")
        notify.assert_called_once_with('Added to "Favorites"')

    def test_new_list_row_opens_name_dialog_and_creates_then_adds(self):
        page, api, notify = self._open([])
        api.create_list.return_value = make_list(id=9, name="Rewatch")
        dialog = page._dialogs[-1]
        new_list_row = dialog.content.controls[-1]
        new_list_row.on_click(None)

        name_dialog = page._dialogs[-1]
        name_field = name_dialog.content.controls[0]
        name_field.value = "Rewatch"
        name_dialog.actions[0].on_click(None)

        api.create_list.assert_called_once_with("Rewatch")
        api.add_list_item.assert_called_once_with(9, "film", 949, "Heat")

    def test_load_failure_shows_error(self):
        api = MagicMock(spec=ApiClient)
        api.lists.side_effect = ApiError(500, "boom")
        page = fake_page()
        notify = MagicMock()
        open_add_to_list_dialog(page, api, notify, "film", 949, "Heat")
        dialog = page._dialogs[-1]
        assert "Could not load lists" in str(dialog.content.controls)


class TestListsViewLoadErrors:
    def test_api_error_non_401_shows_error(self):
        api = MagicMock(spec=ApiClient)
        api.lists.side_effect = ApiError(500, "server failure")
        page = fake_page()
        view = lists_view(page, api)
        content = view.controls[0]
        assert any(isinstance(c, ft.Text) and "Could not load lists" in c.value for c in content.controls)

    def test_generic_exception_shows_error(self):
        api = MagicMock(spec=ApiClient)
        api.lists.side_effect = RuntimeError("network down")
        page = fake_page()
        view = lists_view(page, api)
        content = view.controls[0]
        assert any(isinstance(c, ft.Text) and "Could not load lists" in c.value for c in content.controls)

    def test_tile_click_navigates_to_list_detail(self):
        navigated = []
        api = MagicMock(spec=ApiClient)
        api.lists.return_value = [make_list(id=3, name="Favorites")]
        page = fake_page()
        page.navigate = lambda r: navigated.append(r)
        view = lists_view(page, api)
        tile = view.controls[0].controls[0].content
        tile.on_click(None)
        assert page.session.store.get("list_id") == 3
        assert "/list-detail" in navigated

    def test_populated_list_with_single_item_shows_singular(self):
        api = MagicMock(spec=ApiClient)
        api.lists.return_value = [make_list(name="Solo", item_count=1)]
        page = fake_page()
        view = lists_view(page, api)
        content = view.controls[0]
        tile = content.controls[0].content
        assert tile.subtitle.value == "1 title"


class TestListDetailViewErrors:
    def test_no_list_id_shows_error(self):
        api = MagicMock(spec=ApiClient)
        page = fake_page()
        view = list_detail_view(page, api)
        content = view.controls[0]
        assert any(isinstance(c, ft.Text) and "Could not load list" in c.value for c in content.controls)

    def test_api_error_non_401_shows_error(self):
        api = MagicMock(spec=ApiClient)
        api.get_list.side_effect = ApiError(500, "server failure")
        page = fake_page()
        page.session.store.set("list_id", 1)
        view = list_detail_view(page, api)
        content = view.controls[0]
        assert any(isinstance(c, ft.Text) and "Could not load list" in c.value for c in content.controls)

    def test_generic_exception_shows_error(self):
        api = MagicMock(spec=ApiClient)
        api.get_list.side_effect = RuntimeError("net fail")
        page = fake_page()
        page.session.store.set("list_id", 1)
        view = list_detail_view(page, api)
        content = view.controls[0]
        assert any(isinstance(c, ft.Text) and "Could not load list" in c.value for c in content.controls)

    def test_move_at_boundary_does_not_crash(self):
        api = MagicMock(spec=ApiClient)
        items = [make_item(id=1, title="A"), make_item(id=2, title="B")]
        api.get_list.return_value = make_list(id=1, items=items)
        page = fake_page()
        page.session.store.set("list_id", 1)
        view = list_detail_view(page, api)
        first_row = view.controls[0].controls[0].content
        up_btn = first_row.controls[2].controls[0]
        up_btn.on_click(None)
        api.reorder_list_items.assert_not_called()

    def test_401_on_lists_triggers_logout(self):
        # covers line 237: handle_401 returns True → return
        api = MagicMock(spec=ApiClient)
        api.lists.side_effect = ApiError(401, "Unauthorized")
        page = fake_page()
        page.run_task = lambda fn, *a, **k: None  # handle_401 calls navigate_safe which needs run_task
        lists_view(page, api)
        api.logout.assert_called_once()

    def test_401_on_get_list_triggers_logout(self):
        # covers line 364: handle_401 returns True in open_list() → return
        api = MagicMock(spec=ApiClient)
        api.get_list.side_effect = ApiError(401, "Unauthorized")
        page = fake_page()
        page.run_task = lambda fn, *a, **k: None
        page.session.store.set("list_id", 1)
        list_detail_view(page, api)
        api.logout.assert_called_once()
