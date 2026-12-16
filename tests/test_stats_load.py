#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 19:13:15.000000
Revised: 2026/12/14 19:13:13.104727

Tests for load_stats in views/stats/stats_shared.py: the stats screen's fetch, its cache and what a failed load shows.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest

from api_client import ApiClient, ApiError
from views.stats.stats_shared import load_stats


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


class TestAFailingRenderIsNotAHalfPage:
    """Regression: a render that raised midway left a half-filled, then blank, page."""

    def test_a_render_that_raises_shows_the_failed_load_line_once(self, caplog):
        page = _fake_page()
        api = MagicMock(spec=ApiClient)
        api.cache_get.return_value = None
        api.stats.return_value = {"count": 5}
        api.cache_set_changed.return_value = True
        content = ft.Column()
        calls = []

        def render(s):
            calls.append(s)
            if s is None:
                content.controls.append(ft.Text("failed"))
                return
            content.controls.append(ft.Text("half"))
            raise KeyError("films_watched")

        with caplog.at_level("ERROR"):
            load_stats(page, api, content, render)
        assert calls == [{"count": 5}, None]
        assert [c.value for c in content.controls] == ["failed"]
        assert caplog.text.count("could not show stats") == 1
