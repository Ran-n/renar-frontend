#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/11/29 16:25:48.557563

What a lazily filled list shows when it cannot fill: a page that failed to
load ends in a tap-to-retry tile (never a silent end of the list), and a row
whose builder raises leaves a small error tile in its place (never an empty
gap). Driven synchronously, the same way test_lazy_list.py drives fill_chunked.
"""

from types import SimpleNamespace
from unittest.mock import patch

import flet as ft

from views.lazy_list import fill_chunked

_COMMIT_SYNC = patch("views.lazy_list._commit", lambda pg, mutate: mutate())


def _page():
    page = SimpleNamespace(_renar_lang="en", theme_mode=ft.ThemeMode.DARK, width=480, height=850, update=lambda: None)
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    return page


def _retry_tiles(column: ft.Column) -> list[ft.Container]:
    return [c for c in column.controls if isinstance(getattr(c, "content", None), ft.TextButton)]


def _error_tiles(column: ft.Column) -> list[ft.Container]:
    return [
        c
        for c in column.controls
        if isinstance(getattr(c, "content", None), ft.Text) and c.content.color == ft.Colors.ERROR
    ]


def _row_text(column: ft.Column) -> list[str]:
    return [c.value for c in column.controls if isinstance(c, ft.Text)]


def test_a_failed_page_fetch_leaves_a_tap_to_retry_tile():
    column = ft.Column()

    def load_more():
        raise RuntimeError("server down")

    with _COMMIT_SYNC:
        fill_chunked(_page(), column, [{"id": 0}], lambda item: ft.Text(str(item["id"])), load_more=load_more)
    assert len(_retry_tiles(column)) == 1
    assert "End of the list" not in _row_text(column)


def test_tapping_the_retry_tile_fetches_the_page_it_failed_to_load():
    column = ft.Column()
    attempts = []

    def load_more():
        attempts.append(True)
        if len(attempts) == 1:
            raise RuntimeError("server down")
        return [{"id": 1}]

    with _COMMIT_SYNC:
        fill_chunked(_page(), column, [{"id": 0}], lambda item: ft.Text(str(item["id"])), load_more=load_more)
        (tile,) = _retry_tiles(column)
        tile.content.on_click(None)

    assert len(attempts) == 2
    assert _retry_tiles(column) == []
    assert "1" in _row_text(column)


def test_a_failed_first_page_does_not_also_claim_the_list_is_empty():
    column = ft.Column()
    empty = ft.Text("Nothing here")

    def load_more():
        raise RuntimeError("server down")

    with _COMMIT_SYNC:
        fill_chunked(
            _page(),
            column,
            [],
            lambda item: ft.Text(str(item["id"])),
            empty_state=empty,
            load_more=load_more,
        )
    assert empty not in column.controls
    assert len(_retry_tiles(column)) == 1


def test_a_row_whose_builder_raises_becomes_an_error_tile_and_others_still_render():
    column = ft.Column()

    def builder(item):
        if item["id"] == 1:
            raise ValueError("broken item")
        return ft.Text(str(item["id"]))

    with _COMMIT_SYNC:
        fill_chunked(_page(), column, [{"id": 0}, {"id": 1}, {"id": 2}], builder)

    assert {"0", "2"} <= set(_row_text(column))
    assert len(_error_tiles(column)) == 1
    assert "couldn't be shown" in _error_tiles(column)[0].content.value


def test_a_successful_fill_shows_neither_retry_nor_error_tiles():
    column = ft.Column()
    with _COMMIT_SYNC:
        fill_chunked(_page(), column, [{"id": 0}, {"id": 1}], lambda item: ft.Text(str(item["id"])))
    assert _retry_tiles(column) == []
    assert _error_tiles(column) == []
