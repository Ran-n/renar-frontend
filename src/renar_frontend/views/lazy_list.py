#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:32.216015
Revised: 2026/07/19 04:15:43.248395

Chunked list rendering: rows (and their posters) load on demand.

Instead of building every row up front, a view renders CHUNK_SIZE rows and
appends the next chunk when the user scrolls near the bottom — posters are
loaded by the client directly from their URL, not fetched by this code.
"""

import logging
import threading

import flet as ft

_log = logging.getLogger(__name__)

CHUNK_SIZE = 30
_PRELOAD_PX = 900  # start building the next chunk this far above the bottom

# Conservative lower bound on a single grid/list row's height, used to size
# the initial fill. on_scroll only fires when the user scrolls, so if the
# first batch doesn't overflow the viewport there would be no way to ever
# load the rest. The smallest real row across the views using fill_chunked
# is a ~72px Card; 60 keeps a safety margin without eagerly building (and
# fetching posters for) twice the rows a screen can actually show. For a
# GridView this is a per-row estimate, not per-item — see runs_count below.
_MIN_ROW_PX = 60


def fill_chunked(
    page: ft.Page,
    column: ft.Column | ft.GridView,
    items: list[dict],
    row_builder,
    *,
    empty_state: ft.Control | None = None,
    prefix: list[ft.Control] | None = None,
    suffix: list[ft.Control] | None = None,
    load_more=None,
) -> None:
    """Fill a scrollable Column or GridView with `row_builder(item)` controls,
    chunk by chunk.

    Replaces the container's contents (after optional `prefix` controls) and
    takes over its `on_scroll` handler. Works with GridView too since both
    controls expose `.controls` and `.on_scroll`.

    `items` only needs to hold what's already fetched (e.g. a first page).
    When the locally-held items run out and `load_more` is given, it's
    called — from a background thread, safe for a blocking network request —
    to fetch the next batch. An empty/falsy return means there's nothing
    left, and no further calls are made.

    `suffix` controls are appended once, after the real items are fully
    exhausted (immediately if there's no `load_more`) — use this instead of
    tacking a trailing control onto `items` itself, since `load_more` results
    get appended to the end of `items` and would otherwise land past it.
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
    if not items and load_more is None:
        column.on_scroll = None
        if suffix:
            column.controls.extend(suffix)
        elif empty_state is not None:
            column.controls.append(empty_state)
        page.update()
        return

    lock = threading.Lock()
    next_index = [0]
    exhausted = [load_more is None]  # True once load_more has confirmed there's nothing left
    suffix_added = [False]

    def append_next():
        if not lock.acquire(blocking=False):
            return  # a chunk is already being built
        try:
            batch = items[next_index[0] : next_index[0] + CHUNK_SIZE]
            if not batch and not exhausted[0]:
                fetched = load_more()  # blocking network call — safe, we're off the UI thread
                if column._lazy_generation != generation:
                    return  # a newer fill replaced the list while we waited
                if fetched:
                    items.extend(fetched)
                    batch = items[next_index[0] : next_index[0] + CHUNK_SIZE]
                else:
                    exhausted[0] = True

            if batch:
                # build before advancing: if a row builder raises, the batch
                # is not marked consumed and the next scroll retries it
                rows = []
                for it in batch:
                    try:
                        rows.append(row_builder(it))
                    except Exception:
                        _log.error("row_builder raised for item %r", it, exc_info=True)
                if column._lazy_generation != generation:
                    return  # a newer fill replaced the list while we built
                next_index[0] += len(batch)
                column.controls.extend(rows)
            elif next_index[0] == 0 and empty_state is not None and not suffix:
                column.controls.append(empty_state)  # exhausted with nothing ever loaded

            # suffix (e.g. a trailing "search elsewhere" tile) only belongs
            # past every real item, so it waits until nothing more can arrive
            if exhausted[0] and next_index[0] >= len(items) and suffix and not suffix_added[0]:
                suffix_added[0] = True
                column.controls.extend(suffix)

            page.update()
        finally:
            lock.release()

    def on_scroll(e: ft.OnScrollEvent):
        if next_index[0] >= len(items) and exhausted[0] and (not suffix or suffix_added[0]):
            return
        if lock.locked():
            return  # a chunk is already being built — this event has nothing to add
        if e.pixels >= e.max_scroll_extent - _PRELOAD_PX:
            page.run_thread(append_next)

    column.on_scroll = on_scroll
    # Load chunks until the list must overflow the viewport (estimated with a
    # conservative row height), so scrolling — the only trigger for further
    # chunks — is guaranteed to be possible on tall windows. A GridView packs
    # `runs_count` items per row, so its per-item footprint is a fraction of
    # a Column row's — divide the count into rows first or this estimate
    # comes out several times too tall and stops loading before the viewport
    # is actually full.
    runs_count = getattr(column, "runs_count", None) or 1
    overflow_px = (page.height or 850) + _PRELOAD_PX

    def _estimated_height(loaded_count: int) -> float:
        return -(-loaded_count // runs_count) * _MIN_ROW_PX  # ceil division

    while (next_index[0] < len(items) or not exhausted[0]) and _estimated_height(next_index[0]) < overflow_px:
        before = next_index[0]
        append_next()
        if next_index[0] == before:
            break  # stale generation or a failed/empty batch — don't spin

    # a short list that never overflows the viewport still needs its
    # trailing suffix — the loop above only kept fetching real chunks
    if (
        exhausted[0]
        and suffix
        and not suffix_added[0]
        and next_index[0] >= len(items)
        and column._lazy_generation == generation
    ):
        suffix_added[0] = True
        column.controls.extend(suffix)
        page.update()
