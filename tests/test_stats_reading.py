#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:34:15.138006
Revised: 2026/12/10 10:34:15.138006


Stats' reading cards (views/stats/stats_reading.py, TODO 64): the numbers
from GET /stats, a zero library, and an older server's payload (no reading
keys) hiding the row with one WARNING.
"""

import logging
from unittest.mock import MagicMock

import flet as ft
import pytest

from views.stats import stats_reading
from views.stats.stats_reading import reading_controls

ACC = {"aqua": "#0af", "red": "#f00", "yellow": "#ff0"}


def _texts(control) -> list[str]:
    found = []
    if isinstance(control, ft.Text) and isinstance(control.value, str):
        found.append(control.value)
    for child in getattr(control, "controls", None) or []:
        found.extend(_texts(child))
    content = getattr(control, "content", None)
    if content is not None and not isinstance(content, str):
        found.extend(_texts(content))
    return found


@pytest.fixture(autouse=True)
def _fresh_warning_state(monkeypatch):
    monkeypatch.setitem(stats_reading._warned, "missing", False)


def test_the_three_cards_show_the_payload_numbers():
    (row,) = reading_controls({"books_read": 4, "books_reading": 2, "pages_read": 1900}, ACC, lambda s: s)
    texts = _texts(row)
    assert {"4", "2", "1900"} <= set(texts)
    assert {"Books read", "Reading now", "Pages read"} <= set(texts)


def test_a_library_with_no_books_shows_zeros():
    (row,) = reading_controls({"books_read": 0, "books_reading": 0, "pages_read": 0}, ACC, lambda s: s)
    assert _texts(row).count("0") == 3


def test_a_payload_without_the_keys_hides_the_row_and_warns_once(caplog):
    with caplog.at_level(logging.WARNING, logger=stats_reading.__name__):
        assert reading_controls({"films_watched": 3}, ACC, lambda s: s) == []
        assert reading_controls({"films_watched": 3}, ACC, lambda s: s) == []
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "books_read" in warnings[0].getMessage()


def test_the_cards_take_their_labels_from_the_translator():
    translate = MagicMock(side_effect=lambda s: f"<{s}>")
    reading_controls({"books_read": 1, "books_reading": 1, "pages_read": 1}, ACC, translate)
    translate.assert_any_call("Books read")
    translate.assert_any_call("Reading now")
    translate.assert_any_call("Pages read")
