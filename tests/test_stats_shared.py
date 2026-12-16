#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:59:17.259435
Revised: 2026/12/14 19:16:02.604641

Tests for the pure formatting helpers in views/stats/stats_shared.py.
"""

from views.stats.stats_shared import format_watch_time, shown_rank, standing_phrase


class TestFormatWatchTime:
    def test_zero_minutes_renders_as_zero_minutes(self):
        assert format_watch_time(0) == "0m"

    def test_minutes_only(self):
        assert format_watch_time(45) == "45m"

    def test_hours_and_minutes(self):
        assert format_watch_time(125) == "2h 5m"

    def test_exact_hour_omits_zero_minutes(self):
        assert format_watch_time(120) == "2h"

    def test_days_hours_minutes(self):
        assert format_watch_time(60 * 24 * 2 + 60 * 3 + 15) == "2d 3h 15m"

    def test_caps_at_three_units(self):
        minutes = 60 * 24 * 400 + 60 * 24 * 40 + 60 * 24 * 3 + 60 * 5 + 20  # ~1y 1mo 3d 5h 20m
        result = format_watch_time(minutes)
        assert len(result.split()) == 3

    def test_custom_translator_is_used_for_units(self):
        translated = {"y": "a", "mo": "mes", "d": "d", "h": "h", "m": "min"}
        assert format_watch_time(90, translated.get) == "1h 30min"


class TestStandingPhrase:
    def test_zero_total_users_returns_empty_string(self):
        assert standing_phrase(1, 0) == ""

    def test_a_lone_user_has_no_standing_rather_than_bottom_100_percent(self):
        assert standing_phrase(1, 1) == ""

    def test_first_place_is_top_of_the_range(self):
        assert standing_phrase(1, 100) == "top 1.0%"

    def test_last_place_is_bottom_not_top_hundred(self):
        assert standing_phrase(100, 100) == "bottom 1.0%"

    def test_upper_half_boundary_uses_top(self):
        assert standing_phrase(50, 100) == "top 50.0%"

    def test_just_past_upper_half_uses_bottom(self):
        assert standing_phrase(51, 100) == "bottom 50.0%"

    def test_custom_translator_is_used(self):
        assert standing_phrase(1, 100, lambda s: s.replace("top", "arriba")) == "arriba 1.0%"

    def test_an_unconfirmed_viewer_one_place_past_the_last_is_clamped_to_last(self):
        """The backend counts confirmed users only, so an unconfirmed viewer can rank total + 1: never 'bottom 0.0%'."""
        assert standing_phrase(101, 100) == "bottom 1.0%"

    def test_a_rank_far_past_the_total_is_clamped_too(self):
        assert standing_phrase(500, 100) == "bottom 1.0%"


class TestShownRank:
    def test_a_rank_past_the_last_place_shows_as_the_last(self):
        """Regression: an unconfirmed viewer saw "#101 of 100" on Stats and the ranking."""
        assert shown_rank(101, 100) == 100

    def test_a_rank_inside_the_total_is_kept(self):
        assert shown_rank(7, 100) == 7

    def test_no_total_keeps_the_rank(self):
        assert shown_rank(1, 0) == 1
