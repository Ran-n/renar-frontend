#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.507483
Revised: 2026/12/14 18:49:45.448156

Upcoming view: countdowns to next episodes and film releases (TV Time
style). Future items load up front; a generous window of aired episodes /
released films is prefetched in the background too, from
/upcoming/history, so the first "Load older" tap is instant — but nothing
is spliced into the visible list until that tap, so the view always opens
on today, not buried under history.

Revealing/paging in history pushes today (and whatever the user is
currently looking at) down by however tall the new content turns out to
be — verified by hand that pixel-estimating that height (even accounting
for Column spacing) is unreliable: two independent estimates landed at
noticeably different, both wrong, resting positions with the exact same
shortfall regardless of how long a settle delay was added first, which
ruled out timing and pointed squarely at the estimate itself. So the
inserted block is measured for real via Flet's on_size_change instead of
guessed — see history_column below.
"""
# File-size reason: over 500 lines until its split, planned in BACKLOG.md B38, lands.

import asyncio
import logging

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure, submit_all
from branding import animated_logo
from branding.text_colors import text_error, text_primary
from branding.themes import DEFAULT_EPISODE_LABEL_STYLE, format_episode_label, themed_view
from i18n import tr
from media_labels import format_air_date
from views.home.upcoming_history import HistoryPages
from views.lazy_list import fill_chunked
from views.nav import build_navbar
from views.status_chips import build_status_chip_bar
from views.ui import (
    api_error_message,
    countdown_pill,
    handle_401,
    home_button,
    loading_row,
    make_notifier,
    poster_image,
)

_log = logging.getLogger(__name__)

# persisted across sessions, scoped per account like Library's filters
_TYPE_KEY = "renar.upcoming.filter_type"
_STATUS_KEY = "renar.upcoming.filter_status"
# distinct from "not saved yet" (None) so an explicit "All" choice persists
_ALL_SENTINEL = "__all__"

# fetched once per status filter so ordinary scrolling through recent
# history never triggers a prepend — only exhausting this window does
_INITIAL_HISTORY_LIMIT = 100
_HISTORY_PAGE = 20  # size of each subsequent explicit "Load older" tap
_TOP_REVEAL_PX = 40  # reveal "Load older" once scrolled this close to the top
# a plain Column builds every child eagerly (no windowing the way a real
# ListView.builder gets); repeatedly tapping "Load older" during a long
# session otherwise accumulates an unbounded number of Card+Image widgets
# in memory, which is exactly the kind of thing that can make a whole app
# grind to a halt on a real device even outside this screen. Cap it well
# past what anyone would reasonably browse in one sitting.
_MAX_HISTORY_ITEMS = 500

# `scroll_to(scroll_key=...)` (Flutter's ensureVisible) proved unreliable —
# `scroll_to(offset=...)`/`delta=...` (a plain ScrollController jump) is what
# actually works.
_LOAD_OLDER_ROW_EST_PX = 56  # rough height of the "Load older" row/spinner — a
# single small element, so a rough estimate here is fine; unlike a 100-tile
# history block, the error can't compound into anything noticeable
# give up waiting for a size measurement — kept short: whatever's covering
# the list stays up for this long in the worst case, and a multi-second
# cover reads as the app having frozen, not as "still loading"
_HISTORY_SIZE_SETTLE_TIMEOUT_S = 0.5
# the insert-then-correct sequence below happens behind a spinner overlay
# (see hide_overlay), so the user never sees the jump-then-snap in between —
# just a brief, ordinary loading spinner. Fade duration for that overlay
# appearing/disappearing.
_FADE_MS = 90

# same tab bar the Library view uses for its media-type filter — same
# order, icons and `None`-for-"all" convention, for a consistent feel
MEDIA_TYPES = [
    (None, "All", ft.Icons.APPS),
    ("film", "Films", ft.Icons.MOVIE),
    ("tv_show", "TV Shows", ft.Icons.TV),
]


def _filter_keys(user_id: int | None) -> tuple[str, str]:
    suffix = f".{user_id}" if user_id is not None else ""
    return _TYPE_KEY + suffix, _STATUS_KEY + suffix


async def save_upcoming_filters(api: ApiClient, media_type: str | None, status: str | None) -> None:
    type_key, status_key = _filter_keys(api.user_id)
    try:
        prefs = ft.SharedPreferences()
        await prefs.set(type_key, media_type or _ALL_SENTINEL)
        await prefs.set(status_key, status or _ALL_SENTINEL)
    except Exception:
        # filters still apply this session; they just won't persist
        _log.warning("could not save upcoming filters", exc_info=True)


async def load_upcoming_filters(api: ApiClient) -> tuple[str | None, str | None] | None:
    """`None` return means nothing was ever saved — caller keeps its own
    hardcoded defaults rather than an explicit (possibly different) choice."""
    type_key, status_key = _filter_keys(api.user_id)
    try:
        prefs = ft.SharedPreferences()
        raw_type = await prefs.get(type_key)
        raw_status = await prefs.get(status_key)
    except Exception:
        _log.warning("could not read saved upcoming filters — using defaults", exc_info=True)
        return None
    if raw_type is None and raw_status is None:
        return None
    media_type = None if raw_type in (None, _ALL_SENTINEL) else raw_type
    status = None if raw_status in (None, _ALL_SENTINEL) else raw_status
    return media_type, status


def _countdown(days: int, _, colors: dict[str, str] | None = None) -> tuple[str, str]:  # noqa: PLR0911 until BACKLOG B38 splits it
    """(big label, color) for the countdown badge. Negative days = past.

    `colors` (premium's countdown_colors) maps a countdown tier —
    COUNTDOWN_TIERS in the backend: "urgent" (today/tomorrow), "soon" (this
    week), "later" (further out, weeks or months), "past" — to a user-chosen
    hex color, independently overriding the theme's default for that tier
    alone. A tier with no override falls back to the same
    PRIMARY/SECONDARY/ON_SURFACE_VARIANT defaults as before.
    """
    colors = colors or {}
    if days == 0:
        return _("TODAY"), colors.get("urgent") or ft.Colors.PRIMARY
    if days > 0:
        if days == 1:
            return _("1 DAY"), colors.get("urgent") or ft.Colors.PRIMARY
        if days < 7:
            return _("{n} DAYS").format(n=days), colors.get("soon") or ft.Colors.SECONDARY
        later = colors.get("later") or ft.Colors.ON_SURFACE_VARIANT
        if days < 30:
            weeks = round(days / 7)
            return _("{n} WKS" if weeks > 1 else "{n} WK").format(n=weeks), later
        months = round(days / 30)
        return _("{n} MOS" if months > 1 else "{n} MO").format(n=months), later

    ago = -days
    color = colors.get("past") or ft.Colors.ON_SURFACE_VARIANT
    if ago == 1:
        return _("1 DAY AGO"), color
    if ago < 7:
        return _("{n} DAYS AGO").format(n=ago), color
    if ago < 30:
        weeks = round(ago / 7)
        return _("{n} WKS AGO" if weeks > 1 else "{n} WK AGO").format(n=weeks), color
    if ago < 365:
        months = round(ago / 30)
        return _("{n} MOS AGO" if months > 1 else "{n} MO AGO").format(n=months), color
    years = round(ago / 365)
    return _("{n} YRS AGO" if years > 1 else "{n} YR AGO").format(n=years), color


# Size reason: over the limits until BACKLOG B38 splits it.
def upcoming_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0914, PLR0915 until BACKLOG B38 splits it
    _ = tr(page)
    notify = make_notifier(page)
    selected_status: list[str | None] = ["watching"]
    selected_media_type: list[str | None] = [None]
    # ALWAYS (not AUTO): AUTO only enables scroll physics once content already
    # overflows the viewport, so a short future-items list would give no way
    # to even start the up-scroll gesture that browses into history.
    items_column = ft.Column(spacing=12, scroll=ft.ScrollMode.ALWAYS, expand=True)
    # a small floating pill (not a full-screen cover) shown near the top
    # while history is inserted and the scroll corrected underneath — enough
    # to mask the brief jump-then-snap without blanking out the whole list,
    # which read as the app having broken/frozen
    hide_overlay = ft.Container(
        content=ft.Row(
            [
                animated_logo(32, page=page),
                ft.Text(_("Loading…"), size=13, color=ft.Colors.ON_SURFACE_VARIANT),
            ],
            spacing=10,
            tight=True,
        ),
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        border_radius=24,
        padding=ft.Padding(18, 8, 20, 8),
        margin=ft.Margin(0, 12, 0, 0),
        visible=False,
        opacity=0,
        animate_opacity=ft.Animation(_FADE_MS, ft.AnimationCurve.EASE_IN_OUT),
    )
    future_entries: dict = {"items": []}
    # premium-gated episode label style; re-derived from a fresh /auth/me on
    # every load() (see home_view.py's equivalent comment) rather than
    # trusted from a cache, so a lapsed subscription can't keep a premium
    # format showing indefinitely for the life of the app process
    episode_style_state: dict = {"style": DEFAULT_EPISODE_LABEL_STYLE, "rendered": DEFAULT_EPISODE_LABEL_STYLE}
    # same re-derive-every-load treatment as episode_style_state above, for
    # the premium per-tier countdown-pill colors
    countdown_colors_state: dict = {"colors": None, "rendered": None}
    history: dict = {
        "pages": HistoryPages(),
        "loading": False,
        "exhausted": False,
        "controls": [],
        "initial_fetched": False,
        # whether history["controls"] have actually been spliced into
        # items_column yet. Prefetching happens in the background regardless
        # (so the first tap is instant), but nothing is inserted above today
        # until the user asks for it — what matters is going forward, history
        # is only there for curiosity, so the view opens on today by
        # construction (index 0 is the load-older row, index 1 is today).
        "revealed": False,
        # the "Load older" row only becomes visible once the user actually
        # scrolls up close to the top — see combined_on_scroll — instead of
        # sitting there permanently
        "load_older_seen": False,
        # true for the duration of _apply_history_insert_hidden (fade out ->
        # mutate -> measure -> scroll correct -> fade in). Guards against a
        # rapid re-tap starting a second, overlapping transition before the
        # first one finishes — found by inspection while chasing a report of
        # the app becoming unresponsive after extended use: history["revealed"]
        # used to only flip inside the *deferred* mutate() closure, so a tap
        # landing in that window re-entered the reveal branch and ran two
        # concurrent fades fighting over the same hide_overlay/history_column.
        "transition_active": False,
    }
    # last pixel offset reported by on_scroll — lets a background data
    # refresh restore roughly where the user was instead of snapping to 0
    scroll_state: dict = {"pixels": 0.0}
    # pixel offset of "today" from the top of the column, used by the "back
    # to today" FAB — kept in sync with history_column's *measured* height
    # (see on_history_size_change) every time history grows above it
    today_offset: dict = {"px": float(_LOAD_OLDER_ROW_EST_PX)}
    # last real rendered height Flet reported for history_column, and the
    # asyncio.Event a pending insert is waiting on to learn the new one
    history_measured: dict = {"height": 0.0}
    history_settle: dict = {"event": None}

    def on_history_size_change(e: ft.LayoutSizeChangeEvent) -> None:
        history_measured["height"] = e.height
        today_offset["px"] = _LOAD_OLDER_ROW_EST_PX + e.height
        evt = history_settle["event"]
        if evt is not None:
            evt.set()

    # holds the revealed/paged-in history tiles (plus the "Today" divider, as
    # its own last child) as ONE nested control, so inserting/prepending into
    # it only ever changes ITS OWN size — which on_size_change reports
    # precisely — instead of splicing loose tiles into items_column, where
    # the only way to learn how much that grew the list would be to guess
    history_column = ft.Column(spacing=12, controls=[], size_change_interval=0, on_size_change=on_history_size_change)

    async def _show_hide_overlay(show: bool) -> None:
        if show:
            hide_overlay.visible = True
            hide_overlay.opacity = 0
            page.update()
            hide_overlay.opacity = 1
            page.update()
        else:
            hide_overlay.opacity = 0
            page.update()
        await asyncio.sleep(_FADE_MS / 1000)
        if not show:
            hide_overlay.visible = False
            page.update()

    async def _apply_history_insert_hidden(mutate) -> None:
        # `mutate` inserts/prepends into history_column. Covers the list with
        # a spinner overlay first, applies the change and its scroll
        # correction underneath (out of sight), then uncovers it — so the
        # user never sees the jump-then-snap in between, only a brief,
        # ordinary-looking loading spinner. The uncover is in a `finally`: if
        # anything below raises, the list must not get stuck hidden — that
        # looks exactly like "nothing happens" on every subsequent
        # interaction, including an unrelated one like the back-to-today FAB.
        old_height = history_measured["height"]
        await _show_hide_overlay(True)
        try:
            mutate()
            render_load_older_row()
            page.update()

            evt = asyncio.Event()
            history_settle["event"] = evt
            try:
                await asyncio.wait_for(evt.wait(), timeout=_HISTORY_SIZE_SETTLE_TIMEOUT_S)
            except TimeoutError:
                _log.warning("history_column size change didn't fire in time — scroll position may be off")
            finally:
                history_settle["event"] = None
            delta = history_measured["height"] - old_height
            if delta > 0:
                await items_column.scroll_to(delta=delta, duration=0)
        except Exception:
            _log.warning("history insert failed mid-transition", exc_info=True)
        finally:
            await _show_hide_overlay(False)
            history["transition_active"] = False

    # Size reason: over the limits until BACKLOG B38 splits it.
    def tile(entry: dict) -> ft.Control:
        if "_divider" in entry:
            # marks the boundary between today's items and later ones — see
            # render()'s `decorated` list; not a real /upcoming entry
            return section_divider(entry["_divider"])
        # stable per-entry key — still useful as a Flutter widget identity
        # across rebuilds, even though scroll_key lookups aren't used anymore
        entry_key = f"upcoming-{entry['item_id']}-{entry['date']}-{entry.get('season')}-{entry.get('episode')}"
        # same 40x60 poster box as home's continuing_row, in a plain Row
        # rather than a ListTile — matches the rest of the app's list style
        # (full poster art, not cropped to an arbitrary tile-leading box).
        leading = poster_image(api, entry.get("poster_url"), ft.Icons.MOVIE, width=40, height=60)
        if entry["media_type"] == "tv_show":
            what = format_episode_label(episode_style_state["style"], entry["season"], entry["episode"], page) + (
                f" · {entry['episode_name']}" if entry.get("episode_name") else ""
            )
        else:
            what = _("Film release")
        label, color = _countdown(entry["days_until"], _, countdown_colors_state["colors"])

        def open_title(e, item_id=entry["item_id"]):
            page.session.store.set("title_ctx", {"item_id": item_id, "back": "/upcoming"})
            page.navigate("/title")

        def open_row(e, entry=entry):
            # same poster-vs-rest split as everywhere else in the app (see
            # home_view.open_item/continuing_row): the poster (wrapped
            # separately below, with its own on_click) always goes to the
            # base title, the rest of the row goes to the specific episode.
            # Films have no episode concept, so this just falls through to
            # open_title — no distinction to make there.
            if (
                entry["media_type"] == "tv_show"
                and entry.get("title_id")
                and entry.get("season") is not None
                and entry.get("episode") is not None
            ):
                page.session.store.set(
                    "episode_ctx",
                    {
                        "title_id": entry["title_id"],
                        "item_id": entry["item_id"],
                        "show_title": entry.get("title") or "",
                        "show_poster_url": entry.get("poster_url"),
                        "season": entry["season"],
                        "episode": entry["episode"],
                        "back": "/upcoming",
                    },
                )
                page.navigate("/episode")
            else:
                open_title(e)

        # nested Container gets its own tap target inside the row, so
        # tapping the poster stops there instead of bubbling out to the
        # row's own on_click below.
        leading = ft.Container(
            content=leading, on_click=open_title, ink=True, border_radius=6, clip_behavior=ft.ClipBehavior.ANTI_ALIAS
        )

        # countdown as its own tinted pill instead of bare bold text jammed
        # against the row's right edge
        countdown_badge = countdown_pill(label, color)

        return ft.Container(
            key=entry_key,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
            padding=ft.Padding(12, 12, 12, 12),
            on_click=open_row,
            ink=True,
            content=ft.Row(
                [
                    leading,
                    ft.Column(
                        [
                            # no max_lines/ellipsis here on purpose — long
                            # titles and episode names wrap instead of being
                            # cut off.
                            ft.Text(entry["title"], weight=ft.FontWeight.W_500),
                            ft.Text(what, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                            ft.Text(format_air_date(entry["date"], _), size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        spacing=4,
                        expand=True,
                    ),
                    countdown_badge,
                ],
                spacing=14,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )

    def section_divider(label: str) -> ft.Control:
        return ft.Container(
            content=ft.Row(
                [
                    ft.Container(height=1, bgcolor=ft.Colors.OUTLINE_VARIANT, expand=True),
                    ft.Text(label, size=11, color=ft.Colors.ON_SURFACE_VARIANT, weight=ft.FontWeight.W_500),
                    ft.Container(height=1, bgcolor=ft.Colors.OUTLINE_VARIANT, expand=True),
                ],
                spacing=8,
            ),
            padding=ft.Padding(0, 4, 0, 4),
        )

    def cache_key() -> str:
        return f"upcoming:{selected_status[0]}:{selected_media_type[0]}"

    def history_cache_key() -> str:
        return f"upcoming_history:{selected_status[0]}:{selected_media_type[0]}"

    def reset_history() -> None:
        history["pages"] = HistoryPages()  # a fetch still out for the old ones is dropped
        history["loading"] = False
        history["exhausted"] = False
        history["controls"] = []
        history["initial_fetched"] = False
        history["revealed"] = False
        history["load_older_seen"] = False
        history_column.controls = []
        history_measured["height"] = 0.0
        today_offset["px"] = float(_LOAD_OLDER_ROW_EST_PX)

    # tapping it is the sole way older history ever gets prepended, so a
    # deliberate, expected shift replaces the old auto-trigger-on-scroll that
    # surprised users mid-gesture. Stays hidden (see combined_on_scroll)
    # until the user actually tries to scroll up past the top, instead of
    # permanently occupying space above "today".
    load_older_row = ft.Container(padding=ft.Padding(0, 8, 0, 8), on_click=lambda e: None, visible=False)

    def render_load_older_row() -> None:
        if history["loading"]:
            load_older_row.content = ft.Row(
                [
                    animated_logo(20, page=page),
                    ft.Text(_("Loading…"), size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=8,
            )
            load_older_row.on_click = None
        else:
            load_older_row.content = ft.Row(
                [
                    ft.Icon(ft.Icons.HISTORY, size=16, color=ft.Colors.PRIMARY),
                    ft.Text(_("Load older"), size=12, color=text_primary(), weight=ft.FontWeight.W_600),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=8,
            )
            load_older_row.on_click = on_load_older_click
        load_older_row.visible = history["load_older_seen"] and not history["exhausted"]

    def fetch_more_history() -> None:  # noqa: PLR0915 until BACKLOG B38 splits it
        # runs on a background thread (dispatched from on_load_older_click)
        # once the prefetched initial window is already revealed and
        # exhausted — pages in the next batch beyond it
        pages = history["pages"]
        status, media_type = selected_status[0], selected_media_type[0]

        def fetch(before: str | None) -> list[dict]:
            return api.upcoming_history(status_filter=status, media_type=media_type, before=before, limit=_HISTORY_PAGE)

        try:
            entries = pages.older(fetch)
        except Exception as err:
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            message = api_error_message(err, _)  # logs the failure once
            if history["pages"] is pages:
                history["loading"] = False
                render_load_older_row()
                page.update()
                notify(message, error=True)
            return
        if history["pages"] is not pages:
            return  # the filters changed meanwhile: these are another list's rows
        if not entries:
            history["loading"] = False
            history["exhausted"] = True
            render_load_older_row()
            page.update()
            return
        # entries arrive most-recent-first; reverse to ascending order and
        # prepend (right after the load-older row, which stays first) so the
        # list stays chronological (oldest at the very top).
        new_tiles = [_history_row(e) for e in reversed(entries)]
        history["controls"] = new_tiles + history["controls"]
        was_revealed = history["revealed"]
        history["revealed"] = True
        if len(history["controls"]) >= _MAX_HISTORY_ITEMS:
            history["exhausted"] = True

        def mutate():
            if was_revealed:
                history_column.controls[0:0] = new_tiles
            else:
                history_column.controls = new_tiles

        history["loading"] = False
        history["transition_active"] = True
        page.run_task(_apply_history_insert_hidden, mutate)

    def on_load_older_click(e) -> None:
        if history["loading"] or history["exhausted"] or history["transition_active"]:
            return
        if history["controls"] and not history["revealed"]:
            # the background prefetch already has the full initial window —
            # reveal it instantly, no network round-trip needed. Inserted
            # right after the (unmoving) load-older row, same as above.
            # `revealed`/`transition_active` flip synchronously, before the
            # deferred fade/mutate even starts, so a rapid re-tap lands in
            # the `history["loading"]` branch below instead of re-entering
            # this one and racing the first tap's own transition.
            history["revealed"] = True
            history["transition_active"] = True

            def mutate():
                history_column.controls = list(history["controls"])

            page.run_task(_apply_history_insert_hidden, mutate)
            return
        history["loading"] = True
        render_load_older_row()
        page.update()
        page.run_thread(fetch_more_history)

    # Size reason: over the limits until BACKLOG B38 splits it.
    def render(entries: list[dict]) -> None:  # noqa: PLR0915 until BACKLOG B38 splits it
        # fill_chunked below rebuilds items_column from scratch, which resets
        # its scroll offset to 0 — capture where the user is now so it can be
        # restored after the rebuild instead of flinging the list to the top
        restore_offset = scroll_state["pixels"]
        future_entries["items"] = entries
        render_load_older_row()
        # history_column stays empty (zero height) until the user reveals it
        # (see on_load_older_click) — index 0 is the load-older row, index 1
        # is history_column, then the first future item — so with nothing
        # revealed yet, the view opens on today by construction
        prefix: list[ft.Control] = [load_older_row, history_column]
        # entries are date-sorted ascending, so "today" (days_until == 0)
        # entries, if any, are always a contiguous run at the very front —
        # label that run "Today" and split it from the rest with "Coming up"
        # so today doesn't blur into "next week"/"next month" at a glance.
        # Always present (not tied to history being revealed) so it reads
        # the same whether or not there's any history above it.
        today_count = sum(1 for e in entries if e["days_until"] == 0)
        decorated: list[dict] = list(entries)
        if today_count > 0:
            decorated.insert(0, {"_divider": _("Today")})
            if today_count < len(entries):
                decorated.insert(today_count + 1, {"_divider": _("Coming up")})
        fill_chunked(
            page,
            items_column,
            decorated,
            tile,
            empty_state=ft.Container(
                content=ft.Column(
                    [
                        ft.Icon(ft.Icons.EVENT_AVAILABLE, size=48, color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text(
                            _("Nothing upcoming.\nShows you track will appear here when new episodes are scheduled."),
                            text_align=ft.TextAlign.CENTER,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                padding=40,
                alignment=ft.Alignment.CENTER,
            ),
            prefix=prefix,
        )
        # fill_chunked owns on_scroll for the forward (future-items) chunk
        # loading; wrap it just to keep scroll_state current for the
        # background-refresh restore below.
        forward_on_scroll = items_column.on_scroll

        def combined_on_scroll(e: ft.OnScrollEvent):
            scroll_state["pixels"] = e.pixels
            # close enough to the top that scrolling up another notch would
            # be trying to reach history — that's the one moment "Load
            # older" is actually relevant, so that's when it first appears
            if not history["load_older_seen"] and e.pixels <= _TOP_REVEAL_PX:
                history["load_older_seen"] = True
                render_load_older_row()
                page.update()
            if forward_on_scroll:
                forward_on_scroll(e)

        items_column.on_scroll = combined_on_scroll

        if restore_offset > 0:
            # same guard as back_to_today: don't let this race a concurrent
            # history-insert scroll correction — whichever lands last at the
            # client wins either way, so make it always this one.
            history["transition_active"] = True

            async def restore_render_scroll():
                try:
                    await items_column.scroll_to(offset=restore_offset, duration=0)
                finally:
                    history["transition_active"] = False

            page.run_task(restore_render_scroll)

    # newest load wins: rapid status-chip clicks fire overlapping fetches
    # (this endpoint can be slow), and without this a stale response would
    # repaint over a newer one
    latest = {"token": None}

    def _on_load_failed(err: Exception, token: object, has_cached: bool) -> None:
        """A failed list load. A list already on screen stays, with a notice that it could not be refreshed; with
        nothing on screen the error replaces the spinner, with a "Try again". A load that a newer one
        superseded says nothing."""
        if isinstance(err, ApiError) and handle_401(page, api, err):
            return
        if latest["token"] is not token:
            return
        if has_cached:
            log_api_failure(_log, "could not refresh the upcoming list")
            if page.route == "/upcoming":  # no toast once the reader has left Upcoming
                notify(_("Could not refresh the list"), error=True)
            return
        items_column.controls = [
            ft.Text(api_error_message(err, _), color=text_error()),
            ft.TextButton(_("Try again"), on_click=lambda e: _retry_load()),
        ]
        page.update()

    def _retry_load() -> None:
        items_column.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    def _history_row(entry: dict) -> ft.Control:
        """One history row, or a line saying it could not be shown: a bad row must not blank the history."""
        try:
            return tile(entry)
        except Exception:
            _log.error("could not draw the upcoming history row %r", entry.get("item_id"), exc_info=True)
            return ft.Text(_("This item couldn't be shown"), color=text_error())

    # Size reason: over the limits until BACKLOG B38 splits it.
    def load():  # noqa: C901, PLR0912, PLR0914, PLR0915 until BACKLOG B38 splits it
        token = latest["token"] = object()
        # read now: by the time /auth/me answers, the user may have moved on
        # to another filter, and these rows must not be filed under that one
        status, media_type = selected_status[0], selected_media_type[0]
        key, hkey = cache_key(), history_cache_key()
        # the (slow) upcoming fetch starts alongside /auth/me instead of after it
        me_future, entries_future = submit_all(
            api.me,
            lambda: api.upcoming(status_filter=status, media_type=media_type),
        )
        try:
            user = me_future.result()
            episode_style_state["style"] = (
                user.get("episode_label_style", DEFAULT_EPISODE_LABEL_STYLE)
                if user.get("is_premium")
                else DEFAULT_EPISODE_LABEL_STYLE
            )
            countdown_colors_state["colors"] = user.get("countdown_colors") if user.get("is_premium") else None
        except Exception:
            log_api_failure(_log, "could not refresh episode label style — using free default")
        if latest["token"] is not token:
            return  # a newer click superseded this load
        cached = api.cache_get(key)
        cached_history = api.cache_get(hkey)
        if cached_history is not None and not history["controls"]:
            history["controls"] = [_history_row(e) for e in reversed(history["pages"].take(cached_history))]
            history["exhausted"] = len(cached_history) < _INITIAL_HISTORY_LIMIT
        if cached is not None:
            # the backend computation behind this endpoint can take well over
            # a minute on a large library — paint the last-known list instantly
            # instead of blocking the tab switch on a fresh round-trip
            render(cached)
        try:
            entries = entries_future.result()
        except Exception as err:
            _on_load_failed(err, token, cached is not None)
            return
        # the episode label style can flip between two loads even when the
        # entries list itself doesn't (premium lapsing/renewing with no
        # library change in between) — force the repaint in that case too,
        # not just when cache_set_changed sees different entries
        style_changed = episode_style_state["style"] != episode_style_state["rendered"]
        episode_style_state["rendered"] = episode_style_state["style"]
        colors_changed = countdown_colors_state["colors"] != countdown_colors_state["rendered"]
        countdown_colors_state["rendered"] = countdown_colors_state["colors"]
        api.cache_set_changed(key, entries)
        # against what this load painted, not against the cache: another load
        # of the same filter may have refreshed the cache without painting
        changed = entries != cached or style_changed or colors_changed
        if latest["token"] is not token:
            return  # a newer click superseded this fetch — its own render wins

        # not once the user is reading it (shown from the cache): replacing
        # the rows under them would lose the pages loaded since
        if not history["initial_fetched"] and not history["revealed"] and not history["loading"]:
            # lock the "Load older" button out while the automatic initial
            # window is in flight — a tap racing this fetch would splice its
            # own page in with `before=None` too, duplicating entries
            history["loading"] = True
            try:
                history_entries = api.upcoming_history(
                    status_filter=status, media_type=media_type, limit=_INITIAL_HISTORY_LIMIT
                )
            except Exception as err:
                # "Load older" asks again
                log_api_failure(_log, "could not load initial upcoming history window")
                if isinstance(err, ApiError) and handle_401(page, api, err):
                    return
                history_entries = None
            if latest["token"] is token:
                history["loading"] = False
            if history_entries is not None and latest["token"] is token and not history["revealed"]:
                history["initial_fetched"] = True
                api.cache_set_changed(hkey, history_entries)
                history["pages"] = HistoryPages()
                history["controls"] = [_history_row(e) for e in reversed(history["pages"].take(history_entries))]
                history["exhausted"] = len(history_entries) < _INITIAL_HISTORY_LIMIT

        if latest["token"] is not token:
            return  # a newer click superseded this fetch — its own render wins
        if changed:
            render(entries)  # unchanged data keeps the rows already on screen
            return
        # history isn't shown until revealed, so a full rebuild would only
        # cost a flicker. The load-older row may say "Loading…", though: it is
        # redrawn however the request ended
        render_load_older_row()
        page.update()

    def on_status_change(v):
        page.run_task(save_upcoming_filters, api, selected_media_type[0], selected_status[0])
        reset_history()
        items_column.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    def on_media_type_tab(e: ft.ControlEvent):
        selected_media_type[0] = MEDIA_TYPES[e.control.selected_index][0]
        page.run_task(save_upcoming_filters, api, selected_media_type[0], selected_status[0])
        reset_history()
        items_column.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    status_chips_holder = build_status_chip_bar(page, selected_status, on_status_change)
    tabs_control = ft.Tabs(
        length=len(MEDIA_TYPES),
        selected_index=0,
        on_change=on_media_type_tab,
        content=ft.TabBar(tabs=[ft.Tab(label=_(label), icon=icon) for _value, label, icon in MEDIA_TYPES]),
    )
    media_type_tabs = ft.Container(content=tabs_control, clip_behavior=ft.ClipBehavior.HARD_EDGE)

    def back_to_today(e):
        async def go():
            try:
                # a "Load older" transition (_apply_history_insert_hidden)
                # issues its own scroll correction around the same time as
                # ours if the tap lands mid-transition — whichever message
                # reaches the client last wins, so without this wait our
                # jump could get silently overwritten by that other one,
                # looking like the button did nothing until it settles.
                # Bounded so a stuck transition can't hang this forever.
                for _attempt in range(20):  # ~1s max
                    if not history["transition_active"]:
                        break
                    await asyncio.sleep(0.05)
                await items_column.scroll_to(offset=today_offset["px"], duration=300)
            except Exception:
                _log.warning("back_to_today scroll_to failed", exc_info=True)

        page.run_task(go)

    # Placed inside this Stack (bottom/right-pinned, like Flutter's own
    # Positioned) instead of View.floating_action_button — the Scaffold's
    # own FAB slot positions itself from the screen's overall geometry
    # (appbar/navigation_bar), with no way to tell it about extra content
    # main.py's build_view() may splice onto the bottom of this screen (the
    # confirm-email nudge — see views/ui.py's confirm_email_notice), so it
    # would float at a fixed height regardless and end up sitting on top of
    # that nudge whenever it's showing. Anchored inside this Stack instead,
    # it's bound by the Stack's own bottom edge, which already correctly
    # shrinks to make room above the nudge — so it just follows along,
    # nudge or no nudge, with no coordination needed between the two.
    back_to_today_fab = ft.FloatingActionButton(
        icon=ft.Icons.TODAY, tooltip=_("Back to today"), on_click=back_to_today, bottom=16, right=16
    )

    view = themed_view(
        page,
        route="/upcoming",
        appbar=ft.AppBar(leading=home_button(page, tooltip=_("Home")), title=ft.Text(_("Upcoming"))),
        navigation_bar=build_navbar(page, 2),
        controls=[
            media_type_tabs,
            status_chips_holder,
            ft.Stack([items_column, hide_overlay, back_to_today_fab], expand=True, alignment=ft.Alignment.TOP_CENTER),
        ],
        padding=8,
    )

    async def load_and_apply_filters():
        # restore the last filters used on this account before the first
        # fetch — avoids a flash of "watching"/"All" before the saved filter
        # kicks in, and matches Library's own restore-then-fetch order
        saved = await load_upcoming_filters(api)
        if saved is not None:
            media_type, status = saved
            if media_type not in {v for v, _l, _i in MEDIA_TYPES}:
                media_type = None
            selected_media_type[0] = media_type
            selected_status[0] = status
            tabs_control.selected_index = next(i for i, (v, _l, _i) in enumerate(MEDIA_TYPES) if v == media_type)
            status_chips_holder.content = status_chips_holder.rerender()
            page.update()
        page.run_thread(load)

    items_column.controls = [loading_row(page)]
    page.run_task(load_and_apply_filters)
    return view
