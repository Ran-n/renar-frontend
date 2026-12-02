#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 18:06:30.242926
Revised: 2026/12/01 10:32:42.102233

Tests for the pure helpers in views/title/rewatch_widget.py: the tally-mark
icon's outline/filled color switch. Also covers
open_rewatch_history_dialog: initial load (events, no-events, API error),
delete button wiring, and the remove() callback on success and failure.
"""

from datetime import UTC, date, datetime, time, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import flet.canvas as cv
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError
from views.title.rewatch_widget import (
    make_rewatch_arc_shapes,
    open_rewatch_history_dialog,
)


def fake_page() -> SimpleNamespace:
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None))
    page.navigate = lambda route: None
    page.run_task = lambda *a, **k: None
    add_dialogs(page)
    return page


def make_event(**overrides) -> dict:
    base = {"id": 1, "watched_at": "2026-08-01T10:00:00", "is_initial": False}
    base.update(overrides)
    return base


def _open(events=None, api_error=False) -> tuple:
    page = fake_page()
    api = MagicMock(spec=ApiClient)
    on_changed = MagicMock()
    if api_error:
        api.list_rewatch_events.side_effect = RuntimeError("boom")
    else:
        api.list_rewatch_events.return_value = events if events is not None else []
    open_rewatch_history_dialog(
        page, api, item_id=1, title="Test Film", season=None, episode=None, on_changed=on_changed
    )
    dialog = page._dialogs[-1]
    return page, dialog, api, on_changed


class TestMakeRewatchArcShapes:
    def test_zero_count_uses_the_muted_color(self):
        shapes = make_rewatch_arc_shapes(0)
        assert all(s.paint.color == ft.Colors.ON_SURFACE_VARIANT for s in shapes)

    def test_positive_count_uses_the_accent_color(self):
        shapes = make_rewatch_arc_shapes(3)
        assert all(s.paint.color == ft.Colors.PRIMARY for s in shapes)

    def test_always_returns_three_line_segments(self):
        assert len(make_rewatch_arc_shapes(1)) == 3
        assert all(isinstance(s, cv.Line) for s in make_rewatch_arc_shapes(1))


class TestOpenRewatchHistoryDialog:
    def test_shows_dialog(self):
        _, dialog, _, _ = _open()
        assert isinstance(dialog, ft.AlertDialog)

    def test_no_events_shows_no_rewatches_message(self):
        _, dialog, _, _ = _open(events=[])
        list_col = dialog.content.content
        assert any("No rewatches" in (c.value or "") for c in list_col.controls if isinstance(c, ft.Text))

    def test_initial_watch_events_are_excluded_from_list(self):
        events = [make_event(id=1, is_initial=True), make_event(id=2, is_initial=False)]
        _, dialog, _, _ = _open(events=events)
        list_col = dialog.content.content
        assert len(list_col.controls) == 1

    def test_api_error_shows_could_not_load_message(self):
        _, dialog, _, _ = _open(api_error=True)
        list_col = dialog.content.content
        assert any("Could not load" in (c.value or "") for c in list_col.controls if isinstance(c, ft.Text))

    def test_events_shown_as_rows(self):
        ev = make_event()
        _, dialog, _, _ = _open(events=[ev])
        list_col = dialog.content.content
        assert any(isinstance(c, ft.Row) for c in list_col.controls)

    def test_event_row_has_delete_button(self):
        ev = make_event()
        _, dialog, _, _ = _open(events=[ev])
        list_col = dialog.content.content
        row = next(c for c in list_col.controls if isinstance(c, ft.Row))
        assert any(isinstance(c, ft.IconButton) and c.icon == ft.Icons.DELETE_OUTLINE for c in row.controls)

    def test_close_button_pops_dialog(self):
        page, dialog, _, _ = _open()
        close_btn = dialog.title.controls[-1]
        assert close_btn.icon == ft.Icons.CLOSE
        close_btn.on_click(None)
        assert len(page._dialogs) == 0

    @staticmethod
    def _confirm_delete(row):
        row.controls[-1].on_click(None)
        assert row.controls[0].value == "Remove this rewatch?"
        row.controls[-1].on_click(None)

    def test_deleting_asks_in_place_first(self):
        """Regression: one tap on the small bin removed a rewatch for good."""
        _, dialog, api, _ = _open(events=[make_event(id=7)])
        row = dialog.content.content.controls[0]
        row.controls[-1].on_click(None)
        api.delete_rewatch_event.assert_not_called()
        cancel = row.controls[1]
        cancel.on_click(None)
        assert row.controls[-1].tooltip == "Remove this rewatch"
        api.delete_rewatch_event.assert_not_called()

    def test_rows_show_the_local_date_and_time(self):
        """Regression: the raw UTC timestamp was shown."""
        _, dialog, _, _ = _open(events=[make_event(watched_at="2026-08-18T14:33:20+00:00")])
        moment = datetime(2026, 8, 18, 14, 33, tzinfo=UTC).astimezone()
        assert dialog.content.content.controls[0].controls[0].content.value == f"{moment:%d Aug %Y %H:%M}"

    def test_the_dialog_opens_before_anything_is_fetched(self):
        """Regression: the request ran on the UI loop, freezing the app until
        the server answered."""
        page = fake_page()
        page.run_thread = lambda fn, *a, **k: None
        api = MagicMock(spec=ApiClient)
        open_rewatch_history_dialog(page, api, 1, "Film", None, None, MagicMock())
        assert len(page._dialogs) == 1
        api.list_rewatch_events.assert_not_called()

    def test_an_expired_session_signs_out(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        api.list_rewatch_events.side_effect = ApiError(401, "Could not validate credentials")
        open_rewatch_history_dialog(page, api, 1, "Film", None, None, MagicMock())
        api.logout.assert_called_once()

    def test_a_second_tap_while_removing_is_ignored(self):
        page, dialog, api, _ = _open(events=[make_event(id=7)])
        waiting = []
        page.run_thread = lambda fn, *a, **k: waiting.append(fn)
        row = dialog.content.content.controls[0]
        row.controls[-1].on_click(None)
        row.controls[-1].on_click(None)
        row.controls[-1].on_click(None)
        assert len(waiting) == 1

    def test_a_failed_removal_can_be_tried_again(self):
        _, dialog, api, on_changed = _open(events=[make_event(id=7)])
        api.delete_rewatch_event.side_effect = [RuntimeError("down"), {"rewatch_count": 0}]
        row = dialog.content.content.controls[0]
        row.controls[-1].on_click(None)
        row.controls[-1].on_click(None)
        row.controls[-1].on_click(None)
        on_changed.assert_called_once_with({"rewatch_count": 0})

    def test_remove_calls_delete_rewatch_event_and_on_changed(self):
        ev = make_event(id=7)
        page, dialog, api, on_changed = _open(events=[ev])
        summary = {"rewatch_count": 0}
        api.delete_rewatch_event.return_value = summary
        list_col = dialog.content.content
        row = next(c for c in list_col.controls if isinstance(c, ft.Row))
        self._confirm_delete(row)
        api.delete_rewatch_event.assert_called_once_with(1, 7)
        on_changed.assert_called_once_with(summary)

    def test_remove_error_does_not_call_on_changed(self):
        ev = make_event(id=9)
        page, dialog, api, on_changed = _open(events=[ev])
        api.delete_rewatch_event.side_effect = RuntimeError("network error")
        list_col = dialog.content.content
        row = next(c for c in list_col.controls if isinstance(c, ft.Row))
        self._confirm_delete(row)
        on_changed.assert_not_called()


class TestRedating:
    """Item 52: each row's date has a pencil that changes that watch-through's date."""

    EVENT = {
        "id": 9,
        "watched_at": "2026-01-05T20:40:00+00:00",
        "rating": 70,
        "is_initial": False,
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
