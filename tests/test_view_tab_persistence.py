#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/11/29 16:25:50.967435

The tab and metric choices of Social, Ranking and Appearance colors are
remembered per account: each saves what the user picked, loads it back, and a
failing store is logged rather than breaking the screen.
"""

import asyncio
import logging
from unittest.mock import MagicMock

import pytest

from api_client import ApiClient
from views.profile.appearance_colors_view import load_appearance_tab, save_appearance_tab
from views.social.social_view import load_social_tab, save_social_tab
from views.stats.ranking_view import load_ranking_metric, save_ranking_metric


class _Prefs:
    def __init__(self, store: dict):
        self.store = store

    async def set(self, key, value):
        self.store[key] = value

    async def get(self, key):
        return self.store.get(key)


class _BrokenPrefs:
    async def get(self, key):
        raise RuntimeError("no prefs")

    async def set(self, key, value):
        raise RuntimeError("no prefs")


def _api(user_id: int = 5) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.user_id = user_id
    return api


@pytest.fixture
def store(monkeypatch) -> dict:
    values: dict = {}
    monkeypatch.setattr("flet.SharedPreferences", lambda: _Prefs(values))
    return values


@pytest.mark.parametrize(
    ("save", "load", "value", "key_part"),
    [
        (save_social_tab, load_social_tab, 2, "renar.social.tab"),
        (save_appearance_tab, load_appearance_tab, 1, "renar.appearance.tab"),
        (save_ranking_metric, load_ranking_metric, "watch_time", "renar.ranking.metric"),
    ],
)
class TestRememberedChoice:
    def test_the_choice_is_stored_under_the_account(self, store, save, load, value, key_part):
        asyncio.run(save(_api(user_id=5), value))
        assert store == {f"{key_part}.5": value}

    def test_the_choice_comes_back_for_the_same_account(self, store, save, load, value, key_part):
        asyncio.run(save(_api(user_id=5), value))
        assert asyncio.run(load(_api(user_id=5))) == value

    def test_another_account_sees_no_choice(self, store, save, load, value, key_part):
        asyncio.run(save(_api(user_id=5), value))
        assert asyncio.run(load(_api(user_id=6))) is None

    def test_an_unreadable_store_loads_as_no_choice_and_is_logged(
        self, monkeypatch, caplog, save, load, value, key_part
    ):
        monkeypatch.setattr("flet.SharedPreferences", _BrokenPrefs)
        with caplog.at_level(logging.WARNING):
            assert asyncio.run(load(_api())) is None
        assert caplog.records

    def test_an_unwritable_store_is_logged_not_raised(self, monkeypatch, caplog, save, load, value, key_part):
        monkeypatch.setattr("flet.SharedPreferences", _BrokenPrefs)
        with caplog.at_level(logging.WARNING):
            asyncio.run(save(_api(), value))
        assert caplog.records
