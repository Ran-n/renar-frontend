#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.507483
Revised: 2026/07/16 09:54:37.740249

Upcoming view: countdowns to next episodes and film releases (TV Time
style). Future items load up front; scrolling up past the top of the list
lazily pages in aired episodes / released films from /upcoming/history.
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError
from i18n import tr
from views.lazy_list import fill_chunked
from views.nav import build_navbar
from views.status_chips import build_status_chip_bar
from views.ui import handle_401, home_button, loading_row, poster_image

_log = logging.getLogger(__name__)

_TOP_PRELOAD_PX = 200  # start loading older history this close to the top
_HISTORY_PAGE = 20
_TODAY_KEY = "upcoming-today"  # scroll anchor at the history/future-items boundary


def _countdown(days: int, _) -> tuple[str, str]:
    """(big label, color) for the countdown badge. Negative days = past."""
    if days == 0:
        return _("TODAY"), ft.Colors.PRIMARY
    if days > 0:
        if days == 1:
            return _("1 DAY"), ft.Colors.PRIMARY
        if days < 7:
            return _("{n} DAYS").format(n=days), ft.Colors.SECONDARY
        if days < 30:
            weeks = round(days / 7)
            return _("{n} WKS" if weeks > 1 else "{n} WK").format(n=weeks), ft.Colors.ON_SURFACE_VARIANT
        months = round(days / 30)
        return _("{n} MO").format(n=months), ft.Colors.ON_SURFACE_VARIANT

    ago = -days
    color = ft.Colors.ON_SURFACE_VARIANT
    if ago == 1:
        return _("1 DAY AGO"), color
    if ago < 7:
        return _("{n} DAYS AGO").format(n=ago), color
    if ago < 30:
        weeks = round(ago / 7)
        return _("{n} WKS AGO" if weeks > 1 else "{n} WK AGO").format(n=weeks), color
    if ago < 365:
        months = round(ago / 30)
        return _("{n} MO AGO").format(n=months), color
    years = round(ago / 365)
    return _("{n} YRS AGO" if years > 1 else "{n} YR AGO").format(n=years), color


