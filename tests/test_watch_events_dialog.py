#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 10:00:00.000000
Revised: 2026/12/13 22:50:29.046310

Unit tests for views/title/watch_events_dialog.py: the list of watch-throughs
is built inside the load's error handling, so one row that cannot be drawn
shows the load-failed line instead of leaving the spinner up.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft

from api_client import ApiClient
from views.title.watch_events_dialog import WatchEventsDialog, WatchScope

LOAD_FAILED = "Could not load rating history"


def fake_page() -> SimpleNamespace:
    return SimpleNamespace(_renar_lang="en", update=MagicMock(), show_dialog=MagicMock())


def make_dialog(events: list[dict]) -> tuple[WatchEventsDialog, MagicMock]:
    api = MagicMock(spec=ApiClient)
    api.list_rewatch_events.return_value = events
    dialog = WatchEventsDialog(fake_page(), api, WatchScope(3, None, None), MagicMock())
    dialog.load_failed = LOAD_FAILED
    return dialog, api


class TestRowsThatCannotBeDrawn:
    def test_a_row_that_raises_shows_the_load_failed_line_not_a_spinner(self):
        dialog, _api = make_dialog([{"id": 1, "watched_at": "2026-01-01"}])
        dialog.row = MagicMock(side_effect=ValueError("bad row"))
        dialog.load()
        shown = dialog._list.controls
        assert len(shown) == 1
        assert isinstance(shown[0], ft.Text)
        assert shown[0].value == LOAD_FAILED

    def test_a_failing_request_shows_the_load_failed_line(self):
        dialog, api = make_dialog([])
        api.list_rewatch_events.side_effect = RuntimeError("down")
        dialog.load()
        assert dialog._list.controls[0].value == LOAD_FAILED

    def test_rows_that_draw_are_shown_in_order(self):
        dialog, _api = make_dialog([{"id": 1}, {"id": 2}])
        dialog.row = lambda event: ft.Text(f"row {event['id']}")
        dialog.load()
        assert [c.value for c in dialog._list.controls] == ["row 1", "row 2"]

    def test_no_events_shows_the_empty_line(self):
        dialog, _api = make_dialog([])
        dialog.load()
        assert dialog._list.controls[0].value == "No rewatches yet"
