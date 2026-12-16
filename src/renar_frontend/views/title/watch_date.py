#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/01 10:07:38.333016
Revised: 2026/12/14 01:22:57.767159

When something was watched, shown and changed in place (renar-backend item 60).

`watch_date_line` is the line under an episode's or a completed film's watched
control: "Watched 05 Jan 2026 21:40" with a small pencil, or "Add the date you
watched it" for a completed film without one. `WatchDateLine` is the same
control, also used on each row of the rewatch and rating histories. Tapping it
opens the system date picker and then the time picker (`pick_moment`), the
only dialogs: there is no inline way to pick a date. A moment is shown and
picked on the clock the watch was recorded on when known, else the device's.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone, tzinfo

import flet as ft

from api_client import ApiClient, log_api_failure
from branding.text_colors import text_error
from client_clock import picked_day
from i18n import tr
from media_labels import format_moment
from views.ui import make_notifier, run_action

_log = logging.getLogger(__name__)

# the date picker's lower bound: nothing was tracked before film existed (the server refuses earlier too)
FIRST_DAY = date(1900, 1, 1)
_SAVING_OPACITY = 0.4


@dataclass(frozen=True)
class WatchDate:
    """A watch's UTC stamp as stored (None: a completed film never dated, like
    an old import) and its clock in minutes east of UTC (None: unknown)."""

    watched_at: str | None
    utc_offset_minutes: int | None = None

    @classmethod
    def of(cls, row: dict | None) -> WatchDate | None:
        """The date of a watch row; None when there is no watch, or when the
        server is older than item 60 and sends no date field."""
        if row is None or "watched_at" not in row:
            return None
        return cls(row["watched_at"], row.get("utc_offset_minutes"))

    @classmethod
    def of_film(cls, events: list[dict]) -> WatchDate | None:
        """A completed film's date: its newest watch (the server lists them
        newest first), undated when it has none. None when the server is
        older than items 59 and 60: its watches carry no clock field."""
        if not events:
            return cls(None)
        newest = events[0]
        if "utc_offset_minutes" not in newest:
            return None
        return cls(newest["watched_at"], newest["utc_offset_minutes"])

    def zone(self, device_offset: int | None) -> tzinfo:
        """The clock this watch is shown and picked on: its own, else the device's."""
        offset = self.utc_offset_minutes if self.utc_offset_minutes is not None else device_offset
        if offset is None:
            return datetime.now().astimezone().tzinfo
        return timezone(timedelta(minutes=offset))

    def start(self, zone: tzinfo) -> datetime:
        """Where the pickers open: the stored moment, or now for an undated watch."""
        if self.watched_at is None:
            return datetime.now(zone).replace(second=0, microsecond=0)
        return datetime.fromisoformat(self.watched_at).astimezone(zone).replace(second=0, microsecond=0)


# Size reason: over the limits until BACKLOG B36 splits it.
def pick_moment(
    page: ft.Page,
    start: datetime,
    on_picked: Callable[[datetime], None],
    on_future: Callable[[], None] | None = None,
) -> None:
    """Open the date picker, then the time picker, at `start` (aware). The
    moment picked is in `start`'s zone. Dismissing either picker, or picking
    `start` again, calls nothing; a moment still to come calls `on_future`."""
    zone = start.tzinfo
    today = datetime.now(zone).date()

    def time_picked(day: date):
        def handler(e) -> None:
            chosen = e.control.value
            moment = datetime.combine(day, chosen.replace(second=0, microsecond=0), tzinfo=zone)
            if moment == start:
                _log.debug("the same watch date was picked again: nothing to save")
            elif moment > datetime.now(zone):
                _log.info("refused a watch date still to come")
                if on_future is not None:
                    on_future()
            else:
                on_picked(moment)

        return handler

    def date_picked(e) -> None:
        day = picked_day(e.control.value)
        page.show_dialog(ft.TimePicker(value=start.time(), on_change=time_picked(day)))

    opening = min(max(start.date(), FIRST_DAY), today)
    page.show_dialog(ft.DatePicker(value=opening, first_date=FIRST_DAY, last_date=today, on_change=date_picked))


