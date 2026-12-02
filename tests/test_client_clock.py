#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/01 10:02:01.014818
Revised: 2026/12/01 10:32:40.975787

Unit tests for client_clock.py: the device's offset from UTC in summer and
winter, in half-hour and quarter-hour zones, per day across a clock change,
and the None answer (logged at WARNING) when the platform can't tell.
"""

import logging
from datetime import UTC, date, datetime, timedelta, timezone

import pytest

import client_clock
from client_clock import local_utc_offset_minutes, picked_day

# Madrid's rules: UTC+1 in winter, UTC+2 from the last Sunday of March to the last Sunday of October.
_SUMMER_STARTS = datetime(2026, 3, 29, 2, 0)
_SUMMER_ENDS = datetime(2026, 10, 25, 3, 0)


def _device_zone(monkeypatch, zone_of, now: datetime) -> None:
    """Make this device's clock answer `zone_of(naive moment)` and read `now` as the current moment."""

    class FakeDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(now.year, now.month, now.day, now.hour, now.minute)

        @classmethod
        def combine(cls, day, at, tzinfo=None):
            return cls(day.year, day.month, day.day, at.hour, at.minute)

        def astimezone(self, tz=None):
            return self.replace(tzinfo=zone_of(self.replace(tzinfo=None)))

    monkeypatch.setattr(client_clock, "datetime", FakeDatetime)


def _madrid(moment: datetime) -> timezone:
    hours = 2 if _SUMMER_STARTS <= moment < _SUMMER_ENDS else 1
    return timezone(timedelta(hours=hours))


def test_summer_and_winter_give_their_own_offset(monkeypatch):
    _device_zone(monkeypatch, _madrid, datetime(2026, 7, 1, 12, 0))
    assert local_utc_offset_minutes() == 120
    assert local_utc_offset_minutes(date(2026, 1, 15)) == 60
    assert local_utc_offset_minutes(date(2026, 8, 15)) == 120


def test_the_offset_is_read_again_each_time(monkeypatch):
    """Daylight saving: an offset read in summer isn't kept for the winter."""
    _device_zone(monkeypatch, _madrid, datetime(2026, 7, 1, 12, 0))
    assert local_utc_offset_minutes() == 120
    _device_zone(monkeypatch, _madrid, datetime(2026, 11, 1, 12, 0))
    assert local_utc_offset_minutes() == 60


def test_a_day_is_read_at_the_midnight_that_opens_it(monkeypatch):
    """25 Oct 2026 opens on summer time and closes on winter time."""
    _device_zone(monkeypatch, _madrid, datetime(2026, 7, 1, 12, 0))
    assert local_utc_offset_minutes(date(2026, 10, 25)) == 120
    assert local_utc_offset_minutes(date(2026, 10, 26)) == 60


@pytest.mark.parametrize(("hours", "minutes"), [(5.5, 330), (-3.5, -210), (5.75, 345), (12.75, 765), (-12, -720)])
def test_half_and_quarter_hour_zones(monkeypatch, hours, minutes):
    zone = timezone(timedelta(hours=hours))
    _device_zone(monkeypatch, lambda moment: zone, datetime(2026, 5, 10, 12, 0))
    assert local_utc_offset_minutes() == minutes


def test_the_real_clock_matches_python_s_own_reading():
    now = datetime.now().astimezone()
    assert local_utc_offset_minutes() == round(now.utcoffset().total_seconds() / 60)


@pytest.mark.parametrize("error", [OSError("no tz database"), OverflowError("year out of range"), ValueError("bad")])
def test_a_platform_error_answers_none_and_warns(monkeypatch, caplog, error):
    def broken(moment):
        raise error

    _device_zone(monkeypatch, broken, datetime(2026, 5, 10, 12, 0))
    with caplog.at_level(logging.WARNING, logger=client_clock.__name__):
        assert local_utc_offset_minutes() is None
    assert [r.levelno for r in caplog.records if r.name == client_clock.__name__] == [logging.WARNING]


def test_a_clock_without_an_offset_answers_none_and_warns(monkeypatch, caplog):
    _device_zone(monkeypatch, lambda moment: None, datetime(2026, 5, 10, 12, 0))
    with caplog.at_level(logging.WARNING, logger=client_clock.__name__):
        assert local_utc_offset_minutes() is None
    assert any(r.levelno == logging.WARNING for r in caplog.records)


class TestPickedDay:
    """The day a date picker answered: Flet sends the picked local midnight as a UTC instant."""

    def test_a_plain_date_passes_through(self):
        assert picked_day(date(2015, 3, 2)) == date(2015, 3, 2)

    def test_a_naive_moment_keeps_its_day(self):
        assert picked_day(datetime(2015, 3, 2, 0, 0)) == date(2015, 3, 2)

    @pytest.mark.regression
    @pytest.mark.parametrize(
        ("hours", "sent"),
        [
            (1, datetime(2015, 3, 1, 23, 0, tzinfo=UTC)),
            (14, datetime(2015, 3, 1, 10, 0, tzinfo=UTC)),
            (-5, datetime(2015, 3, 2, 5, 0, tzinfo=UTC)),
            (-12, datetime(2015, 3, 2, 12, 0, tzinfo=UTC)),
        ],
    )
    def test_the_local_midnight_sent_as_utc_is_read_back_on_the_device_s_clock(self, monkeypatch, hours, sent):
        """Regression (item 52, found in the browser): 2 Mar picked on a +01:00 clock was saved as 1 Mar."""
        zone = timezone(timedelta(hours=hours))
        _device_zone(monkeypatch, lambda moment: zone, datetime(2026, 5, 10, 12, 0))

        class Sent(client_clock.datetime):
            def astimezone(self, tz=None):
                return datetime.astimezone(self, tz or zone)

        moment = Sent(sent.year, sent.month, sent.day, sent.hour, sent.minute, tzinfo=UTC)
        assert picked_day(moment) == date(2015, 3, 2)

    def test_a_platform_error_falls_back_to_the_utc_day_and_warns(self, caplog):
        class Broken(datetime):
            def astimezone(self, tz=None):
                raise OSError("no tz database")

        with caplog.at_level(logging.WARNING, logger=client_clock.__name__):
            assert picked_day(Broken(2015, 3, 2, 0, 0, tzinfo=UTC)) == date(2015, 3, 2)
        assert "could not read a picked day" in caplog.text
