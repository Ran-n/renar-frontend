#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/01 10:11:22.860209
Revised: 2026/12/14 01:22:58.658874

Unit tests for views/title/watch_date.py (item 52): the watch date line shown,
hidden and undated; the two pickers (each dismissal, the same moment, a time
still to come); a save, a refusal, no connection and a double tap; the clock
a moment is shown and picked on; a film's date and a history row's pencil.
Fake Page (threads inline, dialogs recorded) and a MagicMock ApiClient.
"""

import logging
from datetime import UTC, date, datetime, time, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import httpx
import pytest
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError
from views.title import watch_date as module
from views.title.watch_date import (
    FIRST_DAY,
    FilmWatch,
    WatchDate,
    WatchDateLine,
    event_date_control,
    film_watch_date,
    pick_moment,
    watch_date_line,
)

PLUS_ONE = timezone(timedelta(minutes=60))
JAN_5 = WatchDate("2026-01-05T20:40:00+00:00", 60)  # 21:40 on a UTC+1 clock


def fake_page() -> SimpleNamespace:
    page = SimpleNamespace(route="/title", _renar_lang="en", theme_mode=ft.ThemeMode.DARK)
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None, get=lambda *a, **k: None))
    page.navigate = lambda route: None
    add_dialogs(page)
    return page


def make_api(device_offset: int | None = 60) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.client_utc_offset.return_value = device_offset
    return api


def button(line: ft.Column) -> ft.Container:
    return line.controls[0]


def label(line: ft.Column) -> str:
    return button(line).content.controls[0].value


def error_text(line: ft.Column) -> ft.Text:
    return line.controls[1]


def choose(page, value) -> None:
    """Pick `value` in the picker on top and confirm it."""
    picker = page._dialogs[-1]
    picker.value = value
    picker.on_change(SimpleNamespace(control=picker))


def build(when=JAN_5, *, api=None, save=None, on_saved=None):
    page = fake_page()
    api = api or make_api()
    save = save or MagicMock(return_value={})
    on_saved = on_saved or MagicMock()
    line = watch_date_line(page, api, when, save, on_saved)
    return page, line, save, on_saved


class TestWatchDate:
    def test_a_row_without_a_date_field_is_an_older_server(self):
        assert WatchDate.of(None) is None
        assert WatchDate.of({"season": 1, "episode": 2}) is None

    def test_a_row_gives_its_date_and_clock(self):
        assert WatchDate.of({"watched_at": "2026-01-05T20:40:00Z", "utc_offset_minutes": -300}) == WatchDate(
            "2026-01-05T20:40:00Z", -300
        )
        assert WatchDate.of({"watched_at": "2026-01-05T20:40:00Z"}) == WatchDate("2026-01-05T20:40:00Z", None)

    def test_a_film_s_date_is_its_newest_watch(self):
        events = [
            {"id": 2, "watched_at": "2026-02-01T10:00:00Z", "utc_offset_minutes": 120},
            {"id": 1, "watched_at": "2025-02-01T10:00:00Z", "utc_offset_minutes": None},
        ]
        assert WatchDate.of_film(events) == WatchDate("2026-02-01T10:00:00Z", 120)

    def test_a_film_without_watches_is_undated(self):
        assert WatchDate.of_film([]) == WatchDate(None)

    def test_a_film_from_an_older_server_shows_nothing(self):
        assert WatchDate.of_film([{"id": 1, "watched_at": "2026-02-01T10:00:00Z"}]) is None

    @pytest.mark.parametrize(("own", "device", "minutes"), [(120, 60, 120), (None, -300, -300), (0, 60, 0)])
    def test_the_watch_s_own_clock_wins_over_the_device_s(self, own, device, minutes):
        zone = WatchDate("2026-01-05T20:40:00Z", own).zone(device)
        assert zone.utcoffset(None) == timedelta(minutes=minutes)

    def test_without_any_clock_the_device_s_local_zone_is_used(self):
        zone = WatchDate("2026-01-05T20:40:00Z").zone(None)
        assert zone.utcoffset(datetime.now()) == datetime.now().astimezone().utcoffset()

    def test_the_pickers_start_at_the_stored_moment_on_its_clock(self):
        start = WatchDate("2026-01-05T20:40:31+00:00", 60).start(PLUS_ONE)
        assert start == datetime(2026, 1, 5, 21, 40, tzinfo=PLUS_ONE)

    def test_an_undated_watch_starts_now(self):
        start = WatchDate(None).start(PLUS_ONE)
        assert abs(start - datetime.now(PLUS_ONE)) < timedelta(minutes=1)
        assert start.second == 0


class TestLine:
    def test_hidden_without_a_watch_or_dates(self):
        _page, line, _save, _saved = build(None)
        assert line is None

    def test_shows_the_moment_on_its_own_clock(self):
        _page, line, _save, _saved = build(WatchDate("2026-01-05T20:40:00+00:00", 60))
        assert label(line) == "Watched 05 Jan 2026 21:40"
        assert button(line).content.controls[1].icon == ft.Icons.EDIT_OUTLINED
        assert button(line).tooltip == "Change the date"

    def test_a_row_without_a_clock_shows_the_device_s_local_time(self):
        _page, line, _save, _saved = build(WatchDate("2026-01-05T20:40:00+00:00"))
        moment = datetime(2026, 1, 5, 20, 40, tzinfo=UTC).astimezone()
        assert label(line) == f"Watched {moment:%d Jan %Y %H:%M}"

    def test_an_undated_film_asks_for_its_date(self):
        _page, line, _save, _saved = build(WatchDate(None))
        assert label(line) == "Add the date you watched it"

    def test_the_text_wraps_instead_of_being_cut(self):
        """At 360 px a long language's line must wrap: a loose flexible text, no ellipsis."""
        _page, line, _save, _saved = build()
        text = button(line).content.controls[0]
        assert text.expand and text.expand_loose
        assert text.max_lines is None and text.overflow != ft.TextOverflow.ELLIPSIS

    def test_in_the_user_s_language(self):
        page = fake_page()
        page._renar_lang = "es"
        line = watch_date_line(page, make_api(), WatchDate("2026-01-05T20:40:00+00:00", 60), MagicMock(), MagicMock())
        assert label(line) == "Visto el 05 ene 2026 21:40"


