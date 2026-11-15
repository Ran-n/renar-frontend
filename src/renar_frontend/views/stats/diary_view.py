#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/14 00:22:44.533851
Revised: 2026/11/14 22:43:30.912187

Diary: everything the user has watched, newest first, grouped by day.

One row per watched episode and per watched film (GET /diary), with its
poster, the date and the user's own grade. Filterable by type (everything,
films, episodes) and by a date range; both filters are remembered per
account. Rows load a page at a time as the list is scrolled.
"""

import logging
import threading
from datetime import date, datetime, time, timedelta

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from branding.themes import DEFAULT_EPISODE_LABEL_STYLE, format_episode_label
from i18n import get_lang, tr
from media_labels import TYPE_ICONS, format_date
from views.lazy_list import fill_chunked
from views.status_chips import build_chip_bar
from views.title.rating_widget import compact_rating_chip
from views.ui import back_button, handle_401, loading_row, poster_image

_log = logging.getLogger(__name__)

PAGE_SIZE = 50
ROUTE = "/stats/diary"

# persisted across sessions, scoped per account like the library filters
_TYPE_KEY = "renar.diary.filter_type"
_FROM_KEY = "renar.diary.filter_from"
_TO_KEY = "renar.diary.filter_to"
_TYPES = ("film", "episode")
# the date pickers' lower bound: nothing was tracked before film existed
_FIRST_DAY = date(1900, 1, 1)


def _filter_keys(user_id: int | None) -> tuple[str, str, str]:
    suffix = f".{user_id}" if user_id is not None else ""
    return _TYPE_KEY + suffix, _FROM_KEY + suffix, _TO_KEY + suffix


def _parse_day(raw) -> date | None:
    try:
        return date.fromisoformat(raw) if raw else None
    except (TypeError, ValueError):
        return None


async def save_diary_filters(api: ApiClient, kind: str | None, since: date | None, until: date | None) -> None:
    type_key, from_key, to_key = _filter_keys(api.user_id)
    try:
        prefs = ft.SharedPreferences()
        await prefs.set(type_key, kind or "")
        await prefs.set(from_key, since.isoformat() if since else "")
        await prefs.set(to_key, until.isoformat() if until else "")
    except Exception:
        # the filters still apply this session; they just won't persist
        _log.warning("could not save diary filters", exc_info=True)


async def load_diary_filters(api: ApiClient) -> tuple[str | None, date | None, date | None]:
    """The saved (type, from, to); anything missing or unreadable is None."""
    type_key, from_key, to_key = _filter_keys(api.user_id)
    try:
        prefs = ft.SharedPreferences()
        kind = await prefs.get(type_key)
        since = _parse_day(await prefs.get(from_key))
        until = _parse_day(await prefs.get(to_key))
    except Exception:
        _log.warning("could not read saved diary filters — showing everything", exc_info=True)
        return None, None, None
    return (kind if kind in _TYPES else None), since, until


def entry_day(entry: dict) -> date:
    """The local calendar day an entry was watched on (the server sends UTC)."""
    return datetime.fromisoformat(entry["watched_at"]).astimezone().date()


def local_utc_offset_minutes(day: date | None = None) -> int:
    """This device's offset from UTC, in minutes east, at the local midnight
    that opens `day` (now, when no day is given): sent with the date filter
    so the server cuts the range at the same local midnight entry_day groups
    by. The server's days are UTC days otherwise, and a watch just after
    local midnight fell outside the day it is listed under. Per day, not
    just "now": the offset changes with daylight saving."""
    moment = datetime.now() if day is None else datetime.combine(day, time.min)
    return round(moment.astimezone().utcoffset().total_seconds() / 60)


def range_utc_offsets(since: date | None, until: date | None) -> tuple[int, int]:
    """(offset at the midnight opening `since`, offset at the midnight
    closing `until`) for the diary's date filter; a missing bound uses the
    current offset (the server ignores the offset of a bound it wasn't
    given)."""
    start = local_utc_offset_minutes(since)
    end = local_utc_offset_minutes(until + timedelta(days=1) if until else None)
    return start, end


def mark_day_starts(entries: list[dict], previous_day: date | None) -> date | None:
    """Flag each entry that opens a new day (`_day` set to that day, else
    None) so its row is preceded by a date header. `previous_day` is the day
    of the last entry already listed; returns the day of the last one here,
    to pass back in for the next page."""
    for entry in entries:
        day = entry_day(entry)
        entry["_day"] = day if day != previous_day else None
        previous_day = day
    return previous_day


def diary_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    selected_type: list[str | None] = [None]
    dates: dict[str, date | None] = {"from": None, "to": None}
    prefs_state = {"episode_style": DEFAULT_EPISODE_LABEL_STYLE}
    latest = {"token": None}
    entries_column = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=6)

    def load_premium_prefs() -> None:
        try:
            user = api.me()
            if user.get("is_premium"):
                prefs_state["episode_style"] = user.get("episode_label_style", DEFAULT_EPISODE_LABEL_STYLE)
        except Exception:
            log_api_failure(_log, "could not load the episode label style — using the default")

    def open_entry(entry: dict):
        if entry["type"] == "episode" and entry.get("tmdb_id"):
            page.session.store.set(
                "episode_ctx",
                {
                    "tmdb_id": entry["tmdb_id"],
                    "item_id": entry["item_id"],
                    "show_title": entry["title"],
                    "show_poster_url": entry.get("poster_url"),
                    "season": entry["season"],
                    "episode": entry["episode"],
                    "back": ROUTE,
                },
            )
            page.navigate("/episode")
        else:
            page.session.store.set("title_ctx", {"item_id": entry["item_id"], "back": ROUTE})
            page.navigate("/title")

    def subtitle(entry: dict) -> str:
        if entry["type"] == "film":
            return _("Film")
        label = format_episode_label(prefs_state["episode_style"], entry["season"], entry["episode"], page)
        return f"{label} · {entry['episode_name']}" if entry.get("episode_name") else label

    def entry_row(entry: dict) -> ft.Control:
        trailing = []
        if entry.get("rating") is not None:
            trailing.append(compact_rating_chip(page, entry["rating"], tooltip=_("Your rating")))
        row = ft.Container(
            content=ft.Row(
                [
                    poster_image(api, entry.get("poster_url"), TYPE_ICONS[entry["media_type"]], page=page),
                    ft.Column(
                        [
                            ft.Text(
                                entry["title"],
                                weight=ft.FontWeight.W_500,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                            ft.Text(
                                subtitle(entry),
                                size=12,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    *trailing,
                ],
                spacing=12,
            ),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
            padding=8,
            ink=True,
            on_click=lambda e, entry=entry: open_entry(entry),
        )
        if entry.get("_day") is None:
            return row
        header = ft.Container(
            content=ft.Text(format_date(entry["_day"], _), size=13, weight=ft.FontWeight.W_600),
            padding=ft.Padding.only(top=10, left=4),
        )
        return ft.Column([header, row], spacing=6)

    def fetch_page(number: int) -> list[dict]:
        utc_offset, utc_offset_to = range_utc_offsets(dates["from"], dates["to"])
        return api.diary(
            page=number,
            page_size=PAGE_SIZE,
            kind=selected_type[0],
            since=dates["from"],
            until=dates["to"],
            lang=get_lang(page),
            utc_offset=utc_offset,
            utc_offset_to=utc_offset_to,
        )

    def show_message(text: str, *, error: bool = False):
        entries_column.on_scroll = None
        entries_column.controls = [
            ft.Container(
                content=ft.Text(text, color=ft.Colors.ERROR if error else ft.Colors.ON_SURFACE_VARIANT),
                padding=ft.Padding.only(top=24),
                alignment=ft.Alignment.CENTER,
            )
        ]
        page.update()

    def refresh():
        token = latest["token"] = object()
        entries_column.on_scroll = None
        entries_column.controls = [loading_row(page)]
        page.update()
        try:
            entries = fetch_page(1)
        except ApiError as err:
            if handle_401(page, api, err):
                return
            if latest["token"] is token:
                show_message(err.detail, error=True)
            return
        except Exception:
            log_api_failure(_log, "could not load the diary")
            if latest["token"] is token:
                show_message(_("Cannot reach server"), error=True)
            return
        if latest["token"] is not token:
            return  # a newer filter change superseded this fetch

        state = {"page": 1, "has_more": len(entries) == PAGE_SIZE, "day": mark_day_starts(entries, None)}
        fetch_lock = threading.Lock()

        def fetch_more() -> list[dict]:
            with fetch_lock:
                if not state["has_more"] or latest["token"] is not token:
                    return []
                try:
                    more = fetch_page(state["page"] + 1)
                except ApiError as err:
                    if handle_401(page, api, err):
                        return []
                    log_api_failure(_log, "diary fetch_more failed")
                    raise  # transient: let a later scroll retry, don't end the list
                except Exception:
                    log_api_failure(_log, "diary fetch_more failed")
                    raise
                if latest["token"] is not token:
                    return []
                state["page"] += 1
                state["has_more"] = len(more) == PAGE_SIZE
                state["day"] = mark_day_starts(more, state["day"])
                return more

        filtered = selected_type[0] or dates["from"] or dates["to"]
        fill_chunked(
            page,
            entries_column,
            entries,
            entry_row,
            empty_state=ft.Container(
                content=ft.Text(
                    _("Nothing watched matches these filters") if filtered else _("Nothing watched yet"),
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                padding=ft.Padding.only(top=24),
                alignment=ft.Alignment.CENTER,
            ),
            load_more=fetch_more if state["has_more"] else None,
        )
        page.update()

    def filters_changed():
        page.run_task(save_diary_filters, api, selected_type[0], dates["from"], dates["to"])
        page.run_thread(refresh)

    type_bar = build_chip_bar(
        page,
        selected_type,
        lambda value: filters_changed(),
        [(None, _("All")), ("film", _("Films")), ("episode", _("Episodes"))],
    )

    def paint_date_buttons():
        for key, button, empty in (("from", from_button, _("From")), ("to", to_button, _("To"))):
            day = dates[key]
            button.content = ft.Text(format_date(day, _) if day else empty, size=12)
        clear_button.visible = bool(dates["from"] or dates["to"])

    def pick(key: str):
        def on_picked(e):
            picked = e.control.value
            dates[key] = picked.date() if isinstance(picked, datetime) else picked
            # keep the range the right way round: picking a start after the
            # end (or the reverse) moves the other bound to the same day
            if dates["from"] and dates["to"] and dates["from"] > dates["to"]:
                dates["to" if key == "from" else "from"] = dates[key]
            paint_date_buttons()
            page.update()
            filters_changed()

        def open_picker(e):
            page.show_dialog(
                ft.DatePicker(
                    value=dates[key] or date.today(),
                    first_date=_FIRST_DAY,
                    last_date=date.today(),
                    on_change=on_picked,
                )
            )

        return open_picker

    def clear_dates(e):
        dates["from"] = dates["to"] = None
        paint_date_buttons()
        page.update()
        filters_changed()

    from_button = ft.OutlinedButton(icon=ft.Icons.CALENDAR_TODAY_OUTLINED, on_click=pick("from"))
    to_button = ft.OutlinedButton(icon=ft.Icons.EVENT_OUTLINED, on_click=pick("to"))
    clear_button = ft.IconButton(ft.Icons.CLOSE, icon_size=18, tooltip=_("Clear dates"), on_click=clear_dates)
    paint_date_buttons()

    async def start():
        """Restore the saved filters before the first fetch, so the list
        doesn't load unfiltered and then reload."""
        selected_type[0], dates["from"], dates["to"] = await load_diary_filters(api)
        type_bar.content = type_bar.rerender()
        paint_date_buttons()

        def first_load():
            load_premium_prefs()  # ahead of refresh() so the first paint already uses the right labels
            refresh()

        page.run_thread(first_load)

    view = ft.View(
        route=ROUTE,
        appbar=ft.AppBar(leading=back_button(page, fallback="/stats"), title=ft.Text(_("Diary"))),
        controls=[
            type_bar,
            ft.Row([from_button, to_button, clear_button], spacing=8, wrap=False),
            entries_column,
        ],
        padding=16,
    )
    entries_column.controls = [loading_row(page)]
    page.run_task(start)
    return view
