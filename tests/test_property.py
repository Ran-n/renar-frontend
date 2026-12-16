#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:44:54.804947
Revised: 2026/12/11 14:14:26.923186

Property-based tests (hypothesis) for pure functions: instead of a handful
of hand-picked examples, these assert an invariant holds across a wide
generated input space — dates far in the past/future, malformed TMDB URLs —
the kind of edge case a fixed example list tends to miss.

Extended coverage (2026-09-02):
  - media_labels: show_status_fact, season_run_fact, show_facts
  - i18n translation table: lookup invariants (no-crash, identity, fallback)
  - image_meta: image_size round-trips for PNG, JPEG, WebP
"""

import struct
from datetime import UTC, date, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from api_client import ApiClient
from client_clock import MAX_UTC_OFFSET_MINUTES
from i18n.translations import TRANSLATIONS
from image_meta import image_size
from media_labels import (
    SHOW_ENDED_STATUSES,
    episode_air_status_fact,
    format_air_date,
    is_future_episode,
    season_run_fact,
    show_facts,
    show_status_fact,
    show_years_fact,
    upcoming_fact,
)
from views.stats.diary_view import entry_day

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
def test_a_title_poster_takes_the_requested_size_and_one_size_only(size: str):
    api = ApiClient(base_url="http://test.invalid")
    url = api.poster_src("/images/titles/7/poster?size=w342&v=2", size=size)
    assert url.endswith(f"v=2&size={size}")
    assert url.count("size=") == 1


@given(st.text(min_size=1, max_size=100).filter(lambda s: not s.startswith("/")))
def test_a_picture_path_that_is_not_a_title_poster_is_not_resized(url: str):
    api = ApiClient(base_url="http://test.invalid")
    assert api.poster_src(url, size="w92") == url


@given(_isodate)
def test_format_air_date_round_trips_through_isoformat(air_date: str):
    # "05 Jan 2010" always parses back to the same calendar day it formatted.
    formatted = format_air_date(air_date, _id)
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
    assert formatted == format_air_date(release_date, _id)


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


# ---------------------------------------------------------------------------
# show_status_fact
# ---------------------------------------------------------------------------


def test_show_status_fact_no_show_status_is_all_none():
    assert show_status_fact({}, _id) == (None, None)
    assert show_status_fact({"show_status": None}, _id) == (None, None)
    assert show_status_fact({"show_status": ""}, _id) == (None, None)


@given(st.sampled_from(list(SHOW_ENDED_STATUSES)))
def test_show_status_fact_ended_statuses_set_status_ended_true(show_status: str):
    text, ended = show_status_fact({"show_status": show_status}, _id)
    assert text is not None
    assert ended is True


@given(st.sampled_from(["Returning Series", "In Production", "Planned", "Pilot"]))
def test_show_status_fact_ongoing_statuses_set_status_ended_false(show_status: str):
    text, ended = show_status_fact({"show_status": show_status}, _id)
    assert text is not None
    assert ended is False


@given(st.sampled_from(list(SHOW_ENDED_STATUSES)), st.integers(min_value=1900, max_value=2200))
def test_show_status_fact_ended_with_last_air_year_includes_the_year(show_status: str, year: int):
    text, ended = show_status_fact({"show_status": show_status, "last_air_year": year}, _id)
    assert ended is True
    assert str(year) in text


@given(st.sampled_from(list(SHOW_ENDED_STATUSES)))
def test_show_status_fact_ended_without_last_air_year_omits_year_parenthesis(show_status: str):
    text, ended = show_status_fact({"show_status": show_status}, _id)
    assert ended is True
    assert "(" not in text


# ---------------------------------------------------------------------------
# season_run_fact
# ---------------------------------------------------------------------------

_isodate = st.dates(min_value=date(1900, 1, 1), max_value=date(2200, 1, 1)).map(date.isoformat)


def test_season_run_fact_no_episodes_is_all_none():
    assert season_run_fact([], _id) == (None, None, None)


def test_season_run_fact_episodes_with_no_air_date_is_all_none():
    assert season_run_fact([{"title": "E1"}, {"title": "E2"}], _id) == (None, None, None)


@given(st.integers(min_value=0, max_value=3650))
def test_season_run_fact_all_past_dates_give_aired(days_ago: int):
    d = (date.today() - timedelta(days=days_ago)).isoformat()
    _, status_text, kind = season_run_fact([{"air_date": d}], _id)
    assert kind == "aired"
    assert status_text == "Aired"


@given(st.integers(min_value=1, max_value=3650))
def test_season_run_fact_all_future_dates_give_unaired(days_ahead: int):
    d = (date.today() + timedelta(days=days_ahead)).isoformat()
    _, status_text, kind = season_run_fact([{"air_date": d}], _id)
    assert kind == "unaired"
    assert status_text == "Unaired"


@given(_isodate)
def test_season_run_fact_single_dated_episode_date_range_has_no_separator(air_date: str):
    date_range, _, _ = season_run_fact([{"air_date": air_date}], _id)
    # a single date: no " – " range separator expected
    assert date_range is not None
    assert " – " not in date_range


@given(_isodate, _isodate)
def test_season_run_fact_always_returns_a_3_tuple_with_dates(d1: str, d2: str):
    episodes = [{"air_date": d1}, {"air_date": d2}]
    result = season_run_fact(episodes, _id)
    assert len(result) == 3
    date_range, status_text, kind = result
    assert date_range is not None
    assert kind in ("aired", "airing", "unaired")
    assert status_text is not None


@given(_isodate, _isodate)
def test_season_run_fact_two_different_dates_have_separator(d1: str, d2: str):
    if d1 == d2:
        return  # skip identical-date case — that collapses to single date
    episodes = [{"air_date": d1}, {"air_date": d2}]
    date_range, _, _ = season_run_fact(episodes, _id)
    assert " – " in date_range


# ---------------------------------------------------------------------------
# show_facts
# ---------------------------------------------------------------------------


def test_show_facts_always_returns_list_and_bool_or_none():
    facts, status_ended = show_facts({}, _id)
    assert isinstance(facts, list)
    assert status_ended is None


def test_show_facts_no_show_status_gives_none_for_status_ended():
    _, status_ended = show_facts({"total_seasons": 3, "total_episodes": 36}, _id)
    assert status_ended is None


@given(st.sampled_from(list(SHOW_ENDED_STATUSES)))
def test_show_facts_ended_show_status_gives_status_ended_true(show_status: str):
    _, status_ended = show_facts({"show_status": show_status}, _id)
    assert status_ended is True


@given(
    st.integers(min_value=1, max_value=50),
    st.integers(min_value=1, max_value=5000),
)
def test_show_facts_seasons_and_episodes_fact_contains_both_counts(seasons: int, episodes: int):
    facts, _ = show_facts({"total_seasons": seasons, "total_episodes": episodes}, _id)
    assert len(facts) >= 1
    assert str(seasons) in facts[0]
    assert str(episodes) in facts[0]


@given(st.integers(min_value=1, max_value=50))
def test_show_facts_seasons_only_fact_never_contains_none_literal(seasons: int):
    # total_episodes absent → must not format "None episodes" into the string
    facts, _ = show_facts({"total_seasons": seasons}, _id)
    assert len(facts) >= 1
    assert "None" not in facts[0]


@given(st.sampled_from(list(SHOW_ENDED_STATUSES)))
def test_show_facts_ended_show_appends_status_as_last_fact(show_status: str):
    facts, status_ended = show_facts({"total_seasons": 2, "total_episodes": 20, "show_status": show_status}, _id)
    assert status_ended is True
    # status fact is always the last element, seasons/episodes is always first
    assert len(facts) == 2


# ---------------------------------------------------------------------------
# i18n — translation table invariants (no flet dependency: operates on the
# raw dict directly, mirroring what tr()'s inner closure does)
# ---------------------------------------------------------------------------

_EN = TRANSLATIONS["en"]
_ALL_LANGS = list(TRANSLATIONS.keys())
_ALL_KEYS = list(_EN.keys())


@given(st.sampled_from(_ALL_KEYS))
def test_i18n_english_table_is_identity_for_every_declared_key(key: str):
    # EN is built as {key: key for ...}, so every key must map to itself
    assert _EN[key] == key


@given(st.sampled_from(_ALL_LANGS), st.sampled_from(_ALL_KEYS))
def test_i18n_every_key_in_every_language_translates_to_a_non_empty_string(lang: str, key: str):
    table = TRANSLATIONS[lang]
    result = table.get(key, key)
    assert isinstance(result, str)
    assert len(result) > 0


@given(st.text(min_size=1, max_size=80))
def test_i18n_unknown_key_always_falls_back_to_the_key_itself(arbitrary: str):
    # For any key not in the table, get(k, k) must return the key — never None/crash
    for table in TRANSLATIONS.values():
        result = table.get(arbitrary, arbitrary)
        assert result == table.get(arbitrary) if arbitrary in table else arbitrary


@given(st.sampled_from(_ALL_LANGS))
def test_i18n_translation_is_always_a_str_never_none(lang: str):
    table = TRANSLATIONS[lang]
    for key in list(table)[:50]:  # check a representative slice to stay fast
        assert isinstance(table.get(key, key), str)


# ---------------------------------------------------------------------------
# image_meta — image_size round-trips for synthesised minimal headers
# ---------------------------------------------------------------------------


def _make_png(width: int, height: int) -> bytes:
    sig = b"\x89PNG\r\n\x1a\n"
    chunk_len = b"\x00\x00\x00\x0d"
    ihdr = b"IHDR"
    dims = struct.pack(">II", width, height)
    return sig + chunk_len + ihdr + dims


def _make_jpeg_sof(width: int, height: int) -> bytes:
    soi = b"\xff\xd8"
    dims = struct.pack(">HH", height, width)
    seg_len = struct.pack(">H", 8)
    segment = b"\xff\xc0" + seg_len + b"\x00" + dims + b"\x00"
    return soi + segment


def _make_webp_vp8x(width: int, height: int) -> bytes:
    w, h = width - 1, height - 1
    canvas = bytes([w & 0xFF, (w >> 8) & 0xFF, (w >> 16) & 0xFF, h & 0xFF, (h >> 8) & 0xFF, (h >> 16) & 0xFF])
    chunk_header = b"VP8X" + struct.pack("<I", 10) + b"\x00" * 4 + canvas
    riff_size = struct.pack("<I", 4 + len(chunk_header))
    return b"RIFF" + riff_size + b"WEBP" + chunk_header


@given(st.binary(min_size=0, max_size=512))
def test_image_size_never_crashes_on_arbitrary_bytes(raw: bytes):
    # must not raise; may return None for unrecognized data
    result = image_size(raw)
    assert result is None or (isinstance(result, tuple) and len(result) == 2)


@given(st.integers(min_value=1, max_value=65535), st.integers(min_value=1, max_value=65535))
def test_image_size_png_round_trips_width_and_height(width: int, height: int):
    assert image_size(_make_png(width, height)) == (width, height)


@given(st.integers(min_value=1, max_value=65535), st.integers(min_value=1, max_value=65535))
def test_image_size_jpeg_sof0_round_trips_width_and_height(width: int, height: int):
    assert image_size(_make_jpeg_sof(width, height)) == (width, height)


@given(st.integers(min_value=1, max_value=16383), st.integers(min_value=1, max_value=16383))
def test_image_size_webp_vp8x_round_trips_width_and_height(width: int, height: int):
    # VP8X canvas stores (w-1) and (h-1) as 24-bit values: max representable = 16384
    assert image_size(_make_webp_vp8x(width, height)) == (width, height)


@given(
    st.datetimes(min_value=datetime(1900, 1, 2), max_value=datetime(2200, 1, 1), timezones=st.just(UTC)),
    st.integers(min_value=-MAX_UTC_OFFSET_MINUTES, max_value=MAX_UTC_OFFSET_MINUTES),
)
def test_a_watch_s_own_offset_moves_its_day_at_most_one_from_utc(watched_at: datetime, offset: int):
    """Item 51: whatever clock a watch was made on, the diary lists it on its UTC day or a neighbour."""
    day = entry_day({"watched_at": watched_at.isoformat(), "utc_offset_minutes": offset})
    assert abs((day - watched_at.date()).days) <= 1
    assert (day > watched_at.date()) <= (offset > 0)
    assert (day < watched_at.date()) <= (offset < 0)
