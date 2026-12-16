#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 02:25:00.000000
Revised: 2026/12/16 01:27:35.849409

A save of the account (`remember_saved`) and a corrected address (`correct_address`) are kept on the device like a
refreshed answer, under the sign-in the last refresh named, so an offline start after them shows the saved details.
"""

import asyncio
import hashlib
import json
from types import SimpleNamespace

import pytest
from tests_support_account import answering

from session_keys import ACCOUNT_KEY
from views.auth.current_account import (
    adopt_saved_account,
    correct_address,
    forget_account,
    refresh_account,
    remember_saved,
)
from views.auth.saved_account import read_saved_account

TOKEN = "sign-in token"
KEPT = {"id": 1, "username": "alice", "email": "alice@example.com", "language": "en", "email_confirmed": True}


class _SecureStore:
    def __init__(self):
        self.values: dict[str, str] = {}

    async def get(self, key):
        return self.values.get(key)

    async def set(self, key, value):
        self.values[key] = value

    async def remove(self, key):
        self.values.pop(key, None)


@pytest.fixture
def store(monkeypatch):
    kept = _SecureStore()
    monkeypatch.setattr("views.auth.saved_account.fss.SecureStorage", lambda: kept)
    return kept


@pytest.fixture
def running(store):
    """Background writes run at once, so the kept answer is there before a test looks."""
    return SimpleNamespace(run_task=lambda fn, *a: asyncio.run(fn(*a)))


def _kept_account(store) -> dict:
    return json.loads(store.values[ACCOUNT_KEY])["account"]


def test_a_saved_account_is_kept_under_the_sign_in_that_refreshed_it(running, store):
    refresh_account(running, answering(KEPT, token=TOKEN))
    saved = {**KEPT, "email": "new@example.com"}
    remember_saved(running, saved)
    assert _kept_account(store) == saved
    assert json.loads(store.values[ACCOUNT_KEY])["token"] == hashlib.sha256(TOKEN.encode()).hexdigest()


def test_an_offline_start_after_a_save_reads_the_saved_account(running, store):
    refresh_account(running, answering(KEPT, token=TOKEN))
    saved = {**KEPT, "email": "new@example.com"}
    remember_saved(running, saved)
    assert asyncio.run(read_saved_account(store, TOKEN)) == saved


def test_a_corrected_address_is_kept_too(running, store):
    refresh_account(running, answering({**KEPT, "email_confirmed": False}, token=TOKEN))
    correct_address(running, "fixed@example.com")
    assert _kept_account(store)["email"] == "fixed@example.com"


def test_a_save_without_a_refresh_in_this_run_keeps_nothing(running, store):
    remember_saved(running, {**KEPT, "email": "new@example.com"})
    assert ACCOUNT_KEY not in store.values


def test_a_save_after_sign_out_keeps_nothing_of_the_old_sign_in(running, store):
    refresh_account(running, answering(KEPT, token=TOKEN))
    forget_account(running)
    assert ACCOUNT_KEY not in store.values
    remember_saved(running, {**KEPT, "email": "new@example.com"})
    assert ACCOUNT_KEY not in store.values


def test_a_save_after_an_offline_start_is_kept_under_the_adopted_sign_in(running, store):
    adopt_saved_account(running, KEPT, TOKEN)
    saved = {**KEPT, "email": "new@example.com"}
    remember_saved(running, saved)
    assert asyncio.run(read_saved_account(store, TOKEN)) == saved
