#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/24 12:40:02.278231
Revised: 2026/11/25 10:53:01.258119

Unit tests for views/library/lists_view.py — the "My Lists" overview,
single-list browse screen, and the shared "Add to list…" picker dialog.
Builds the real widget tree with a fake Page (synchronous run_thread, no
real Flutter runtime) and a MagicMock ApiClient instead of a live backend.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError
from views.library.lists_view import list_detail_view, lists_view, open_add_to_list_dialog
from views.ui import make_notifier


def fake_page() -> SimpleNamespace:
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
    add_dialogs(page)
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


class TestRapidMoves:
    def _view(self):
        api = MagicMock(spec=ApiClient)
        api.get_list.side_effect = lambda _id: make_list(
            id=1, items=[make_item(id=n, title=t) for n, t in ((1, "A"), (2, "B"), (3, "C"))]
        )
        page = fake_page()
        page.session.store.set("list_id", 1)
        return list_detail_view(page, api), api, page

    @staticmethod
    def _arrow(view, title, which):
        row = next(c.content for c in view.controls[0].controls if c.content.controls[1].value == title)
        return row.controls[2].controls[which]

    @staticmethod
    def _titles(view):
        return [c.content.controls[1].value for c in view.controls[0].controls]

    def test_a_second_move_builds_on_the_first(self):
        """Regression: it started from the order before the first one, which
        was undone."""
        view, api, page = self._view()
        held = []
        page.run_thread = lambda fn, *a, **k: held.append(fn)
        self._arrow(view, "C", 0).on_click(None)
        self._arrow(view, "C", 0).on_click(None)
        assert self._titles(view) == ["C", "A", "B"]
        assert len(held) == 1
        held.pop()()
        api.reorder_list_items.assert_called_once_with(1, [3, 1, 2])

    def test_a_move_during_the_request_is_sent_after_it(self):
        view, api, _page = self._view()
        taps = [lambda: self._arrow(view, "C", 0).on_click(None)]
        api.reorder_list_items.side_effect = lambda *a: taps.pop()() if taps else None
        self._arrow(view, "C", 0).on_click(None)
        assert [call.args[1] for call in api.reorder_list_items.call_args_list] == [[1, 3, 2], [3, 1, 2]]

    def test_a_refused_move_goes_back(self):
        view, api, _page = self._view()
        api.reorder_list_items.side_effect = RuntimeError("down")
        self._arrow(view, "C", 0).on_click(None)
        assert self._titles(view) == ["A", "B", "C"]

    def test_the_arrows_say_what_they_do(self):
        view, _api, _page = self._view()
        assert self._arrow(view, "B", 0).tooltip == "Move up"
        assert self._arrow(view, "B", 1).tooltip == "Move down"


class TestAddToListDialog:
    def test_a_failed_second_half_does_not_make_the_list_twice(self):
        """Regression: creating the list worked, adding to it didn't, and
        trying again made a second list of the same name."""
        page, api, notify = self._open([])
        api.create_list.return_value = make_list(id=9, name="Rewatch")
        api.add_list_item.side_effect = [RuntimeError("down"), None]
        page._dialogs[-1].content.controls[-1].on_click(None)
        dialog = page._dialogs[-1]
        dialog.content.controls[0].value = "Rewatch"
        dialog.actions[0].on_click(None)
        dialog.actions[0].on_click(None)
        api.create_list.assert_called_once_with("Rewatch")
        notify.assert_called_with('Added to "Rewatch"')

    def test_a_name_changed_before_trying_again_is_kept(self):
        page, api, _notify = self._open([])
        api.create_list.return_value = make_list(id=9, name="Rewatch")
        api.add_list_item.side_effect = [RuntimeError("down"), None]
        page._dialogs[-1].content.controls[-1].on_click(None)
        dialog = page._dialogs[-1]
        dialog.content.controls[0].value = "Rewatch"
        dialog.actions[0].on_click(None)
        dialog.content.controls[0].value = "Again"
        dialog.actions[0].on_click(None)
        api.rename_list.assert_called_once_with(9, "Again")

    def test_two_taps_make_one_list(self):
        page, api, _notify = self._open([])
        api.create_list.return_value = make_list(id=9, name="Rewatch")
        page._dialogs[-1].content.controls[-1].on_click(None)
        dialog = page._dialogs[-1]
        dialog.content.controls[0].value = "Rewatch"
        held = []
        page.run_thread = lambda fn, *a, **k: held.append(fn)
        dialog.actions[0].on_click(None)
        dialog.content.controls[0].on_submit(None)
        assert len(held) == 1

    def test_many_lists_scroll_inside_the_dialog(self):
        """Regression: they ran off the dialog, "New list…" out of reach."""
        page, _api, _notify = self._open([make_list(id=n) for n in range(40)])
        body = page._dialogs[-1].content
        assert body.scroll == ft.ScrollMode.AUTO
        assert body.height < 40 * 56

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


def _lists_api() -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.lists.return_value = []
    return api


class TestRetryAfterAFailedSave:
    """Regression: the retry closed the error's SnackBar and left the dialog
    open, so saving again made a second list."""

    @staticmethod
    def _save_twice(page, name="Mine"):
        dialog = page._dialogs[-1]
        dialog.content.controls[0].value = name
        dialog.actions[0].on_click(None)
        assert dialog.open is True
        dialog.actions[0].on_click(None)
        assert dialog.open is False

    def test_creating_a_list(self):
        page, api = fake_page(), _lists_api()
        view = lists_view(page, api)
        api.create_list.side_effect = [RuntimeError("down"), {"id": 1}]
        view.appbar.actions[0].on_click(None)
        self._save_twice(page)

    def test_renaming_a_list(self):
        page, api = fake_page(), _lists_api()
        api.lists.return_value = [{"id": 1, "name": "Mine", "item_count": 0}]
        view = lists_view(page, api)
        api.rename_list.side_effect = [RuntimeError("down"), {}]
        tile = view.controls[0].controls[0].content
        tile.trailing.items[0].on_click(None)
        self._save_twice(page)

    def test_adding_to_a_list(self):
        page, api = fake_page(), _lists_api()
        api.lists.return_value = [{"id": 1, "name": "Mine", "item_count": 0}]
        notify = make_notifier(page)
        open_add_to_list_dialog(page, api, notify, "film", 5, "Alien")
        picker = page._dialogs[-1]
        api.add_list_item.side_effect = [RuntimeError("down"), {}]
        picker.content.controls[0].on_click(None)
        assert picker.open is True
        picker.content.controls[0].on_click(None)
        assert picker.open is False

    def test_adding_to_a_new_list(self):
        page, api = fake_page(), _lists_api()
        open_add_to_list_dialog(page, api, make_notifier(page), "film", 5, "Alien")
        page._dialogs[-1].content.controls[-1].on_click(None)
        api.create_list.return_value = {"id": 9}
        api.add_list_item.side_effect = [RuntimeError("down"), {}]
        self._save_twice(page)
        api.create_list.assert_called_once()