class WatchDateLine:
    """The date of one watch, with a pencil; tapping it picks a new moment and
    hands it to `on_picked`. `compact` is the history rows' form: the moment
    alone, without "Watched"."""

    # Size reason: over the limits until BACKLOG B36 splits it.
    def __init__(
        self,
        page: ft.Page,
        when: WatchDate,
        device_offset: int | None,
        on_picked: Callable[[datetime], None],
        compact: bool = False,
    ):
        _ = tr(page)
        self._page = page
        self._when = when
        self._device_offset = device_offset
        self._on_picked = on_picked
        self._error = ft.Text(_("That moment hasn't come yet"), size=12, color=text_error(), visible=False)
        self._button = ft.Container(
            content=ft.Row(
                [
                    ft.Text(self._label(compact), size=13, expand=True, expand_loose=True),
                    ft.Icon(ft.Icons.EDIT_OUTLINED, size=16, color=ft.Colors.ON_SURFACE_VARIANT),
                ],
                spacing=6,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            tooltip=_("Change the date"),
            on_click=self.open,
            ink=True,
            border_radius=6,
            padding=ft.Padding.symmetric(horizontal=4, vertical=2),
        )
        self.control = ft.Column([self._button, self._error], spacing=2, tight=True)

    def _label(self, compact: bool) -> str:
        _ = tr(self._page)
        if self._when.watched_at is None:
            return _("Add the date you watched it")
        moment = format_moment(self._when.watched_at, _, self._when.utc_offset_minutes)
        return moment if compact else _("Watched {moment}").format(moment=moment)

    def open(self, e=None) -> None:
        if self._button.disabled:
            return  # saving: the line doesn't react
        start = self._when.start(self._when.zone(self._device_offset))
        pick_moment(self._page, start, self._picked, on_future=self._refuse_future)

    def _picked(self, moment: datetime) -> None:
        self._show_error(False)
        self._on_picked(moment)

    def _refuse_future(self) -> None:
        self._show_error(True)

    def _show_error(self, shown: bool) -> None:
        self._error.visible = shown
        self._page.update()

    def set_saving(self, saving: bool) -> None:
        """Greyed out and deaf to taps while a new date is on its way."""
        self._button.disabled = saving
        self._button.opacity = _SAVING_OPACITY if saving else 1.0
        self._page.update()


# Size reason: over the limits until BACKLOG B36 splits it.
def watch_date_line(
    page: ft.Page,
    api: ApiClient,
    when: WatchDate | None,
    save: Callable[[datetime], object],
    on_saved: Callable[[], None],
) -> ft.Control | None:
    """The watch date line of a page, or None when there is nothing to show
    (no watch, or a server without dates). `save(moment)` runs off the UI
    loop and sends the new date; `on_saved` then repaints. A refusal or no
    connection shows the app's own text, and the old date stays."""
    if when is None:
        return None
    _ = tr(page)
    notify = make_notifier(page)
    unreachable = _("Cannot reach server")
    route = page.route  # the screen the line sits on (the title or the episode screen)
    holder: dict[str, WatchDateLine] = {}

    def failed(message: str) -> None:
        holder["line"].set_saving(False)
        if page.route != route:
            return  # the reader has left the screen: no toast over another one
        notify(message if message == unreachable else _("Could not change the date — please try again."), error=True)

    def succeeded() -> None:
        holder["line"].set_saving(False)
        on_saved()

    def picked(moment: datetime) -> None:
        holder["line"].set_saving(True)
        run_action(page, api, lambda: save(moment), on_error=failed, unreachable_msg=unreachable, on_success=succeeded)

    holder["line"] = WatchDateLine(page, when, api.client_utc_offset(), picked)
    return holder["line"].control


@dataclass(frozen=True)
class FilmWatch:
    """A completed film's newest watch as its page shows it: the date line's
    date (None from a server without dates) and the newest watch row (None
    when the film was never dated), which carries its place."""

    date: WatchDate | None
    newest: dict | None


def film_watch_date(api: ApiClient, item: dict | None) -> FilmWatch | None:
    """The watch a film's page shows under its controls: only for a completed
    film. Runs off the UI loop. A failed load shows no line (logged)."""
    if not item or item.get("media_type") != "film" or item.get("status") != "completed":
        return None
    try:
        events = api.list_rewatch_events(item["id"])
    except Exception:
        log_api_failure(_log, "could not load the watch date of film %s", item.get("id"))
        return None
    return FilmWatch(WatchDate.of_film(events), events[0] if events else None)


# Size reason: over the limits until BACKLOG B36 splits it.
def event_date_control(page: ft.Page, api: ApiClient, event: dict, on_picked: Callable[[datetime], None]) -> ft.Control:
    """The moment of one row of the rewatch or rating history, with its pencil;
    plain text from a server without dates (no clock field on its watches)."""
    if "utc_offset_minutes" not in event:
        return ft.Text(format_moment(event["watched_at"], tr(page)), size=13)
    when = WatchDate(event["watched_at"], event["utc_offset_minutes"])
    return WatchDateLine(page, when, api.client_utc_offset(), on_picked, compact=True).control