class TestPicking:
    def test_a_tap_opens_the_date_picker_at_the_stored_day(self):
        page, line, _save, _saved = build()
        button(line).on_click(None)
        picker = page._dialogs[-1]
        assert isinstance(picker, ft.DatePicker)
        assert picker.value == date(2026, 1, 5)
        assert (picker.first_date, picker.last_date) == (FIRST_DAY, datetime.now(PLUS_ONE).date())

    def test_a_day_then_a_time_saves_that_moment_on_the_watch_s_clock(self):
        page, line, save, on_saved = build()
        button(line).on_click(None)
        choose(page, datetime(2015, 3, 2))
        time_picker = page._dialogs[-1]
        assert isinstance(time_picker, ft.TimePicker)
        assert time_picker.value == time(21, 40)
        choose(page, time(22, 15))
        save.assert_called_once_with(datetime(2015, 3, 2, 22, 15, tzinfo=PLUS_ONE))
        on_saved.assert_called_once()

    def test_the_device_s_clock_dates_a_watch_without_one(self):
        page, line, save, _saved = build(WatchDate("2026-01-05T20:40:00+00:00"), api=make_api(-300))
        button(line).on_click(None)
        choose(page, date(2015, 3, 2))
        choose(page, time(8, 0))
        moment = save.call_args.args[0]
        assert moment.utcoffset() == timedelta(minutes=-300)

    def test_dismissing_the_date_picker_changes_nothing(self):
        page, line, save, _saved = build()
        button(line).on_click(None)
        page._dialogs[-1].on_dismiss and page._dialogs[-1].on_dismiss(None)
        assert len(page._dialogs) == 1  # no time picker followed
        save.assert_not_called()

    def test_dismissing_the_time_picker_changes_nothing(self):
        page, line, save, _saved = build()
        button(line).on_click(None)
        choose(page, date(2015, 3, 2))
        time_picker = page._dialogs[-1]
        assert time_picker.on_dismiss is None or time_picker.on_dismiss(None) is None
        save.assert_not_called()

    def test_the_same_moment_sends_nothing(self):
        page, line, save, _saved = build()
        button(line).on_click(None)
        choose(page, date(2026, 1, 5))
        choose(page, time(21, 40))
        save.assert_not_called()

    def test_a_time_of_today_still_to_come_is_refused_in_place(self):
        page, line, save, _saved = build(WatchDate("2026-01-05T20:40:00+00:00", 0), api=make_api(0))
        now = datetime.now(UTC)
        if now.hour == 23:
            pytest.skip("no later time today to pick in the last hour of the UTC day")
        button(line).on_click(None)
        choose(page, now.date())
        choose(page, time(23, 59))
        save.assert_not_called()
        assert error_text(line).visible is True
        assert error_text(line).value == "That moment hasn't come yet"

    def test_a_valid_pick_after_a_refused_one_hides_the_error(self):
        page, line, save, _saved = build()
        error_text(line).visible = True
        button(line).on_click(None)
        choose(page, date(2015, 3, 2))
        choose(page, time(8, 0))
        assert error_text(line).visible is False
        save.assert_called_once()

    def test_the_date_picker_opens_within_its_range(self):
        """A stored moment outside 1900..today still opens the picker on a day it can show."""
        page = fake_page()
        pick_moment(page, datetime(1880, 1, 1, tzinfo=PLUS_ONE), MagicMock())
        assert page._dialogs[-1].value == FIRST_DAY


