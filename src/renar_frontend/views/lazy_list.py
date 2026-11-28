#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:32.216015
Revised: 2026/11/25 09:21:17.026244

Chunked list rendering: rows (and their posters) load on demand.

Instead of building every row up front, a view renders CHUNK_SIZE rows and
appends the next chunk when the user scrolls near the bottom — posters are
loaded by the client directly from their URL, not fetched by this code.
"""

import asyncio
import logging
import threading
from contextlib import suppress

import flet as ft
from flet_thread_safety import wait_for

from branding import animated_logo
from i18n import tr

_log = logging.getLogger(__name__)

# Rows built and sent per step. Sending a step holds the event loop, so this
# bounds the longest pause while a list fills: 30 poster tiles took 70 ms on a
# desktop and several times that on a phone.
CHUNK_SIZE = 15
_PRELOAD_PX = 900  # start building the next chunk this far above the bottom

# Conservative lower bound on a single grid/list row's height, used to size
# the initial fill. on_scroll only fires when the user scrolls, so if the
# first batch doesn't overflow the viewport there would be no way to ever
# load the rest. The smallest real row across the views using fill_chunked
# is a ~72px Card; 60 keeps a safety margin without eagerly building (and
# fetching posters for) twice the rows a screen can actually show. For a
# GridView this is a per-row estimate, not per-item — see runs_count below.
_MIN_ROW_PX = 60


def isolate(control: ft.Control) -> ft.Control:
    """Mark `control` as its own update boundary and return it.

    `page.update()` re-diffs every control on the screen, on the event loop,
    so its cost grows with the list: with a few hundred rows each update took
    long enough to stall taps and scrolling on a phone. Flet skips the inside
    of an isolated control when a parent updates, so a row marked here costs
    one comparison instead of its whole subtree.

    The flip side: a change made inside the row after it is on screen only
    reaches the client through the row's (or the changed control's) own
    `update()`, never through `page.update()`.
    """
    control._isolated = True
    return control


def update_with_row(page: ft.Page, control: ft.Control) -> None:
    """`page.update()` that also reaches `control` when it sits inside an
    isolated row (see `isolate`), where a page update alone stops short.

    For a row's own callbacks (pass the row), and for code that changes a
    control it was handed without knowing where it lives: a button's busy
    state, an icon swapped after a request.
    """
    ancestor = control
    while ancestor is not None and ancestor is not page and not isinstance(ancestor, ft.BasePage):
        if ancestor.is_isolated():
            # Still on screen? A re-rendered list has already dropped the row,
            # and a control the session doesn't hold can't be updated.
            index = getattr(getattr(page, "session", None), "index", None)
            if index is not None and index.get(control._i) is control:
                control.update()
            break
        ancestor = ancestor.parent
    page.update()


def _commit(page: ft.Page, mutate) -> None:
    """Apply `mutate` (a plain callable touching the live control tree) on
    the page's own event loop instead of the calling thread, and block the
    caller until it's actually applied.

    `append_next` runs off the UI thread (see `fill_chunked`'s docstring) so
    it can block on `load_more()`. `page.update()` and `column.controls`
    mutations are only safe from the loop that also dispatches incoming
    events (taps, scroll, nav) — calling them straight from a worker thread
    races that dispatch and can wedge the whole page (every further tap and
    scroll callback silently does nothing), exactly like the "no running
    event loop" hazard `views/ui.py`'s `navigate_safe` works around for
    `page.navigate()`. `page.run_task` schedules the coroutine onto the
    page's loop from any thread via `asyncio.run_coroutine_threadsafe` and
    returns a `Future` immediately, without waiting for it to run — calling
    `.result()` blocks this (background) thread until the mutation has
    actually landed. Without that wait, `append_next`'s lock was observed to
    release right after *scheduling* the mutation rather than after it ran:
    a second call could then acquire the lock, see the still-showing
    "Loading more…" tile's stale reference, and overwrite `loading_tile[0]`
    with its own tile before the first one was ever removed from
    `column.controls` — orphaning it on screen permanently, alongside
    whatever tile/end-of-list state a later cycle correctly settled into.

    Called on the loop itself, `mutate` just runs: waiting there for a task
    the same loop has to run would never return. If the loop stops meanwhile
    (the app is quitting) the wait ends with a RuntimeError: a worker left
    waiting would keep the process from exiting.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        pass  # a worker thread: hand it to the loop below
    else:
        mutate()
        return

    async def _run():
        mutate()

    wait_for(page.run_task(_run), _page_loop(page))


def _page_loop(page: ft.Page) -> asyncio.AbstractEventLoop | None:
    connection = getattr(getattr(page, "session", None), "connection", None)
    return getattr(connection, "loop", None)


def cancel_fill(column: ft.Column | ft.GridView) -> None:
    """Stop any fill still appending rows to `column`.

    Call it before putting something else there (a loading row, an error):
    a fill's worker checks the generation before each append and gives up.
    """
    column._lazy_generation = getattr(column, "_lazy_generation", 0) + 1


# Rows `fill_progressively` puts on screen at once, and per later step. A row
# here is a full interactive one (an episode with its buttons), several times
# the cost of a poster tile, so the steps are smaller than CHUNK_SIZE.
PROGRESSIVE_FIRST = 20
PROGRESSIVE_STEP = 20


def fill_progressively(
    page: ft.Page,
    column: ft.Column,
    items: list[dict],
    row_builder,
    *,
    first: int = PROGRESSIVE_FIRST,
    step: int = PROGRESSIVE_STEP,
) -> None:
    """Fill a Column that is not itself the scrollable (so `fill_chunked`'s
    scroll trigger can't drive it) with every row of `items`, a step at a
    time.

    The first `first` rows are set on the column right away, for the caller
    to send with its own `page.update()` as it did when it set them all. The
    rest follow from a worker thread, one step per turn of the event loop:
    the whole list still arrives within a moment, but sending a season of
    hundreds of rows no longer holds the loop (and every tap) in one block.

    Pass `first=len(items)` when everything must be there at once, e.g.
    before restoring a scroll offset. Rows are isolated, like `fill_chunked`'s.
    """
    generation = getattr(column, "_lazy_generation", 0) + 1
    column._lazy_generation = generation
    column.controls = [isolate(row_builder(it)) for it in items[:first]]
    rest = items[first:]
    if not rest:
        return

    def append_rest():
        for start in range(0, len(rest), step):
            if column._lazy_generation != generation:
                return  # the column was refilled (another season) meanwhile
            rows = [isolate(row_builder(it)) for it in rest[start : start + step]]

            def _apply(rows=rows):
                if column._lazy_generation != generation:
                    return
                column.controls.extend(rows)
                page.update()

            _commit(page, _apply)

    page.run_thread(append_rest)


def replace_row(page: ft.Page, column: ft.Column | ft.GridView, index: int, item: dict) -> bool:
    """Rebuild the row of `items[index]` in a list `fill_chunked` filled,
    leaving every other row (and the scroll position) alone.

    For an action that changes one item: re-rendering the whole list for it
    rebuilt and re-sent every row on screen, a visible stall on a phone.

    Returns False when the row can't be swapped in place (the list was
    refilled, or is mid-append) — the caller then re-renders as before.
    """
    fill = getattr(column, "_lazy_fill", None)
    if fill is None or fill["generation"] != column._lazy_generation:
        return False
    if index >= fill["next_index"][0]:
        return True  # not built yet: it will be, from the already-updated item
    row = isolate(fill["row_builder"](item))
    done = [False]

    def _apply():
        position = fill["prefix_len"] + index
        if column._lazy_generation != fill["generation"] or position >= len(column.controls):
            return
        column.controls[position] = row
        page.update()
        done[0] = True

    _commit(page, _apply)
    return done[0]


def _default_loading_tile(page: ft.Page) -> ft.Control:
    _ = tr(page)
    return ft.Container(
        ft.Row(
            [
                animated_logo(20, page=page),
                ft.Text(_("Loading more…"), size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=8,
        ),
        alignment=ft.Alignment.CENTER,
        padding=ft.Padding.symmetric(vertical=16),
    )


def _default_end_tile(page: ft.Page, *, grid: bool = False) -> ft.Control:
    """`grid=True` sits alone in a GridView cell (see `_row_filler` below)
    rather than spanning a full-width Column row — top-aligned there instead
    of centered so it reads as a single line, not padding out the cell's
    full (poster-sized) height.
    """
    _ = tr(page)
    return ft.Container(
        ft.Text(_("— End of the list —"), size=12, color=ft.Colors.ON_SURFACE_VARIANT),
        alignment=ft.Alignment.TOP_CENTER if grid else ft.Alignment.CENTER,
        padding=ft.Padding.symmetric(vertical=16),
    )


def _gridview_columns(column: ft.Column | ft.GridView, page: ft.Page) -> int:
    """How many columns this GridView is currently rendering, so a trailing
    tile can be padded onto its own row (see `_row_filler`). Returns 0 when
    `column` isn't a GridView — i.e. padding doesn't apply.

    Two GridView sizing modes exist in this app and need different math:
    `runs_count` (library_view.py's poster grid) is a fixed column count set
    directly, no estimation needed. `max_extent`-based grids (explore_view.py)
    size columns from available width instead, so the count has to replicate
    Flutter's SliverGridDelegateWithMaxCrossAxisExtent sizing. `max_extent`
    must be checked first: flet's `GridView.runs_count` field defaults to `1`
    (not `None`/`0`), so a `max_extent`-only grid like explore_view.py's still
    has a truthy `runs_count` of 1 — checking it first always short-circuited
    to a bogus 1-column grid, and its end-of-list tile then landed in
    whatever cell slot came right after the last item instead of a fresh,
    centered row underneath it.
    """
    if not isinstance(column, ft.GridView):
        return 0
    max_extent = getattr(column, "max_extent", None)
    if not max_extent:
        # runs_count defaults to 1 even when unset, so a bare truthiness
        # check would treat every max_extent-only grid as single-column too —
        # only trust it once it's above that default
        runs_count = getattr(column, "runs_count", None)
        return int(runs_count) if runs_count and runs_count > 1 else 0
    spacing = column.spacing or 0
    # the grid is a direct child of the View, whose default padding is 10 on
    # each side (see flet's View.padding) — there's no other inset between
    # the window edge and the grid's own cross axis
    available = (page.width or 480) - 20
    # page.width/spacing/max_extent can be floats (e.g. the web build's window
    # dimensions) — floor division on floats still returns a float even at an
    # integer value, and _row_filler's range() call needs a real int.
    return max(1, int(-(-(available + spacing) // (max_extent + spacing))))  # ceil division


# Share of a grid cell's computed height the fill estimate counts on. The cell
# width is taken from the full page width, ignoring paddings and spacing, so
# real cells are a little shorter than computed.
_GRID_ROW_SAFETY = 0.75


def _estimated_row_px(column: ft.Column | ft.GridView, page: ft.Page, grid_columns: int) -> float:
    """Lower bound on one row's height, for sizing the initial fill.

    A Column row is at least `_MIN_ROW_PX`. A GridView cell's height follows
    from its width and `child_aspect_ratio`, and poster cells are several
    times taller than that floor: assuming 60px for them built (and sent to
    the client) three to four times the tiles a screen needs, on every render.
    """
    aspect = getattr(column, "child_aspect_ratio", None)
    if grid_columns < 1 or not aspect:
        return _MIN_ROW_PX
    cell_width = (page.width or 480) / grid_columns
    return max(_MIN_ROW_PX, cell_width / aspect * _GRID_ROW_SAFETY)


def _row_filler(next_index: int, columns: int) -> list[ft.Control]:
    """Invisible cells to complete a GridView's current row, so a
    single-cell tile appended right after lands on a fresh row of its own
    instead of squeezed beside the last real item.
    """
    if columns <= 1:
        return []
    remainder = next_index % columns
    if remainder == 0:
        return []
    return [ft.Container(opacity=0) for _ in range(columns - remainder)]


def _end_tile_row(page: ft.Page, columns: int) -> list[ft.Control]:
    """The end-of-list tile plus invisible cells flanking it, so it lands
    horizontally centered across the grid's full width instead of stuck in
    the leftmost cell of its own row (the row `_row_filler` above already
    guarantees it a fresh one). Symmetric padding centers it exactly for an
    odd `columns` count and as close as a whole-cell grid allows otherwise.
    """
    if columns <= 1:
        return [_default_end_tile(page, grid=columns > 0)]
    leading = (columns - 1) // 2
    trailing = columns - 1 - leading
    return [
        *(ft.Container(opacity=0) for _ in range(leading)),
        _default_end_tile(page, grid=True),
        *(ft.Container(opacity=0) for _ in range(trailing)),
    ]


def _build_row(row_builder, item: dict) -> ft.Control:
    """`row_builder(item)`, or an empty row when it raises: every item keeps
    its place, so `replace_row` still finds the row of any other one."""
    try:
        return isolate(row_builder(item))
    except Exception:
        _log.error("row_builder raised for item %r", item, exc_info=True)
        return isolate(ft.Container(height=0))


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
    show_end_indicator: bool = True,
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
    left, and no further calls are made. While a fetch is in flight a
    "Loading more…" tile sits at the end of the list; once `load_more` is
    exhausted it's replaced by an "End of the list" tile (skip this with
    `show_end_indicator=False` when `suffix` already conveys that on its
    own, e.g. a "search elsewhere" prompt).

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

    def _reset():
        column.controls.clear()
        if prefix:
            column.controls.extend(prefix)

    if not items and load_more is None:
        column.on_scroll = None

        def _apply_empty():
            _reset()
            if suffix:
                column.controls.extend(suffix)
            elif empty_state is not None:
                column.controls.append(empty_state)
            page.update()

        _commit(page, _apply_empty)
        return

    _commit(page, _reset)

    lock = threading.Lock()
    next_index = [0]
    exhausted = [load_more is None]  # True once load_more has confirmed there's nothing left
    suffix_added = [False]
    end_tile_added = [False]
    loading_tile = [None]  # the in-flight "Loading more…" tile, while one is showing
    grid_columns = _gridview_columns(column, page)  # 0 for a plain Column — no row to pad
    # what `replace_row` needs to find and rebuild one row of this fill
    column._lazy_fill = {
        "generation": generation,
        "prefix_len": len(prefix or []),
        "row_builder": row_builder,
        "next_index": next_index,
    }

    def append_next():
        if not lock.acquire(blocking=False):
            return  # a chunk is already being built
        try:
            batch = items[next_index[0] : next_index[0] + CHUNK_SIZE]
            if not batch and not exhausted[0]:
                tile = _default_loading_tile(page)
                loading_tile[0] = tile

                def _show_loading():
                    if column._lazy_generation != generation:
                        return
                    column.controls.append(tile)
                    page.update()

                _commit(page, _show_loading)

                failed = False
                try:
                    fetched = load_more()  # blocking network call — safe, we're off the UI thread
                except Exception:
                    _log.warning("load_more failed — will retry on a later scroll", exc_info=True)
                    fetched = None
                    failed = True
                if fetched:
                    # extend the shared `items` list before checking generation: a
                    # newer fill (e.g. a favorite/status edit re-rendering while this
                    # page was in flight) reuses the same list object by reference, so
                    # the fetched page must land there even if this generation is
                    # about to bail — otherwise it's silently dropped even though
                    # fetch_more() already advanced its server-side offset past it.
                    items.extend(fetched)
                if column._lazy_generation != generation:
                    return  # a newer fill replaced the list while we waited
                if fetched:
                    batch = items[next_index[0] : next_index[0] + CHUNK_SIZE]
                elif not failed:
                    exhausted[0] = True
                # else: a transient failure, not genuine exhaustion — leave
                # exhausted[0] alone so a later scroll past the threshold retries

            rows = []
            if batch:
                rows = [_build_row(row_builder, it) for it in batch]
                if column._lazy_generation != generation:
                    return  # a newer fill replaced the list while we built
                next_index[0] += len(batch)

            show_empty = not batch and next_index[0] == 0 and empty_state is not None and not suffix
            # suffix (e.g. a trailing "search elsewhere" tile) only belongs
            # past every real item, so it waits until nothing more can arrive
            add_suffix = exhausted[0] and next_index[0] >= len(items) and suffix and not suffix_added[0]
            if add_suffix:
                suffix_added[0] = True
            add_end_tile = (
                show_end_indicator
                and exhausted[0]
                and next_index[0] >= len(items)
                and not suffix
                and not end_tile_added[0]
                and next_index[0] > 0  # nothing was ever shown — empty_state covers that case
            )
            if add_end_tile:
                end_tile_added[0] = True

            def _apply():
                if column._lazy_generation != generation:
                    return
                tile = loading_tile[0]
                if tile is not None:
                    loading_tile[0] = None
                    with suppress(ValueError):  # already gone (e.g. a clear() from a newer fill)
                        column.controls.remove(tile)
                if rows:
                    column.controls.extend(rows)
                elif show_empty:
                    column.controls.append(empty_state)  # exhausted with nothing ever loaded
                if add_suffix:
                    column.controls.extend(suffix)
                if add_end_tile:
                    column.controls.extend(_row_filler(next_index[0], grid_columns))
                    column.controls.extend(_end_tile_row(page, grid_columns))
                page.update()

            _commit(page, _apply)
        finally:
            lock.release()

    # Load chunks until the list must overflow the viewport (estimated with a
    # conservative row height), so scrolling — the only trigger for further
    # chunks — is guaranteed to be possible on tall windows. A GridView packs
    # several items per row, so its per-item footprint is a fraction of a
    # Column row's — divide the count into rows first or this estimate comes
    # out several times too tall and stops loading before the viewport is
    # actually full.
    runs_count = max(1, grid_columns)
    row_px = _estimated_row_px(column, page, grid_columns)
    overflow_px = (page.height or 850) + _PRELOAD_PX

    def _estimated_height(loaded_count: int) -> float:
        return -(-loaded_count // runs_count) * row_px  # ceil division

    def _fill_until_overflow(min_chunks: int = 0):
        # `min_chunks` forces at least that many chunks regardless of the
        # estimated-height heuristic below — used by on_scroll (see there)
        # so a genuine scroll-near-bottom event always fetches at least once,
        # even if the heuristic thinks the viewport is already full.
        n = 0
        while (next_index[0] < len(items) or not exhausted[0]) and (
            n < min_chunks or _estimated_height(next_index[0]) < overflow_px
        ):
            before = next_index[0]
            append_next()
            n += 1
            if next_index[0] == before:
                break  # stale generation or a failed/empty batch — don't spin

    def on_scroll(e: ft.OnScrollEvent):
        if next_index[0] >= len(items) and exhausted[0] and (not suffix or suffix_added[0]):
            return
        if lock.locked():
            return  # a chunk is already being built — this event has nothing to add
        if e.pixels >= e.max_scroll_extent - _PRELOAD_PX:
            # Fetch at least the one chunk this scroll event asked for, then
            # keep going (min_chunks=1) if the estimated content still falls
            # short of the viewport: a single appended chunk doesn't always
            # push past it (e.g. a short batch near the server's page
            # boundary), and on_scroll only fires on a genuine user scroll
            # gesture — without the follow-up, a chunk that lands short of
            # the preload margin just sits there until the user happens to
            # scroll again, which reads as pagination silently stalling.
            page.run_thread(_fill_until_overflow, 1)

    column.on_scroll = on_scroll
    _fill_until_overflow()

    # a short list that never overflows the viewport still needs its
    # trailing suffix/end-of-list tile — the loop above only kept fetching
    # real chunks, and each `append_next` only settles that once it (or a
    # scroll-triggered call) runs again
    add_suffix = exhausted[0] and suffix and not suffix_added[0] and next_index[0] >= len(items)
    if add_suffix:
        suffix_added[0] = True
    add_end_tile = (
        show_end_indicator
        and exhausted[0]
        and not suffix
        and not end_tile_added[0]
        and next_index[0] >= len(items)
        and next_index[0] > 0
    )
    if add_end_tile:
        end_tile_added[0] = True

    if add_suffix or add_end_tile:

        def _apply_tail():
            if column._lazy_generation != generation:
                return
            if add_suffix:
                column.controls.extend(suffix)
            if add_end_tile:
                column.controls.extend(_row_filler(next_index[0], grid_columns))
                column.controls.extend(_end_tile_row(page, grid_columns))
            page.update()

        _commit(page, _apply_tail)
