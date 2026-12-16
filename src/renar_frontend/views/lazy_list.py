#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:32.216015
Revised: 2026/12/14 00:12:39.017595

Chunked list rendering: rows (and their posters) load on demand.

Instead of building every row up front, a view renders CHUNK_SIZE rows and
appends the next chunk when the user scrolls near the bottom — posters are
loaded by the client directly from their URL, not fetched by this code.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B38 lands.

import asyncio
import logging
import threading
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass

import flet as ft

from api_client import log_api_failure
from branding import animated_logo
from branding.text_colors import text_error
from flet_thread_safety import wait_for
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


def apply_on_ui(page: ft.Page, mutate) -> None:
    """Run `mutate` on the page's own loop and wait until it is applied: the way a worker thread changes a screen
    (see `_commit`)."""
    _commit(page, mutate)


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


# Size reason: over the limits until BACKLOG B38 splits it.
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


# Size reason: over the limits until BACKLOG B38 splits it.
def replace_row(page: ft.Page, column: ft.Column | ft.GridView, index: int, item: dict) -> bool:
    """Rebuild the row of `items[index]` in a list `fill_chunked` filled,
    leaving every other row (and the scroll position) alone.

    For an action that changes one item: re-rendering the whole list for it
    rebuilt and re-sent every row on screen, a visible stall on a phone.

    Returns False when the row can't be swapped in place (the list was
    refilled, or is mid-append) — the caller then re-renders as before.
    """
    fill = getattr(column, "_lazy_fill", None)
    if fill is None or fill.generation != column._lazy_generation:
        return False
    if index >= fill.built:
        return True  # not built yet: it will be, from the already-updated item
    row = isolate(fill.row_builder(item))
    done = [False]

    def _apply():
        position = fill.prefix_len + index
        if column._lazy_generation != fill.generation or position >= len(column.controls):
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


def _build_row(row_builder, item: dict, page: ft.Page) -> ft.Control:
    """`row_builder(item)`, or a small error tile when it raises: every item
    keeps its place, so `replace_row` still finds the row of any other one,
    and the gap says the item failed rather than looking like nothing was there."""
    try:
        return isolate(row_builder(item))
    except Exception:
        _log.error("row_builder raised for item %r", item, exc_info=True)
        return isolate(_row_error_tile(page))


def _row_error_tile(page: ft.Page) -> ft.Control:
    _ = tr(page)
    return ft.Container(
        ft.Text(_("This item couldn't be shown"), size=12, color=text_error(), text_align=ft.TextAlign.CENTER),
        alignment=ft.Alignment.CENTER,
        padding=ft.Padding.symmetric(vertical=8),
    )


def _retry_tile(page: ft.Page, on_retry) -> ft.Control:
    """Shown at the end of the list when a page fails to load: a tap asks again."""
    _ = tr(page)
    return ft.Container(
        ft.TextButton(
            _("Couldn't load more — tap to retry"),
            icon=ft.Icons.REFRESH,
            on_click=lambda e: on_retry(),
        ),
        alignment=ft.Alignment.CENTER,
        padding=ft.Padding.symmetric(vertical=12),
    )


@dataclass(frozen=True)
class _FillOptions:
    """What a `fill_chunked` call gives besides the page, the column and the items."""

    row_builder: Callable[[dict], ft.Control]
    empty_state: ft.Control | None
    prefix: list[ft.Control] | None
    suffix: list[ft.Control] | None
    load_more: Callable[[], list[dict] | None] | None
    show_end_indicator: bool


@dataclass(frozen=True)
class _Chunk:
    """What one step of a fill adds to the column, decided off the UI thread and applied on it."""

    rows: list[ft.Control]
    failed: bool  # the page did not load: say so, with a tap that asks again
    show_empty: bool  # nothing was ever loaded: the empty state, not a list
    add_suffix: bool
    add_end_tile: bool