class TestSaving:
    def _pick(self, page, line):
        button(line).on_click(None)
        choose(page, date(2015, 3, 2))
        choose(page, time(8, 0))

    def test_a_refusal_shows_the_app_s_own_text_and_keeps_the_old_date(self):
        page, line, save, on_saved = build(save=MagicMock(side_effect=ApiError(422, "watched_at is before 1900")))
        self._pick(page, line)
        snack = page._dialogs[-1]
        assert isinstance(snack, ft.SnackBar)
        assert snack.content.value == "Could not change the date — please try again."
        assert label(line) == "Watched 05 Jan 2026 21:40"
        assert button(line).disabled is False and button(line).opacity == 1.0
        on_saved.assert_not_called()

    def test_a_refusal_after_the_reader_has_left_the_screen_is_not_toasted(self):
        page, line, _save, on_saved = build(save=MagicMock(side_effect=ApiError(422, "watched_at is before 1900")))
        page.route = "/library"
        self._pick(page, line)
        assert not any(isinstance(d, ft.SnackBar) for d in page._dialogs)
        on_saved.assert_not_called()

    def test_no_connection_says_so(self):
        page, line, _save, on_saved = build(save=MagicMock(side_effect=httpx.ConnectError("down")))
        self._pick(page, line)
        assert page._dialogs[-1].content.value == "Cannot reach server"
        on_saved.assert_not_called()

    def test_the_refusal_is_in_the_user_s_language(self):
        page = fake_page()
        page._renar_lang = "gl"
        save = MagicMock(side_effect=ApiError(422, "watched_at is before 1900"))
        line = watch_date_line(page, make_api(), WatchDate("2026-01-05T20:40:00+00:00", 60), save, MagicMock())
        self._pick(page, line)
        assert page._dialogs[-1].content.value == "Non se puido cambiar a data — inténtao de novo."

    def test_while_saving_it_is_greyed_out_and_deaf_to_taps(self):
        page, line, save, on_saved = build()
        pending = []
        page.run_thread = lambda fn, *a, **k: pending.append(fn)
        self._pick(page, line)
        assert button(line).disabled is True
        assert button(line).opacity == pytest.approx(0.4)
        open_dialogs = len(page._dialogs)
        button(line).on_click(None)  # a second tap while the first is on its way
        assert len(page._dialogs) == open_dialogs
        pending.pop()()
        save.assert_called_once()
        on_saved.assert_called_once()
        assert button(line).disabled is False


class TestFilmAndHistory:
    @pytest.mark.parametrize(
        "item",
        [
            None,
            {"id": 1, "media_type": "tv_show", "status": "completed"},
            {"id": 1, "media_type": "film", "status": "watching"},
        ],
    )
    def test_only_a_completed_film_has_a_date(self, item):
        api = make_api()
        assert film_watch_date(api, item) is None
        api.list_rewatch_events.assert_not_called()

    def test_a_completed_film_reads_its_newest_watch(self):
        api = make_api()
        newest = {"id": 3, "watched_at": "2026-02-01T10:00:00Z", "utc_offset_minutes": 0, "place": "tv"}
        api.list_rewatch_events.return_value = [newest]
        assert film_watch_date(api, {"id": 9, "media_type": "film", "status": "completed"}) == FilmWatch(
            WatchDate("2026-02-01T10:00:00Z", 0), newest
        )
        api.list_rewatch_events.assert_called_once_with(9)

    def test_a_film_never_dated_has_no_newest_watch(self):
        api = make_api()
        api.list_rewatch_events.return_value = []
        assert film_watch_date(api, {"id": 9, "media_type": "film", "status": "completed"}) == FilmWatch(
            WatchDate(None), None
        )

    def test_a_failed_load_shows_no_line_and_is_logged(self, caplog):
        api = make_api()
        api.list_rewatch_events.side_effect = httpx.ConnectError("down")
        with caplog.at_level(logging.WARNING, logger=module.__name__):
            assert film_watch_date(api, {"id": 9, "media_type": "film", "status": "completed"}) is None
        assert "could not load the watch date" in caplog.text

    def test_a_history_row_gets_a_pencil(self):
        on_picked = MagicMock()
        page = fake_page()
        control = event_date_control(
            page, make_api(), {"id": 1, "watched_at": "2026-01-05T20:40:00+00:00", "utc_offset_minutes": 60}, on_picked
        )
        assert label(control) == "05 Jan 2026 21:40"
        button(control).on_click(None)
        choose(page, date(2015, 3, 2))
        choose(page, time(8, 0))
        on_picked.assert_called_once_with(datetime(2015, 3, 2, 8, 0, tzinfo=PLUS_ONE))

    def test_a_history_row_from_an_older_server_is_plain_text(self):
        control = event_date_control(
            fake_page(), make_api(), {"id": 1, "watched_at": "2026-01-05T20:40:00+00:00"}, None
        )
        assert isinstance(control, ft.Text)

    def test_the_line_class_reads_the_device_clock_only_when_opened(self):
        """Building a line never reads the clock: a failure there can't break the page."""
        line = WatchDateLine(fake_page(), WatchDate("2026-01-05T20:40:00+00:00"), object(), MagicMock())
        assert label(line.control).startswith("Watched")
