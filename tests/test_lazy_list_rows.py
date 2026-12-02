#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 22:29:47.970575
Revised: 2026/11/29 22:29:47.970575

views/lazy_list.py: a row whose builder raises shows an error tile in its own place, so
the rest of the list keeps its order and the gap says the item failed.
"""

import logging
from types import SimpleNamespace

import flet as ft
from tests_support_license import shown_texts

from views.lazy_list import _build_row, _row_error_tile


def _page():
    return SimpleNamespace(_renar_lang="en", theme_mode=ft.ThemeMode.DARK, width=400, height=800)


def test_the_error_tile_says_the_item_could_not_be_shown():
    tile = _row_error_tile(_page())
    assert shown_texts(tile) == ["This item couldn't be shown"]


def test_the_error_tile_is_drawn_in_the_error_colour():
    tile = _row_error_tile(_page())
    text = tile.content
    assert text.color == ft.Colors.ERROR


def test_a_row_that_builds_is_shown_as_built():
    row = _build_row(lambda item: ft.Text(item["label"]), {"label": "Heat"}, _page())
    assert shown_texts(row) == ["Heat"]


def test_a_row_builder_that_raises_gives_the_error_tile_and_logs_it(caplog):
    def broken(item):
        raise ValueError("bad row")

    with caplog.at_level(logging.ERROR, logger="views.lazy_list"):
        row = _build_row(broken, {"id": 7}, _page())
    assert shown_texts(row) == ["This item couldn't be shown"]
    assert any(record.exc_info for record in caplog.records)
    assert "{'id': 7}" in caplog.text
