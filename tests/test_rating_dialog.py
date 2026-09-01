#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 00:00:00.000000
Revised: 2026/08/27 00:00:00.000000

Unit tests for views/title/rating_dialog.py — covers open_rating_dialog:
dialog construction with and without an existing rating, cancel/save/clear
action callbacks, and action-button presence rules (delete only shown when
a rating already exists). Uses a fake synchronous Page and exercises
all three ft.AlertDialog action callbacks directly.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft

from views.title.rating_dialog import open_rating_dialog


def fake_page() -> SimpleNamespace:
    dialogs: list = []
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None))
    page.navigate = lambda route: None
    page._dialogs = dialogs
    page.show_dialog = lambda d: dialogs.append(d)
    page.pop_dialog = lambda: dialogs.pop() if dialogs else None
    return page


def _open(current: int | None = None) -> tuple:
    page = fake_page()
    on_save = MagicMock()
    open_rating_dialog(page, "Test Film", current, on_save)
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
