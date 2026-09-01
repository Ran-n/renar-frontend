#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 00:00:00.000000
Revised: 2026/08/27 00:00:00.000000

Unit tests for views/title/mark_earlier_dialog.py — covers both
open_mark_earlier_dialog and open_unmark_later_dialog: dialog construction,
the cancel (close) action that just dismisses, and the confirm action that
dismisses then fires on_confirm. Uses a fake synchronous Page (no Flutter
runtime needed — dialogs are pure ft.AlertDialog construction + callback wiring).
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft

from views.title.mark_earlier_dialog import open_mark_earlier_dialog, open_unmark_later_dialog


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


class TestOpenMarkEarlierDialog:
    def _open(self, count=3):
        page = fake_page()
        on_confirm = MagicMock()
        open_mark_earlier_dialog(page, count, on_confirm)
        dialog = page._dialogs[-1]
        return page, dialog, on_confirm

    def test_shows_dialog_with_count_in_content(self):
        page, dialog, _ = self._open(count=5)
        assert "5" in dialog.content.value

    def test_dialog_has_two_action_buttons(self):
        _, dialog, _ = self._open()
        assert len(dialog.actions) == 2

    def test_close_button_pops_dialog_without_calling_on_confirm(self):
        page, dialog, on_confirm = self._open()
        close_btn = dialog.actions[0]
        assert close_btn.icon == ft.Icons.CLOSE
        close_btn.on_click(None)
        on_confirm.assert_not_called()
        assert len(page._dialogs) == 0

    def test_confirm_button_pops_dialog_and_calls_on_confirm(self):
        page, dialog, on_confirm = self._open()
        confirm_btn = dialog.actions[1]
        assert confirm_btn.icon == ft.Icons.CHECK
        confirm_btn.on_click(None)
        on_confirm.assert_called_once()
        assert len(page._dialogs) == 0

    def test_title_text_contains_mark_earlier(self):
        _, dialog, _ = self._open()
        assert "earlier" in dialog.title.value.lower() or "Mark" in dialog.title.value


class TestOpenUnmarkLaterDialog:
    def _open(self, count=2):
        page = fake_page()
        on_confirm = MagicMock()
        open_unmark_later_dialog(page, count, on_confirm)
        dialog = page._dialogs[-1]
        return page, dialog, on_confirm

    def test_shows_dialog_with_count_in_content(self):
        _, dialog, _ = self._open(count=4)
        assert "4" in dialog.content.value

    def test_dialog_has_two_action_buttons(self):
        _, dialog, _ = self._open()
        assert len(dialog.actions) == 2

    def test_close_button_pops_dialog_without_calling_on_confirm(self):
        page, dialog, on_confirm = self._open()
        close_btn = dialog.actions[0]
        close_btn.on_click(None)
        on_confirm.assert_not_called()
        assert len(page._dialogs) == 0

    def test_confirm_button_pops_dialog_and_calls_on_confirm(self):
        page, dialog, on_confirm = self._open()
        confirm_btn = dialog.actions[1]
        confirm_btn.on_click(None)
        on_confirm.assert_called_once()
        assert len(page._dialogs) == 0

    def test_title_text_contains_unmark_later(self):
        _, dialog, _ = self._open()
        assert "later" in dialog.title.value.lower() or "Unmark" in dialog.title.value
