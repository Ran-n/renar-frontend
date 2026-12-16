#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:37:49.194212
Revised: 2026/12/14 01:37:49.194212
"""

import asyncio
import logging
from unittest.mock import MagicMock

import flet as ft
import pytest

from api_client import ApiClient
from views.library.page_size import load_page_size
from views.stats.diary_view import _parse_day

_LOGGERS = ("views.library.page_size", "views.stats.diary_view")


@pytest.fixture
def prefs(monkeypatch):
    store: dict = {}

    class _Prefs:
        async def get(self, key):
            return store.get(key)

    monkeypatch.setattr(ft, "SharedPreferences", _Prefs)
    return store


def _api() -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.user_id = 7
    return api


def _warnings(caplog) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.levelno == logging.WARNING and r.name in _LOGGERS]


class TestSavedPageSizeLogging:
    def test_nothing_saved_logs_nothing(self, prefs, caplog):
        with caplog.at_level(logging.WARNING):
            assert asyncio.run(load_page_size(_api())) is None
        assert _warnings(caplog) == []

    def test_an_empty_saved_value_logs_nothing(self, prefs, caplog):
        prefs["renar.library.page_size.7"] = ""
        with caplog.at_level(logging.WARNING):
            assert asyncio.run(load_page_size(_api())) is None
        assert _warnings(caplog) == []

    @pytest.mark.parametrize("raw", ["many", "45", "100000"])
    def test_a_corrupt_saved_size_is_logged_and_the_default_used(self, prefs, caplog, raw):
        prefs["renar.library.page_size.7"] = raw
        with caplog.at_level(logging.WARNING):
            assert asyncio.run(load_page_size(_api())) is None
        warnings = _warnings(caplog)
        assert len(warnings) == 1
        assert "page size" in warnings[0].getMessage()


class TestSavedDiaryDayLogging:
    @pytest.mark.parametrize("raw", [None, ""])
    def test_no_saved_day_logs_nothing(self, raw, caplog):
        with caplog.at_level(logging.WARNING):
            assert _parse_day(raw) is None
        assert _warnings(caplog) == []

    def test_a_corrupt_saved_day_is_logged_and_ignored(self, caplog):
        with caplog.at_level(logging.WARNING):
            assert _parse_day("2026-13-45") is None
        assert len(_warnings(caplog)) == 1

    def test_a_valid_saved_day_is_read_and_logs_nothing(self, caplog):
        with caplog.at_level(logging.WARNING):
            assert _parse_day("2026-01-02").isoformat() == "2026-01-02"
        assert _warnings(caplog) == []
