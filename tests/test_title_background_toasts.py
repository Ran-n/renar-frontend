#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 02:35:00.000000
Revised: 2026/12/14 01:48:25.012416

The title screen's background toasts (`views/title/title_view.py`) are not shown once the reader has left the title:
a failed watch-history load shows nothing over another screen, and the season-finished cue is kept off it too. The
state itself still moves (the watch buttons stay off while the history is unknown).
"""

from unittest.mock import MagicMock, patch

import flet as ft
import test_title_view as title_tests
from test_title_view import _SUMMARY, _build_show

ROUTE_CHECK = "views.title.title_view.on_title_route"


def _build_with_failing_history(*, on_title: bool):
    real_make_api = title_tests.make_api

    def make_failing_api():
        api = real_make_api()
        api.list_episodes.side_effect = RuntimeError("history down")
        return api

    with patch.object(title_tests, "make_api", make_failing_api), patch(ROUTE_CHECK, return_value=on_title):
        return _build_show({"completed_seasons": [], "season_ratings": []})


def _notified(notify: MagicMock, text: str) -> bool:
    return any(call.args and call.args[0] == text for call in notify.call_args_list)


HISTORY_TOAST = "Could not load what you have watched"


def test_a_failed_watch_history_load_is_toasted_while_the_title_is_on_screen():
    _view, _page, _api, notify = _build_with_failing_history(on_title=True)
    assert _notified(notify, HISTORY_TOAST)


def test_a_failed_watch_history_load_is_not_toasted_once_the_reader_has_left():
    view, _page, _api, notify = _build_with_failing_history(on_title=False)
    assert not _notified(notify, HISTORY_TOAST)
    assert isinstance(view, ft.View)


def test_the_season_finished_cue_is_not_toasted_once_the_reader_has_left():
    view, page, api, notify = title_tests._build_show({"completed_seasons": [], "season_ratings": []})
    api.set_episode.return_value = _SUMMARY | {"season_completed": True}
    page.route = "/library"
    check = next(
        c
        for c in title_tests._all_controls(title_tests._body(view))
        if isinstance(c, ft.IconButton) and c.icon == ft.Icons.RADIO_BUTTON_UNCHECKED
    )
    check.on_click(None)
    assert not _notified(notify, "Season finished — you can rate it now")
    assert title_tests._rate_holder(view).visible is True
