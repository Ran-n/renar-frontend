#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:32.216015
Revised: 2026/07/12 17:07:54.253469

Chunked list rendering: rows (and their posters) load on demand.

Instead of fetching every poster up front, a view renders CHUNK_SIZE rows,
warms only that batch's posters in parallel, and appends the next chunk when
the user scrolls near the bottom. Combined with the disk caches this means a
first launch downloads a screenful, not the whole library.
"""

import threading

import flet as ft

from api_client import ApiClient

CHUNK_SIZE = 30
_PRELOAD_PX = 900  # start building the next chunk this far above the bottom

# Conservative lower bound on a row's height, used to size the initial fill.
# on_scroll only fires when the user scrolls, so if the first batch doesn't
# overflow the viewport there would be no way to ever load the rest.
# The smallest real row across the views using fill_chunked is a ~72px Card;
# 60 keeps a safety margin without eagerly building (and fetching posters
# for) twice the rows a screen can actually show.
_MIN_ROW_PX = 60


def fill_chunked(
    page: ft.Page,
    api: ApiClient,
    column: ft.Column | ft.GridView,
    items: list[dict],
    row_builder,
    *,
    poster_size: str | None = "w92",
    empty_state: ft.Control | None = None,
    prefix: list[ft.Control] | None = None,
) -> None:
    """Fill a scrollable Column or GridView with `row_builder(item)` controls,
    chunk by chunk.

    Replaces the container's contents (after optional `prefix` controls) and
    takes over its `on_scroll` handler. Works with GridView too since both
    controls expose `.controls` and `.on_scroll`.
    """
    # Each fill bumps the column's generation; a chunk-append thread from a
    # previous fill (its prefetch can be seconds into a network call when the
    # user switches a filter) sees the stale generation and bails instead of
    # appending old rows into the refilled column.
    generation = getattr(column, "_lazy_generation", 0) + 1
    column._lazy_generation = generation

    column.controls.clear()
    if prefix:
        column.controls.extend(prefix)
    if not items:
        column.on_scroll = None
        if empty_state is not None:
            column.controls.append(empty_state)
        page.update()
        return

    lock = threading.Lock()
    next_index = [0]

    def append_next():
        if not lock.acquire(blocking=False):
            return  # a chunk is already being built
        try:
            batch = items[next_index[0] : next_index[0] + CHUNK_SIZE]
            if not batch:
                return
            api.prefetch_posters([it.get("poster_url") for it in batch], size=poster_size)
            # build before advancing: if a row builder raises, the batch is
            # not marked consumed and the next scroll retries it
            rows = [row_builder(it) for it in batch]
            if column._lazy_generation != generation:
                return  # a newer fill replaced the list while we built
            next_index[0] += len(batch)
            column.controls.extend(rows)
            page.update()
        finally:
            lock.release()

    def on_scroll(e: ft.OnScrollEvent):
        if next_index[0] >= len(items):
            return
        if e.pixels >= e.max_scroll_extent - _PRELOAD_PX:
            page.run_thread(append_next)

    column.on_scroll = on_scroll
    # Load chunks until the list must overflow the viewport (estimated with a
    # conservative row height), so scrolling — the only trigger for further
    # chunks — is guaranteed to be possible on tall windows.
    overflow_px = (page.height or 850) + _PRELOAD_PX
    while next_index[0] < len(items) and next_index[0] * _MIN_ROW_PX < overflow_px:
        before = next_index[0]
        append_next()
        if next_index[0] == before:
            break  # stale generation or a failed batch — don't spin
