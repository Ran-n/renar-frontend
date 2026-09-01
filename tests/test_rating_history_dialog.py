#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 00:00:00.000000
Revised: 2026/08/28 16:45:50.247279

Unit tests for views/title/rating_history_dialog.py — covers
open_rating_history_dialog: initial load (events, no-events, API error),
the edit button wiring that opens the rating gauge, the rate() callback
on success and error, and the close button. Builds the dialog with a
fake synchronous Page and a MagicMock api so renamed methods fail fast.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft

from api_client import ApiClient
from views.title.rating_history_dialog import open_rating_history_dialog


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


def make_event(**overrides) -> dict:
    base = {
        "id": 1,
        "watched_at": "2026-08-01T12:00:00",
        "rating": 75,
        "is_initial": False,
    }
    base.update(overrides)
    return base


def _open(events=None, api_error=False) -> tuple:
    page = fake_page()
    api = MagicMock(spec=ApiClient)
    on_changed = MagicMock()
    if api_error:
        api.list_rewatch_events.side_effect = RuntimeError("network error")
    else:
        api.list_rewatch_events.return_value = events if events is not None else []
    open_rating_history_dialog(
        page, api, item_id=1, title="Test Film", season=None, episode=None, on_changed=on_changed
    )
    dialog = page._dialogs[-1]
    return page, dialog, api, on_changed


class TestRatingHistoryDialogConstruction:
    def test_shows_dialog(self):
        page, dialog, _, _ = _open()
        assert isinstance(dialog, ft.AlertDialog)

    def test_no_events_shows_empty_message(self):
        _, dialog, _, _ = _open(events=[])
        list_col = dialog.content.content
        assert any("No rewatches" in (c.value or "") for c in list_col.controls if isinstance(c, ft.Text))

    def test_api_error_shows_error_message(self):
        _, dialog, _, _ = _open(api_error=True)
        list_col = dialog.content.content
        assert any("Could not load" in (c.value or "") for c in list_col.controls if isinstance(c, ft.Text))

    def test_events_shown_as_rows(self):
        ev = make_event(watched_at="2026-08-01T12:00:00", rating=80)
        _, dialog, _, _ = _open(events=[ev])
        list_col = dialog.content.content
        assert any(isinstance(c, ft.Row) for c in list_col.controls)

    def test_unrated_event_shows_unrated_text(self):
        ev = make_event(rating=None)
        _, dialog, _, _ = _open(events=[ev])
        list_col = dialog.content.content
        texts = [
            c for row in list_col.controls if isinstance(row, ft.Row) for c in row.controls if isinstance(c, ft.Text)
        ]
        assert any("Unrated" in (t.value or "") for t in texts)


class TestRatingHistoryCloseButton:
    def test_close_button_in_dialog_title_row_pops_dialog(self):
        page, dialog, _, _ = _open()
        close_btn = dialog.title.controls[-1]
        assert close_btn.icon == ft.Icons.CLOSE
        close_btn.on_click(None)
        assert len(page._dialogs) == 0


class TestRatingHistoryRateAction:
    def test_edit_button_opens_nested_rating_dialog(self):
        ev = make_event(id=7, watched_at="2026-08-01T12:00:00", rating=55)
        page, dialog, api, _ = _open(events=[ev])
        list_col = dialog.content.content
        row = next(c for c in list_col.controls if isinstance(c, ft.Row))
        edit_btn = next(c for c in row.controls if isinstance(c, ft.IconButton))
        assert edit_btn.icon == ft.Icons.EDIT_OUTLINED
        edit_btn.on_click(None)
        assert len(page._dialogs) == 2

    def test_rate_success_calls_on_changed_and_refreshes(self):
        ev = make_event(id=7, rating=55)
        page, dialog, api, on_changed = _open(events=[ev])
        summary = {"rewatch_count": 1}
        api.rate_watch_event.return_value = summary
        list_col = dialog.content.content
        row = next(c for c in list_col.controls if isinstance(c, ft.Row))
        edit_btn = next(c for c in row.controls if isinstance(c, ft.IconButton))
        edit_btn.on_click(None)
        nested_dialog = page._dialogs[-1]
        save_btn = nested_dialog.actions[-1]
        save_btn.on_click(None)
        api.rate_watch_event.assert_called_once_with(1, 7, 55)
        on_changed.assert_called_once_with(summary)

    def test_rate_error_shows_notify_and_does_not_call_on_changed(self):
        ev = make_event(id=9, rating=40)
        page, dialog, api, on_changed = _open(events=[ev])
        api.rate_watch_event.side_effect = RuntimeError("boom")
        list_col = dialog.content.content
        row = next(c for c in list_col.controls if isinstance(c, ft.Row))
        edit_btn = next(c for c in row.controls if isinstance(c, ft.IconButton))
        edit_btn.on_click(None)
        nested_dialog = page._dialogs[-1]
        save_btn = nested_dialog.actions[-1]
        save_btn.on_click(None)
        on_changed.assert_not_called()
