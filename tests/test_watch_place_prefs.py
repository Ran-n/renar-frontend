#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/01 10:49:16.371706
Revised: 2026/12/01 11:00:37.697418

Unit tests for views/title/watch_place_prefs.py (item 53): the streaming
services used before, most recent first, per account, capped, and an
unreadable or unwritable preference (logged, never raised).
"""

import asyncio
import logging

import pytest

from views.title import watch_place_prefs as module
from views.title.watch_place_prefs import MAX_REMEMBERED, load_remembered, parse_remembered, remember


class _MemoryPrefs:
    store: dict = {}
    fail_get = False
    fail_set = False

    async def get(self, key):
        if self.fail_get:
            raise OSError("storage gone")
        return self.store.get(key)

    async def set(self, key, value):
        if self.fail_set:
            raise OSError("storage full")
        self.store[key] = value


@pytest.fixture(autouse=True)
def prefs(monkeypatch):
    _MemoryPrefs.store = {}
    _MemoryPrefs.fail_get = _MemoryPrefs.fail_set = False
    monkeypatch.setattr(module.ft, "SharedPreferences", _MemoryPrefs)
    return _MemoryPrefs


class _Api:
    def __init__(self, user_id):
        self.user_id = user_id


def test_nothing_remembered_at_first():
    assert asyncio.run(load_remembered(_Api(7))) == []


def test_the_last_service_used_comes_first_once(prefs):
    api = _Api(7)
    for provider_id in (8, 337, 8):
        asyncio.run(remember(api, provider_id))
    assert asyncio.run(load_remembered(api)) == [8, 337]
    assert prefs.store == {"renar.watch_places.7": "[8, 337]"}


def test_each_account_has_its_own(prefs):
    asyncio.run(remember(_Api(7), 8))
    assert asyncio.run(load_remembered(_Api(8))) == []


def test_only_the_most_recent_are_kept():
    api = _Api(7)
    for provider_id in range(1, MAX_REMEMBERED + 5):
        asyncio.run(remember(api, provider_id))
    remembered = asyncio.run(load_remembered(api))
    assert len(remembered) == MAX_REMEMBERED
    assert remembered[0] == MAX_REMEMBERED + 4


@pytest.mark.parametrize("raw", ["not json", '{"a": 1}', '[true, 3, "x", 9]', None, ""])
def test_an_unreadable_value_gives_what_can_be_read(raw):
    assert parse_remembered(raw) in ([], [3, 9])


def test_an_unreadable_value_is_logged(caplog):
    with caplog.at_level(logging.WARNING, logger=module.__name__):
        assert parse_remembered("not json") == []
    assert "unreadable" in caplog.text


def test_storage_that_fails_to_read_gives_none_and_warns(prefs, caplog):
    prefs.fail_get = True
    with caplog.at_level(logging.WARNING, logger=module.__name__):
        assert asyncio.run(load_remembered(_Api(7))) == []
    assert "could not read" in caplog.text


def test_storage_that_fails_to_write_warns_and_goes_on(prefs, caplog):
    prefs.fail_set = True
    with caplog.at_level(logging.WARNING, logger=module.__name__):
        asyncio.run(remember(_Api(7), 8))
    assert "could not save" in caplog.text
