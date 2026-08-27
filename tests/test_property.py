#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:44:54.804947
Revised: 2026/08/27 10:03:42.764572

Property-based tests (hypothesis) for pure functions: instead of a handful
of hand-picked examples, these assert an invariant holds across a wide
generated input space — dates far in the past/future, malformed TMDB URLs —
the kind of edge case a fixed example list tends to miss.
"""

from datetime import date, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from api_client import _tmdb_resize
from media_labels import (
    episode_air_status_fact,
    format_air_date,
    is_future_episode,
    show_years_fact,
    upcoming_fact,
)

pytestmark = pytest.mark.property


def _id(s):
    return s


_isodate = st.dates(min_value=date(1900, 1, 1), max_value=date(2200, 1, 1)).map(date.isoformat)


@given(_isodate)
def test_is_future_episode_agrees_with_a_direct_date_comparison(air_date: str):
    assert is_future_episode(air_date) == (date.fromisoformat(air_date) > date.today())


def test_is_future_episode_is_false_for_no_date():
    assert is_future_episode(None) is False
    assert is_future_episode("") is False


@given(st.integers(min_value=1, max_value=3650))
def test_is_future_episode_true_for_any_date_strictly_after_today(days_ahead: int):
    future = (date.today() + timedelta(days=days_ahead)).isoformat()
    assert is_future_episode(future) is True


@given(st.integers(min_value=0, max_value=3650))
def test_is_future_episode_false_for_today_or_any_date_before(days_ago: int):
    not_future = (date.today() - timedelta(days=days_ago)).isoformat()
    assert is_future_episode(not_future) is False


@given(st.sampled_from(["w92", "w154", "w185", "w342", "w500", "w780", "original"]))
def test_tmdb_resize_output_always_uses_the_requested_size_bucket(size: str):
    url = "https://image.tmdb.org/t/p/w342/abc123.jpg"
    assert f"/t/p/{size}/" in _tmdb_resize(url, size)


@given(st.text(min_size=1, max_size=100))
def test_tmdb_resize_is_a_noop_for_any_non_tmdb_url(url: str):
    if "image.tmdb.org/t/p/" not in url:
        assert _tmdb_resize(url, "w92") == url


@given(_isodate)
def test_format_air_date_round_trips_through_isoformat(air_date: str):
    # "05 Jan 2010" always parses back to the same calendar day it formatted.
    formatted = format_air_date(air_date)
    assert date.fromisoformat(air_date).strftime("%d %b %Y") == formatted


@given(st.integers(min_value=0, max_value=3650))
def test_episode_air_status_fact_aired_for_today_or_any_date_before(days_ago: int):
    air_date = (date.today() - timedelta(days=days_ago)).isoformat()
    text, kind = episode_air_status_fact(air_date, _id)
    assert kind == "aired"
    assert text == "Aired"


@given(st.integers(min_value=1, max_value=3650))
def test_episode_air_status_fact_unaired_for_any_future_date(days_ahead: int):
    air_date = (date.today() + timedelta(days=days_ahead)).isoformat()
    text, kind = episode_air_status_fact(air_date, _id)
    assert kind == "unaired"
    assert text == "Unaired"


def test_episode_air_status_fact_no_date_is_all_none():
    assert episode_air_status_fact(None, _id) == (None, None)
    assert episode_air_status_fact("", _id) == (None, None)


@given(st.integers(min_value=0, max_value=3650))
def test_upcoming_fact_is_none_for_today_or_any_date_before(days_ago: int):
    release_date = (date.today() - timedelta(days=days_ago)).isoformat()
    assert upcoming_fact(release_date, _id) == (None, None)


@given(st.integers(min_value=1, max_value=3650))
def test_upcoming_fact_labels_any_future_date_upcoming(days_ahead: int):
    release_date = (date.today() + timedelta(days=days_ahead)).isoformat()
    label, formatted = upcoming_fact(release_date, _id)
    assert label == "Upcoming"
    assert formatted == format_air_date(release_date)


@given(st.integers(min_value=1900, max_value=2200))
def test_show_years_fact_no_status_is_just_the_start_year(start: int):
    assert show_years_fact({"year": start}, _id) == str(start)


@given(st.integers(min_value=1900, max_value=2200), st.integers(min_value=0, max_value=50))
def test_show_years_fact_ended_shows_a_range_when_years_differ(start: int, span: int):
    end = start + span
    result = show_years_fact({"year": start, "show_status": "Ended", "last_air_year": end}, _id)
    if span == 0:
        assert result == str(start)
    else:
        assert result == f"{start}–{end}"