class _ChunkedFill:
    """One fill of a column or GridView, chunk by chunk.

    Each fill bumps the column's generation. A chunk-append thread from an older
    fill (its prefetch can be seconds into a network call when the user switches
    a filter) sees the stale generation and bails instead of appending old rows
    into the refilled column.
    """

    # Size reason: over the limits until BACKLOG B38 splits it.
    def __init__(self, page: ft.Page, column, items: list[dict], options: _FillOptions):
        self._page = page
        self._column = column
        self._items = items
        self._opt = options
        self._generation = getattr(column, "_lazy_generation", 0) + 1
        column._lazy_generation = self._generation
        self._lock = threading.Lock()
        self._next = 0  # index of the first item not built yet
        self._exhausted = options.load_more is None  # True once load_more has confirmed there's nothing left
        self._suffix_added = False
        self._end_tile_added = False
        self._loading_tile: ft.Control | None = None  # the in-flight "Loading more…" tile
        self._retry_tile: ft.Control | None = None  # the "tap to retry" tile after a failed page
        self._grid_columns = _gridview_columns(column, page)  # 0 for a plain Column: no row to pad
        self._row_px = 0.0
        self._overflow_px = 0.0

    # what replace_row needs to find and rebuild one row of this fill
    @property
    def generation(self) -> int:
        return self._generation

    @property
    def built(self) -> int:
        return self._next

    @property
    def prefix_len(self) -> int:
        return len(self._opt.prefix or [])

    @property
    def row_builder(self):
        return self._opt.row_builder

    def show_nothing(self) -> None:
        """An empty fill with nothing that could load later: the suffix or the empty state, at once."""
        self._column.on_scroll = None

        def apply_empty():
            self._reset()
            if self._opt.suffix:
                self._column.controls.extend(self._opt.suffix)
            elif self._opt.empty_state is not None:
                self._column.controls.append(self._opt.empty_state)
            self._page.update()

        _commit(self._page, apply_empty)

    def start(self) -> None:
        """Show the first chunks, and keep loading until the list must overflow the viewport.

        The estimate uses a conservative row height, so scrolling (the only trigger for further chunks) is
        guaranteed to be possible on tall windows. A GridView packs several items per row, so its per-item
        footprint is a fraction of a Column row's: the count is divided into rows first, or the estimate comes
        out several times too tall.
        """
        _commit(self._page, self._reset)
        self._column._lazy_fill = self
        self._row_px = _estimated_row_px(self._column, self._page, self._grid_columns)
        self._overflow_px = (self._page.height or 850) + _PRELOAD_PX
        self._column.on_scroll = self.on_scroll
        self.fill_until_overflow()
        # a short list that never overflows the viewport still needs its trailing suffix/end-of-list tile
        chunk = _Chunk([], False, False, self._claim_suffix(), self._claim_end_tile())
        if chunk.add_suffix or chunk.add_end_tile:
            _commit(self._page, lambda: self._apply_tail(chunk))

    def fill_until_overflow(self, min_chunks: int = 0) -> None:
        """Build chunks while the estimated content is short of the viewport, or at least `min_chunks` of them.

        `min_chunks` forces that many chunks regardless of the estimate: a scroll-near-bottom event always fetches
        at least once, even if the estimate thinks the viewport is already full.
        """
        built = 0
        while (self._next < len(self._items) or not self._exhausted) and (
            built < min_chunks or self._estimated_height(self._next) < self._overflow_px
        ):
            before = self._next
            self.append_next()
            built += 1
            if self._next == before:
                break  # stale generation or a failed/empty batch: don't spin

    def on_scroll(self, e: ft.OnScrollEvent) -> None:
        if self._next >= len(self._items) and self._exhausted and (not self._opt.suffix or self._suffix_added):
            return
        if self._lock.locked():
            return  # a chunk is already being built: this event has nothing to add
        if e.pixels >= e.max_scroll_extent - _PRELOAD_PX:
            # Fetch at least the one chunk this scroll event asked for, then keep going (min_chunks=1) if the estimated
            # content still falls short of the viewport: a single appended chunk doesn't always push past it (e.g. a
            # short batch near the server's page boundary), and on_scroll only fires on a genuine user scroll gesture.
            self._page.run_thread(self.fill_until_overflow, 1)

    def append_next(self) -> None:
        if not self._lock.acquire(blocking=False):
            return  # a chunk is already being built
        try:
            self._append_chunk()
        finally:
            self._lock.release()

    def _current(self) -> bool:
        return self._column._lazy_generation == self._generation

    def _reset(self) -> None:
        self._column.controls.clear()
        if self._opt.prefix:
            self._column.controls.extend(self._opt.prefix)

    def _estimated_height(self, loaded_count: int) -> float:
        runs = max(1, self._grid_columns)
        return -(-loaded_count // runs) * self._row_px  # ceil division

    def _append_chunk(self) -> None:
        loaded = self._load_batch()
        if loaded is None:
            return  # a newer fill replaced the list while we waited
        batch, failed = loaded
        rows: list[ft.Control] = []
        if batch:
            rows = [_build_row(self._opt.row_builder, item, self._page) for item in batch]
            if not self._current():
                return  # a newer fill replaced the list while we built
            self._next += len(batch)
        chunk = _Chunk(
            rows=rows,
            failed=failed,
            show_empty=self._shows_empty(batch, failed),
            add_suffix=self._claim_suffix(),
            add_end_tile=self._claim_end_tile(),
        )
        _commit(self._page, lambda: self._apply_chunk(chunk))

    def _load_batch(self) -> tuple[list[dict], bool] | None:
        """The next items to build, asking `load_more` first when none are held. Returns (items, whether the page
        failed to load), or None when a newer fill replaced the list while the page was being fetched."""
        batch = self._items[self._next : self._next + CHUNK_SIZE]
        if batch or self._exhausted:
            return batch, False
        fetched, failed = self._fetch_next_page()
        if not self._current():
            return None
        if fetched:
            return self._items[self._next : self._next + CHUNK_SIZE], False
        if not failed:
            self._exhausted = True  # else: a transient failure, not genuine exhaustion: a later scroll retries
        return [], failed

    def _shows_empty(self, batch: list[dict], failed: bool) -> bool:
        """Nothing was ever loaded: the empty state takes the place of the list (a suffix says it instead)."""
        return (
            not batch and self._next == 0 and self._opt.empty_state is not None and not self._opt.suffix and not failed
        )

    def _fetch_next_page(self) -> tuple[bool, bool]:
        """Ask `load_more` for the next page (a blocking call: this runs off the UI thread). Returns (whether anything
        came back, whether the call failed)."""
        tile = _default_loading_tile(self._page)
        self._loading_tile = tile
        _commit(self._page, lambda: self._show_loading(tile))
        failed = False
        try:
            fetched = self._opt.load_more()
        except Exception:
            log_api_failure(_log, "load_more failed — will retry on a later scroll")
            fetched = None
            failed = True
        if fetched:
            # extend the shared list even when this fill is stale: a newer fill reuses it, and fetch_more() has
            # already advanced its server-side offset past this page
            self._items.extend(fetched)
        return bool(fetched), failed

    def _show_loading(self, tile: ft.Control) -> None:
        if not self._current():
            return
        self._column.controls.append(tile)
        self._page.update()

    def _claim_suffix(self) -> bool:
        """True once, when the suffix is due: after every real item, once nothing more can arrive."""
        if not (self._opt.suffix and self._exhausted and self._next >= len(self._items) and not self._suffix_added):
            return False
        self._suffix_added = True
        return True

    def _claim_end_tile(self) -> bool:
        """True once, when the end-of-list tile is due (a list that has shown something, and has no suffix)."""
        due = (
            self._opt.show_end_indicator
            and self._exhausted
            and self._next >= len(self._items)
            and not self._opt.suffix
            and not self._end_tile_added
            and self._next > 0  # nothing was ever shown: empty_state covers that case
        )
        if due:
            self._end_tile_added = True
        return due

    def _tail_controls(self, chunk: _Chunk) -> list[ft.Control]:
        controls: list[ft.Control] = []
        if chunk.rows:
            controls.extend(chunk.rows)
        elif chunk.show_empty:
            controls.append(self._opt.empty_state)  # exhausted with nothing ever loaded
        if chunk.add_suffix:
            controls.extend(self._opt.suffix)
        if chunk.add_end_tile:
            controls.extend(_row_filler(self._next, self._grid_columns))
            controls.extend(_end_tile_row(self._page, self._grid_columns))
        return controls

    def _apply_chunk(self, chunk: _Chunk) -> None:
        if not self._current():
            return
        self._remove_tile("_loading_tile")
        self._remove_tile("_retry_tile")
        self._column.controls.extend(self._tail_controls(chunk))
        if chunk.failed:
            self._retry_tile = _retry_tile(self._page, lambda: self._page.run_thread(self.append_next))
            self._column.controls.append(self._retry_tile)
        self._page.update()

    def _apply_tail(self, chunk: _Chunk) -> None:
        if not self._current():
            return
        self._column.controls.extend(self._tail_controls(chunk))
        self._page.update()

    def _remove_tile(self, attribute: str) -> None:
        """Take a tile this fill added back off the column; a clear() from a newer fill may have done it already."""
        tile = getattr(self, attribute)
        setattr(self, attribute, None)
        if tile is not None:
            with suppress(ValueError):
                self._column.controls.remove(tile)


# Size reason: over the limits until BACKLOG B38 splits it.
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
    fill = _ChunkedFill(
        page,
        column,
        items,
        _FillOptions(row_builder, empty_state, prefix, suffix, load_more, show_end_indicator),
    )
    if not items and load_more is None:
        fill.show_nothing()
        return
    fill.start()
