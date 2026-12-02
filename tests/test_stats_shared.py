#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:59:17.259435
Revised: 2026/12/01 10:32:41.666513

Tests for the pure formatting helpers in views/stats/stats_shared.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest

from api_client import ApiClient, ApiError
from views.stats.stats_shared import format_watch_time, load_stats, standing_phrase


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

    def test_first_place_is_top_of_the_range(self):
        assert standing_phrase(1, 100) == "top 1.0%"

    def test_last_place_is_bottom_not_top_hundred(self):
        assert standing_phrase(100, 100) == "bottom 1.0%"

    def test_upper_half_boundary_uses_top(self):
        assert standing_phrase(50, 100) == "top 50.0%"

    def test_just_past_upper_half_uses_bottom(self):
        assert standing_phrase(51, 100) == "bottom 50.0%"

    def test_single_user_is_bottom_100_percent(self):
        # rank*2 (2) > total_users (1) -> falls into the "bottom" branch,
        # not "top" -- the sole ranked user is simultaneously first and last.
        assert standing_phrase(1, 1) == "bottom 100.0%"

    def test_custom_translator_is_used(self):
        assert standing_phrase(1, 100, lambda s: s.replace("top", "arriba")) == "arriba 1.0%"


def _fake_page():
    return SimpleNamespace(_renar_lang="en", update=lambda: None)


class TestLoadStats:
    def test_no_cache_fresh_data_renders_once(self):
        page = _fake_page()
        api = MagicMock(spec=ApiClient)
        api.cache_get.return_value = None
        api.stats.return_value = {"count": 5}
        api.cache_set_changed.return_value = True
        content = ft.Column()
        calls = []
        load_stats(page, api, content, calls.append)
        assert calls == [{"count": 5}]

    @pytest.mark.parametrize("offset", [120, -300, None])
    def test_asks_on_the_device_s_clock(self, offset):
        """Item 51: streaks and weekdays follow the user's clock; None (the web
        app, or a device that can't tell) sends none and the server counts UTC
        days."""
        page = _fake_page()
        api = MagicMock(spec=ApiClient)
        api.cache_get.return_value = None
        api.client_utc_offset.return_value = offset
        api.stats.return_value = {"count": 5}
        api.cache_set_changed.return_value = True
        load_stats(page, api, ft.Column(), lambda s: None)
        api.stats.assert_called_once_with(utc_offset=offset)
        api.cache_set_changed.assert_called_once_with("stats", {"count": 5})  # the cache key stays

    def test_cache_hit_renders_stale_then_fresh(self):
        page = _fake_page()
        api = MagicMock(spec=ApiClient)
        api.cache_get.return_value = {"count": 3}
        api.stats.return_value = {"count": 7}
        api.cache_set_changed.return_value = True
        content = ft.Column()
        calls = []
        load_stats(page, api, content, calls.append)
        assert calls == [{"count": 3}, {"count": 7}]

    def test_api_error_401_triggers_handle_401_and_returns(self):
        page = _fake_page()
        api = MagicMock(spec=ApiClient)
        api.cache_get.return_value = None
        err = ApiError(401, "Unauthorized")
        api.stats.side_effect = err
        content = ft.Column()
        calls = []
        with patch("views.stats.stats_shared.handle_401", return_value=True) as mock_401:
            load_stats(page, api, content, calls.append)
            mock_401.assert_called_once_with(page, api, err)
        assert calls == []

    def test_api_error_non_401_sets_s_none_and_renders(self):
        page = _fake_page()
        api = MagicMock(spec=ApiClient)
        api.cache_get.return_value = None
        api.stats.side_effect = ApiError(503, "unavailable")
        api.cache_set_changed.return_value = True
        content = ft.Column()
        calls = []
        with patch("views.stats.stats_shared.handle_401", return_value=False):
            load_stats(page, api, content, calls.append)
        assert calls == [None]

    def test_a_server_error_is_logged(self, caplog):
        api = MagicMock(spec=ApiClient)
        api.cache_get.return_value = None
        api.stats.side_effect = ApiError(503, "unavailable")
        with caplog.at_level("WARNING"):
            load_stats(_fake_page(), api, ft.Column(), lambda stats: None)
        assert "could not load stats" in caplog.text

    def test_general_exception_sets_s_none_and_renders(self):
        page = _fake_page()
        api = MagicMock(spec=ApiClient)
        api.cache_get.return_value = None
        api.stats.side_effect = ConnectionError("network")
        api.cache_set_changed.return_value = True
        content = ft.Column()
        calls = []
        with patch("views.stats.stats_shared.log_api_failure"):
            load_stats(page, api, content, calls.append)
        assert calls == [None]

    def test_s_none_with_cache_returns_early_without_second_render(self):
        page = _fake_page()
        api = MagicMock(spec=ApiClient)
        api.cache_get.return_value = {"count": 3}
        api.stats.side_effect = ConnectionError("network")
        content = ft.Column()
        calls = []
        with patch("views.stats.stats_shared.log_api_failure"):
            load_stats(page, api, content, calls.append)
        assert len(calls) == 1
        assert calls[0] == {"count": 3}

    def test_unchanged_cache_skips_second_render(self):
        page = _fake_page()
        api = MagicMock(spec=ApiClient)
        api.cache_get.return_value = {"count": 3}
        api.stats.return_value = {"count": 3}
        api.cache_set_changed.return_value = False
        content = ft.Column()
        calls = []
        load_stats(page, api, content, calls.append)
        assert len(calls) == 1
