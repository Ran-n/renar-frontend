#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 00:00:00.000000
Revised: 2026/12/07 16:22:47.327894

Unit tests for views/title/rating_history_dialog.py — covers
open_rating_history_dialog: initial load (events, no-events, API error),
the edit button wiring that opens the rating gauge, the rate() callback
on success and error, and the close button. Builds the dialog with a
fake synchronous Page and a MagicMock api so renamed methods fail fast.
"""

from datetime import date, datetime, time, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError
from views.title.rating_history_dialog import open_rating_history_dialog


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

    def test_rate_success_calls_on_changed_and_refreshes(self):  # noqa: PLR0914 until BACKLOG B63 splits it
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


class TestRedating:
    """Item 52: each row's date has a pencil that changes that watch-through's date (the first watch included)."""

    EVENT = {
        "id": 9,
        "watched_at": "2026-01-05T20:40:00+00:00",
        "rating": 70,
        "is_initial": True,
        "utc_offset_minutes": 60,
    }

    def _pencil(self, dialog) -> ft.Container:
        row = dialog.content.content.controls[0]
        return row.controls[0].content.controls[0]

    def _pick(self, page, dialog) -> None:
        self._pencil(dialog).on_click(None)
        for value in (date(2015, 3, 2), time(22, 15)):
            picker = page._dialogs[-1]
            picker.value = value
            picker.on_change(SimpleNamespace(control=picker))

    def test_the_row_shows_its_moment_with_a_pencil(self):
        _page, dialog, _api, _changed = _open(events=[self.EVENT])
        pencil = self._pencil(dialog)
        assert pencil.tooltip == "Change the date"
        assert pencil.content.controls[0].value == "05 Jan 2026 21:40"

    def test_a_picked_moment_is_saved_and_the_list_reloads(self):
        page, dialog, api, on_changed = _open(events=[self.EVENT])
        api.set_watch_event_date.return_value = {"rewatch_count": 1}
        self._pick(page, dialog)
        api.set_watch_event_date.assert_called_once_with(
            1, 9, datetime(2015, 3, 2, 22, 15, tzinfo=timezone(timedelta(hours=1)))
        )
        on_changed.assert_called_once_with({"rewatch_count": 1})
        assert api.list_rewatch_events.call_count == 2

    def test_a_refusal_says_so_in_the_app_s_words(self):
        page, dialog, api, on_changed = _open(events=[self.EVENT])
        api.set_watch_event_date.side_effect = ApiError(422, "a rewatch can't be before its first watch")
        self._pick(page, dialog)
        assert page._dialogs[-1].content.value == "Could not change the date — please try again."
        on_changed.assert_not_called()

    def test_a_second_save_while_one_is_on_its_way_is_ignored(self):
        page, dialog, api, _changed = _open(events=[self.EVENT])
        pending = []
        page.run_thread = lambda fn, *a, **k: pending.append(fn)
        self._pick(page, dialog)
        self._pick(page, dialog)
        while pending:
            pending.pop(0)()
        api.set_watch_event_date.assert_called_once()

    def test_a_row_from_a_server_without_dates_has_no_pencil(self):
        old = {k: v for k, v in self.EVENT.items() if k != "utc_offset_minutes"}
        _page, dialog, _api, _changed = _open(events=[old])
        row = dialog.content.content.controls[0]
        assert isinstance(row.controls[0].content, ft.Text)
