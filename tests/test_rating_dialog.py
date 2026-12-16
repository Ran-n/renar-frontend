#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 00:00:00.000000
Revised: 2026/12/13 23:13:45.381103

Unit tests for views/title/rating_dialog.py — covers open_rating_dialog:
dialog construction with and without an existing rating, cancel/save/clear
action callbacks, and action-button presence rules (delete only shown when
a rating already exists). Uses a fake synchronous Page and exercises
all three ft.AlertDialog action callbacks directly.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
from tests_support_dialogs import add_dialogs

from views.title import rating_dialog
from views.title.rating_dialog import open_rating_dialog


def fake_page() -> SimpleNamespace:
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None))
    page.navigate = lambda route: None
    add_dialogs(page)
    return page


def _open(current: int | None = None) -> tuple:
    page = fake_page()
    on_save = MagicMock()
    open_rating_dialog(page, "Test Film", current, on_save=on_save)
    dialog = page._dialogs[-1]
    return page, dialog, on_save


class TestRatingDialogConstruction:
    def test_shows_dialog(self):
        page, dialog, _ = _open()
        assert dialog is not None
        assert isinstance(dialog, ft.AlertDialog)

    def test_title_is_the_title_arg(self):
        _, dialog, _ = _open()
        assert dialog.title.value == "Test Film"

    def test_no_delete_button_when_no_current_rating(self):
        _, dialog, _ = _open(current=None)
        assert len(dialog.actions) == 2
        icons = [a.icon for a in dialog.actions]
        assert ft.Icons.DELETE_OUTLINE not in icons

    def test_delete_button_present_when_current_rating_exists(self):
        _, dialog, _ = _open(current=75)
        assert len(dialog.actions) == 3
        icons = [a.icon for a in dialog.actions]
        assert ft.Icons.DELETE_OUTLINE in icons


class TestRatingDialogActions:
    def test_cancel_pops_dialog_without_calling_on_save(self):
        page, dialog, on_save = _open(current=50)
        cancel_btn = dialog.actions[0]
        assert cancel_btn.icon == ft.Icons.CLOSE
        cancel_btn.on_click(None)
        on_save.assert_not_called()
        assert len(page._dialogs) == 0

    def test_save_pops_dialog_and_calls_on_save_with_state_value(self):
        page, dialog, on_save = _open(current=60)
        save_btn = dialog.actions[-1]
        assert save_btn.icon == ft.Icons.CHECK
        save_btn.on_click(None)
        on_save.assert_called_once_with(60)
        assert len(page._dialogs) == 0

    def test_save_defaults_to_70_when_no_current_rating(self):
        page, dialog, on_save = _open(current=None)
        save_btn = dialog.actions[-1]
        save_btn.on_click(None)
        on_save.assert_called_once_with(70)

    def test_clear_pops_dialog_and_calls_on_save_with_none(self):
        page, dialog, on_save = _open(current=80)
        delete_btn = dialog.actions[1]
        assert delete_btn.icon == ft.Icons.DELETE_OUTLINE
        delete_btn.on_click(None)
        on_save.assert_called_once_with(None)
        assert len(page._dialogs) == 0


def _open_with_field(current: int | None = None):
    """Opens the dialog and hands back the gauge's text field too: the field is what Save reads."""
    page = fake_page()
    on_save = MagicMock()
    real_gauge = rating_dialog.build_rating_gauge
    fields = []

    def gauge_spy(page_, initial, on_change, *, field_sink=None):
        return real_gauge(page_, initial, on_change, field_sink=lambda f: (fields.append(f), field_sink(f)))

    with patch("views.title.rating_dialog.build_rating_gauge", side_effect=gauge_spy):
        open_rating_dialog(page, "Test Film", current, on_save=on_save)
    return page, page._dialogs[-1], on_save, fields[0]


def _snack_texts(page) -> list[str]:
    return [c.args[0].content.value for c in page.show_dialog.call_args_list if isinstance(c.args[0], ft.SnackBar)]


class TestSaveReadsTheTypedNumber:
    def test_a_typed_zero_saves_one_the_value_the_field_shows(self):
        page, dialog, on_save, field = _open_with_field(current=50)
        field.value = "0"
        dialog.actions[-1].on_click(None)
        on_save.assert_called_once_with(1)
        assert field.value == "1"

    def test_a_typed_number_above_the_gauge_saves_one_hundred(self):
        page, dialog, on_save, field = _open_with_field(current=50)
        field.value = "250"
        dialog.actions[-1].on_click(None)
        on_save.assert_called_once_with(100)

    def test_a_typed_number_in_range_is_saved_as_typed(self):
        page, dialog, on_save, field = _open_with_field(current=50)
        field.value = "37"
        dialog.actions[-1].on_click(None)
        on_save.assert_called_once_with(37)

    def test_a_blank_field_refuses_the_save_and_keeps_the_dialog_open(self):
        page, dialog, on_save, field = _open_with_field(current=50)
        field.value = ""
        dialog.actions[-1].on_click(None)
        on_save.assert_not_called()
        assert dialog.open is True
        assert _snack_texts(page) == ["Enter a rating from 1 to 100"]
