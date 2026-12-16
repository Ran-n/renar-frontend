#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 19:00:00.000000
Revised: 2026/12/14 18:35:16.033089

Tests for the shared "Add to list" picker dialog in views/library/lists_view.py: the
list rows (every list, from all pages), the inline new-list row, and the save retries.
Split out of test_lists_view.py to keep that file under the size limit.
"""

from unittest.mock import MagicMock

import flet as ft
from test_lists_view import fake_page, make_list

from api_client import ApiClient, ApiError
from views.library.lists_view import open_add_to_list_dialog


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
        api.all_lists.return_value = lists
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
        api.all_lists.side_effect = ApiError(500, "boom")
        page = fake_page()
        notify = MagicMock()
        open_add_to_list_dialog(page, api, notify, "film", 949, "Heat")
        dialog = page._dialogs[-1]
        assert "Could not load lists" in str(dialog.content.controls)
