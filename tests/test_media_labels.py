#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 03:02:58.101951
Revised: 2026/12/14 19:12:11.135701

media_labels: status labels, per-type feed verbs and show production status.
"""

from datetime import date, datetime, timedelta, timezone

import pytest

from i18n.translations import TRANSLATIONS
from media_labels import (
    SHOW_ENDED_STATUSES,
    STATUS_VALUES,
    active_status_options,
    allowed_statuses,
    episode_air_status_fact,
    format_air_date,
    format_date,
    format_moment,
    format_moment_day,
    season_option_text,
    season_run_fact,
    show_facts,
    show_is_airing,
    show_status_fact,
    show_status_label,
    show_years_fact,
    status_label,
    status_options,
    status_verb,
)


def _id(s):
    """Identity translator — returns the English source string unchanged."""
    return s


def test_status_label_known_values():
    assert status_label("want_to_watch") == "Planned"
    assert status_label("completed") == "Finished"


def test_status_label_unknown_value_falls_through():
    assert status_label("mystery_status") == "mystery_status"


def test_show_is_airing():
    assert show_is_airing("tv_show", "Returning Series")
    assert show_is_airing("tv_show", "In Production")
    for ended in SHOW_ENDED_STATUSES:
        assert not show_is_airing("tv_show", ended)
    assert not show_is_airing("tv_show", None)  # unknown: not treated as airing
    assert not show_is_airing("film", "Returning Series")


def test_airing_show_is_never_offered_finished():
    values = [v for v, _label in status_options("tv_show", show_status="Returning Series")]
    assert values == [v for v in STATUS_VALUES if v != "completed"]
    assert allowed_statuses("tv_show", "Returning Series", ["paused", "completed", "dropped"]) == ["paused", "dropped"]


def test_ended_or_unknown_show_is_offered_finished():
    for show_status in (*SHOW_ENDED_STATUSES, None):
        assert "completed" in [v for v, _label in status_options("tv_show", show_status=show_status)]
    assert allowed_statuses("film", None, ["completed"]) == ["completed"]


def test_status_options_cover_all_statuses():
    values = [v for v, _label in status_options("film")]
    assert values == STATUS_VALUES


def test_active_status_options_exclude_dropped():
    values = [v for v, _label in active_status_options("film")]
    assert "dropped" not in values
    assert values == [v for v in STATUS_VALUES if v != "dropped"]


def test_status_verb_reads_per_type():
    assert status_verb({"media_type": "film", "status": "watching"}) == "is watching"
    assert status_verb({"media_type": "tv_show", "status": "watching"}) == "is watching"
    assert status_verb({"media_type": "tv_show", "status": "paused"}) == "paused"


def test_status_verb_unknown_status_falls_through():
    assert status_verb({"media_type": "film", "status": "later"}) == "later"


def test_show_status_label():
    assert show_status_label(None) is None
    assert show_status_label("Returning Series") == "Airing"
    assert show_status_label("Some New TMDB State") == "Some New TMDB State"
    for ended in SHOW_ENDED_STATUSES:
        assert show_status_label(ended) == ended


def test_show_status_fact_no_status():
    facts, ended = show_status_fact({}, _id)
    assert facts is None
    assert ended is None


def test_show_status_fact_airing():
    facts, ended = show_status_fact({"show_status": "Returning Series"}, _id)
    assert facts == "Airing"
    assert ended is False


def test_show_status_fact_ended_with_year():
    facts, ended = show_status_fact({"show_status": "Ended", "last_air_year": 2019}, _id)
    assert facts == "Ended (2019)"
    assert ended is True


def test_show_status_fact_ended_without_year():
    facts, ended = show_status_fact({"show_status": "Canceled"}, _id)
    assert facts == "Canceled"
    assert ended is True


def test_show_years_fact_no_year():
    assert show_years_fact({}, _id) is None


def test_show_years_fact_no_status():
    assert show_years_fact({"year": 2015}, _id) == "2015"


def test_show_years_fact_returning():
    result = show_years_fact({"year": 2015, "show_status": "Returning Series"}, _id)
    # uses the "{start}–present" key — identity translator returns the format string
    assert "2015" in result
    assert "present" in result


def test_show_years_fact_ended_with_range():
    assert show_years_fact({"year": 2010, "show_status": "Ended", "last_air_year": 2018}, _id) == "2010–2018"


def test_show_years_fact_ended_same_year():
    # start == end: show just the single year
    assert show_years_fact({"year": 2020, "show_status": "Ended", "last_air_year": 2020}, _id) == "2020"


def test_show_facts_film_no_seasons():
    facts, status_ended = show_facts({}, _id)
    assert facts == []
    assert status_ended is None


def test_show_facts_seasons_and_episodes():
    data = {"total_seasons": 3, "total_episodes": 30, "show_status": "Returning Series"}
    facts, status_ended = show_facts(data, _id)
    assert any("3" in f and "30" in f for f in facts)
    assert status_ended is False
    # status fact appended last
    assert facts[-1] == "Airing"


@pytest.mark.parametrize(
    ("seasons", "episodes", "expected"),
    [
        (1, 8, "1 season · 8 episodes"),
        (1, 1, "1 season · 1 episode"),
        (3, 30, "3 seasons · 30 episodes"),
        (1, None, "1 season"),
    ],
)
def test_show_facts_one_is_singular(seasons, episodes, expected):
    facts, _status = show_facts({"total_seasons": seasons, "total_episodes": episodes}, _id)
    assert facts == [expected]


def test_show_facts_seasons_only_no_episodes():
    # total_episodes not set (nullable per docstring)
    data = {"total_seasons": 2, "show_status": "Ended", "last_air_year": 2021}
    facts, status_ended = show_facts(data, _id)
    assert any("2" in f for f in facts)
    assert status_ended is True


def test_show_facts_status_ended_is_last():
    data = {"total_seasons": 5, "total_episodes": 60, "show_status": "Canceled"}
    facts, status_ended = show_facts(data, _id)
    assert len(facts) == 2
    assert facts[-1] == "Canceled"
    assert status_ended is True


# ---------- dates ----------


def test_format_date_is_day_month_year_with_a_padded_day():
    assert format_date(date(2026, 5, 9), _id) == "09 May 2026"
    assert format_air_date("2010-01-05", _id) == "05 Jan 2010"


@pytest.mark.parametrize(
    ("lang", "expected"),
    [("gl", "05 xan 2010"), ("pt", "05 jan 2010"), ("es", "05 ene 2010"), ("eo", "05 jan 2010")],
)
def test_format_date_month_follows_the_ui_language(lang, expected):
    """Regression: dates were built with strftime("%b"), which follows the
    process locale, so every UI language showed English month names."""
    table = TRANSLATIONS[lang]
    assert format_date(date(2010, 1, 5), lambda s: table.get(s, s)) == expected


@pytest.mark.parametrize("lang", ["gl", "pt", "es", "eo"])
def test_every_month_has_a_distinct_abbreviation_in_every_language(lang):
    table = TRANSLATIONS[lang]
    months = [format_date(date(2026, month, 1), lambda s: table.get(s, s)).split()[1] for month in range(1, 13)]
    assert len(set(months)) == 12
    assert all(month.islower() for month in months)  # none fell back to the capitalized English key


def test_season_run_fact_dates_follow_the_ui_language():
    table = TRANSLATIONS["es"]
    episodes = [{"air_date": "2010-01-05"}, {"air_date": "2010-08-17"}]
    date_range, _status, _kind = season_run_fact(episodes, lambda s: table.get(s, s))
    assert date_range == "05 ene 2010 – 17 ago 2010"


def test_season_run_fact_no_dated_episodes():
    date_range, status_text, kind = season_run_fact([{"air_date": None}, {}], _id)
    assert date_range is None
    assert status_text is None
    assert kind is None


def test_season_run_fact_single_dated_episode():
    date_range, status_text, ended = season_run_fact([{"air_date": "2010-01-05"}], _id)
    assert date_range == "05 Jan 2010"
    assert "-" not in date_range


def test_season_run_fact_range_spans_first_to_last():
    episodes = [
        {"air_date": "2010-03-19"},
        {"air_date": "2010-01-05"},
        {"air_date": None},
        {"air_date": "2010-02-12"},
    ]
    date_range, _status, _ended = season_run_fact(episodes, _id)
    assert date_range == "05 Jan 2010 – 19 Mar 2010"
    # the range separator must be unambiguous against each date's own
    # internal separators — no "-" left in either date after reformatting
    assert "-" not in date_range


def test_season_run_fact_aired_once_last_episode_out():
    date_range, status_text, kind = season_run_fact([{"air_date": "2010-01-05"}], _id)
    assert kind == "aired"
    assert status_text == "Aired"


def test_season_run_fact_unaired_while_first_episode_still_future():
    date_range, status_text, kind = season_run_fact([{"air_date": "2999-01-05"}], _id)
    assert kind == "unaired"
    assert status_text == "Unaired"


def test_season_run_fact_airing_mid_run():
    episodes = [{"air_date": "2010-01-05"}, {"air_date": "2999-01-05"}]
    date_range, status_text, kind = season_run_fact(episodes, _id)
    assert kind == "airing"
    assert status_text == "Airing"


def test_episode_air_status_fact_no_air_date():
    status_text, kind = episode_air_status_fact(None, _id)
    assert status_text is None
    assert kind is None


def test_episode_air_status_fact_aired():
    status_text, kind = episode_air_status_fact("2010-01-05", _id)
    assert kind == "aired"
    assert status_text == "Aired"


def test_episode_air_status_fact_unaired():
    status_text, kind = episode_air_status_fact("2999-01-05", _id)
    assert kind == "unaired"
    assert status_text == "Unaired"


def test_labels_and_verbs_are_translated_everywhere():
    """The dynamic strings (labels/verbs resolved at runtime, invisible to the
    AST scan in test_translations) must still exist in every locale table."""
    dynamic = {status_label(v) for v in STATUS_VALUES}
    dynamic |= {status_verb({"media_type": t, "status": v}) for v in STATUS_VALUES for t in ("film", "tv_show")}
    dynamic |= {"Airing", "Ended", "Canceled", "In production"}
    for lang, table in TRANSLATIONS.items():
        missing = dynamic - set(table)
        assert not missing, f"[{lang}] missing keys: {sorted(missing)}"


class _MadridDatetime(datetime):
    """A device two hours ahead of UTC."""

    def astimezone(self, tz=None):
        return super().astimezone(tz or timezone(timedelta(hours=2)))


@pytest.fixture
def madrid(monkeypatch):
    monkeypatch.setattr("media_labels.datetime", _MadridDatetime)


@pytest.mark.parametrize(
    ("iso", "expected"),
    [
        ("2026-08-18T14:33:20.294880+00:00", "18 Aug 2026 16:33"),
        ("2026-08-18T23:30:00Z", "19 Aug 2026 01:30"),
        ("2026-08-18T14:33:20", "18 Aug 2026 16:33"),  # no zone: the server's UTC
    ],
)
def test_moments_are_shown_on_the_local_clock(madrid, iso, expected):
    assert format_moment(iso, str) == expected
    assert format_moment_day(iso, str) == expected[:11]


@pytest.mark.parametrize(
    ("offset", "expected"),
    [(60, "05 Jan 2026 21:40"), (-300, "05 Jan 2026 15:40"), (330, "06 Jan 2026 02:10"), (0, "05 Jan 2026 20:40")],
)
def test_a_moment_is_shown_on_the_clock_it_was_recorded_on(madrid, offset, expected):
    """Item 52: a watch shows on its own clock, whatever this device's zone (here Madrid's)."""
    assert format_moment("2026-01-05T20:40:00Z", str, offset) == expected
    assert format_moment_day("2026-01-05T20:40:00Z", str, offset) == expected[:11]


@pytest.mark.parametrize(("iso", "year"), [("9999-06-01T00:00:00Z", "9999"), ("1960-06-01T00:00:00Z", "1960")])
def test_a_moment_outside_the_platforms_clock_is_still_shown(iso, year):
    """Regression: Windows raises for these, and premium for good is one."""
    assert format_moment_day(iso, str) == f"01 Jun {year}"
    assert format_moment(iso, str).startswith(f"01 Jun {year} ")


def test_a_season_of_one_episode_reads_in_the_singular():
    """Regression: the season picker said '1 eps'."""
    assert season_option_text("Season 1", 1, str) == "Season 1 · 1 ep"
    assert season_option_text("Season 1", 8, str) == "Season 1 · 8 eps"
