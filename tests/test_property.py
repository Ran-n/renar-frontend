#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:44:54.804947
Revised: 2026/08/19 12:15:34.761513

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
from media_labels import is_future_episode

pytestmark = pytest.mark.property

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