def upcoming_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    selected_status: list[str | None] = ["watching"]
    # ALWAYS (not AUTO): AUTO only enables scroll physics once content already
    # overflows the viewport, so a short future-items list would give no way
    # to even start the up-scroll gesture that pages in older history.
    items_column = ft.Column(spacing=8, scroll=ft.ScrollMode.ALWAYS, expand=True)
    future_entries: dict = {"items": []}
    history: dict = {"before": None, "loading": False, "exhausted": False, "controls": []}

    def tile(entry: dict) -> ft.Card:
        # stable per-entry key so load_older can scroll back to the row that
        # was on top before the older batch got prepended, instead of the
        # list rebuild resetting the scroll offset to 0
        entry_key = f"upcoming-{entry['item_id']}-{entry['date']}-{entry.get('season')}-{entry.get('episode')}"
        leading = poster_image(api, entry.get("poster_url"), ft.Icons.MOVIE)
        if entry["media_type"] == "tv_show":
            what = f"S{entry['season']:02d}E{entry['episode']:02d}" + (
                f" · {entry['episode_name']}" if entry.get("episode_name") else ""
            )
        else:
            what = _("Film release")
        label, color = _countdown(entry["days_until"], _)

        def open_title(e, item_id=entry["item_id"]):
            page.session.store.set("title_ctx", {"item_id": item_id, "back": "/upcoming"})
            page.navigate("/title")

        return ft.Card(
            key=entry_key,
            content=ft.ListTile(
                leading=leading,
                title=ft.Text(
                    entry["title"], weight=ft.FontWeight.W_500, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS
                ),
                subtitle=ft.Text(f"{what}\n{entry['date']}", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                trailing=ft.Column(
                    [ft.Text(label, size=14, weight=ft.FontWeight.BOLD, color=color)],
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                on_click=open_title,
            ),
        )

    def today_divider() -> ft.Control:
        return ft.Container(
            content=ft.Row(
                [
                    ft.Container(height=1, bgcolor=ft.Colors.OUTLINE_VARIANT, expand=True),
                    ft.Text(_("Today"), size=11, color=ft.Colors.ON_SURFACE_VARIANT, weight=ft.FontWeight.W_500),
                    ft.Container(height=1, bgcolor=ft.Colors.OUTLINE_VARIANT, expand=True),
                ],
                spacing=8,
            ),
            padding=ft.Padding(0, 4, 0, 4),
        )

    def cache_key() -> str:
        return f"upcoming:{selected_status[0]}"

    def reset_history() -> None:
        history["before"] = None
        history["loading"] = False
        history["exhausted"] = False
        history["controls"] = []

    def load_older() -> None:
        # loading is already latched True by combined_on_scroll before this
        # runs (on a background thread) — latching it there, synchronously on
        # the UI/event thread, is what prevents a burst of scroll events from
        # dispatching several overlapping load_older() calls that each
        # prepend their own batch and fight over the scroll-restore
        try:
            entries = api.upcoming_history(
                status_filter=selected_status[0], before=history["before"], limit=_HISTORY_PAGE
            )
        except ApiError as err:
            history["loading"] = False
            handle_401(page, api, err)
            return
        except Exception:
            _log.warning("could not load upcoming history page", exc_info=True)
            history["loading"] = False
            return
        if not entries:
            history["loading"] = False
            history["exhausted"] = True
            return
        # the row currently on top of the loaded history (or the today
        # anchor, if none loaded yet) — insert-and-restore instead of a full
        # render() rebuild, which used to reset the scroll offset to 0 and
        # visibly fling the list to the top on every page
        anchor_key = history["controls"][0].key if history["controls"] else _TODAY_KEY
        # entries arrive most-recent-first; reverse to ascending order and
        # prepend so the list stays chronological (oldest at the very top)
        new_tiles = [tile(e) for e in reversed(entries)]
        history["controls"] = new_tiles + history["controls"]
        history["before"] = entries[-1]["date"]
        items_column.controls[0:0] = new_tiles
        page.update()

        async def restore_scroll():
            # keep "loading" true until the correction lands so continued
            # upward scrolling during the async scroll_to can't re-enter
            # load_older() and stack another jump on top of this one
            await items_column.scroll_to(scroll_key=anchor_key, duration=0)
            history["loading"] = False

        page.run_task(restore_scroll)

    def render(entries: list[dict]) -> None:
        future_entries["items"] = entries
        prefix = list(history["controls"])
        if prefix:
            prefix.append(today_divider())
        # invisible anchor at the history/future-items boundary so the
        # "back to today" button has somewhere to scroll to, whether or not
        # any history has been loaded yet
        prefix.append(ft.Container(key=_TODAY_KEY, height=0))
        fill_chunked(
            page,
            api,
            items_column,
            entries,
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
        # loading; wrap it so scrolling near the top also pages in older
        # history without disturbing that bottom-loading behavior.
        forward_on_scroll = items_column.on_scroll

        def combined_on_scroll(e: ft.OnScrollEvent):
            if forward_on_scroll:
                forward_on_scroll(e)
            if e.pixels <= _TOP_PRELOAD_PX and not history["loading"] and not history["exhausted"]:
                # latch synchronously here (not inside load_older) so the
                # burst of on_scroll events a single upward gesture produces
                # can't all pass this check before the dispatched thread
                # actually starts running
                history["loading"] = True
                page.run_thread(load_older)

        items_column.on_scroll = combined_on_scroll

    # newest load wins: rapid status-chip clicks fire overlapping fetches
    # (this endpoint can be slow), and without this a stale response would
    # repaint over a newer one
    latest = {"token": None}

    def load():
        token = latest["token"] = object()
        key = cache_key()
        cached = api.cache_get(key)
        if cached is not None:
            # the backend computation behind this endpoint can take well over
            # a minute on a large library — paint the last-known list instantly
            # instead of blocking the tab switch on a fresh round-trip
            render(cached)
        try:
            entries = api.upcoming(status_filter=selected_status[0])
        except ApiError as err:
            if handle_401(page, api, err):
                return
            if cached is None and latest["token"] is token:
                items_column.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
                page.update()
            return
        except Exception:
            _log.warning("could not load upcoming items", exc_info=True)
            if cached is None and latest["token"] is token:
                items_column.controls = [ft.Text(_("Cannot reach server"), color=ft.Colors.ERROR)]
                page.update()
            return
        changed = api.cache_set_changed(key, entries)
        if latest["token"] is not token:
            return  # a newer click superseded this fetch — its own render wins
        if changed:
            render(entries)  # unchanged data keeps the rows already on screen

    def on_status_change(v):
        reset_history()
        items_column.controls = [loading_row()]
        page.update()
        page.run_thread(load)

    status_chips_holder = build_status_chip_bar(page, selected_status, on_status_change)

    def back_to_today(e):
        page.run_task(items_column.scroll_to, scroll_key=_TODAY_KEY, duration=300)

    view = ft.View(
        route="/upcoming",
        appbar=ft.AppBar(leading=home_button(page, tooltip=_("Home")), title=ft.Text(_("Upcoming"))),
        navigation_bar=build_navbar(page, 2),
        controls=[status_chips_holder, items_column],
        floating_action_button=ft.FloatingActionButton(
            icon=ft.Icons.TODAY, tooltip=_("Back to today"), on_click=back_to_today
        ),
        padding=8,
    )
    items_column.controls = [loading_row()]
    page.run_thread(load)
    return view
