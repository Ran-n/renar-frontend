#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 23:13:05.692772
Revised: 2026/12/13 23:15:00.402561

Tests for views/single_action.py: a second call is dropped while the first one runs, and the flag is released in every
outcome, a 401 included (it calls neither callback).
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from api_client import ApiError
from views import ui
from views.single_action import SingleAction


class FakePage:
    def __init__(self):
        self._renar_lang = "en"
        self.threads: list = []
        self.run_thread = self.threads.append
        self.run_task = MagicMock()
        self.update = MagicMock()
        self.show_dialog = MagicMock()
        self.views: list = []

    def run_pending(self):
        self.threads.pop(0)()


def _single(on_error=None):
    page = FakePage()
    return SingleAction(page, MagicMock(), on_error or MagicMock()), page


def test_a_second_call_is_dropped_while_the_first_one_runs():
    single, page = _single()
    single.run(MagicMock(), MagicMock())
    single.run(MagicMock(), MagicMock())
    assert len(page.threads) == 1


def test_a_401_releases_the_flag_and_the_next_call_runs(monkeypatch):
    navigated = MagicMock()
    monkeypatch.setattr(ui, "navigate_safe", navigated)
    single, page = _single()
    on_success = MagicMock()
    single.run(MagicMock(side_effect=ApiError(401, "Unauthorized")), on_success)
    page.run_pending()
    navigated.assert_called_once()
    on_success.assert_not_called()
    single.run(MagicMock(), on_success)
    page.run_pending()
    on_success.assert_called_once_with()


def test_a_failed_call_is_reported_and_releases_the_flag():
    on_error = MagicMock()
    single, page = _single(on_error)
    single.run(MagicMock(side_effect=ApiError(500, "no")), MagicMock())
    page.run_pending()
    on_error.assert_called_once()
    single.run(MagicMock(), MagicMock())
    assert len(page.threads) == 1


def test_a_success_keeps_the_flag_until_on_success_is_done():
    single, page = _single()
    seen: list[int] = []

    def on_success():
        single.run(MagicMock(), MagicMock())  # still running: dropped
        seen.append(len(page.threads))

    single.run(MagicMock(), on_success)
    page.run_pending()
    assert seen == [0]
    single.run(MagicMock(), MagicMock())
    assert len(page.threads) == 1


@pytest.mark.parametrize("error", [ApiError(409, "conflict"), OSError("down")])
def test_any_failure_releases_the_flag(error):
    single, page = _single()
    single.run(MagicMock(side_effect=error), MagicMock())
    page.run_pending()
    single.run(MagicMock(), MagicMock())
    assert len(page.threads) == 1


def test_a_call_on_a_control_still_busy_is_dropped_without_keeping_the_flag():
    single, page = _single()
    busy = SimpleNamespace(_renar_busy=True)
    single.run(MagicMock(), MagicMock(), busy_control=busy)
    single.run(MagicMock(), MagicMock())
    assert len(page.threads) == 1
