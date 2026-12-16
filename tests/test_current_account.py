#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 15:03:08.585121
Revised: 2026/12/16 01:27:35.821150

Tests for views/auth/current_account.py: which answer is remembered when
several are under way, and what an answer takes away.
"""

import asyncio
import hashlib
import json
import logging
from types import SimpleNamespace

import pytest
from tests_support_account import Question, answering

from session_keys import ACCOUNT_KEY
from views.auth.confirm_code import CodeTarget, code_sent_at
from views.auth.current_account import (
    correct_address,
    current_account,
    forget_account,
    outdate_answers,
    refresh_account,
    remember_saved,
)
from views.auth.saved_account import read_saved_account

ACCOUNT = {"id": 1, "username": "alice", "email": "alice@example.com", "email_confirmed": True, "pending_email": None}


@pytest.fixture
def page():
    return SimpleNamespace(run_task=lambda fn, *a: None)


OLDER = {**ACCOUNT, "email": "older@example.com"}
NEWER = {**ACCOUNT, "email": "newer@example.com"}


def test_an_older_answer_that_comes_first_does_not_drop_the_newer(page):
    """Regression: an answer was dropped whenever another had come meanwhile."""
    older, newer = Question(page, OLDER), Question(page, NEWER)
    older.answer()
    assert current_account(page) == OLDER
    newer.answer()
    assert current_account(page) == NEWER


def test_an_older_answer_that_comes_last_is_dropped(page):
    older, newer = Question(page, OLDER), Question(page, NEWER)
    newer.answer()
    older.answer()
    assert current_account(page) == NEWER


@pytest.mark.parametrize(
    "meanwhile",
    [
        lambda page: remember_saved(page, NEWER),
        lambda page: correct_address(page, "newer@example.com"),
        outdate_answers,
        forget_account,
    ],
    ids=["saved", "corrected", "signed in", "signed out"],
)
def test_what_was_asked_before_a_change_is_dropped(page, meanwhile):
    refresh_account(page, answering(OLDER, lambda: meanwhile(page)))
    assert current_account(page).get("email") != "older@example.com"


def test_another_account_does_not_end_this_ones_change(page):
    page._account = {**ACCOUNT, "id": 9, "pending_email": "x@example.com"}
    page._persisted_confirm_code = {"sent_at": 1.0, "email": "alice@example.com"}
    refresh_account(page, answering(ACCOUNT))
    assert code_sent_at(page, "alice@example.com") == 1.0


@pytest.mark.parametrize(
    ("answer", "kept"),
    [
        (ACCOUNT, False),
        ({**ACCOUNT, "email_confirmed": False}, False),
        ({**ACCOUNT, "pending_email": "new@example.com", "email_confirmed": False}, True),
        ({"id": 1, "username": "alice", "email": "alice@example.com", "email_confirmed": False}, True),
        ({"id": 1, "username": "alice", "email": "new@example.com", "email_confirmed": True}, False),
        ({**ACCOUNT, "username": "bob", "email": "bob@example.com"}, True),
    ],
    ids=["none", "never confirmed", "waiting", "older server", "older server, done", "another account"],
)
def test_a_second_step_that_ended_elsewhere_is_not_taken_up(page, answer, kept):
    CodeTarget("alice", "alice@example.com", "", second_step=True).stamp(page)
    refresh_account(page, answering(answer))
    assert (page._persisted_confirm_code is not None) is kept


KEPT_ACCOUNT = {**ACCOUNT, "language": "en"}
OLDER_KEPT = {**KEPT_ACCOUNT, "email": "older@example.com"}
TOKEN = "s3cret token"


class _SecureStore:
    """Stands in for flet_secure_storage.SecureStorage: a dict, that can be made to fail."""

    def __init__(self, value=None, *, fail=False):
        self.values = {} if value is None else {ACCOUNT_KEY: value}
        self.fail = fail

    async def get(self, key):
        if self.fail:
            raise RuntimeError("keychain locked")
        return self.values.get(key)

    async def set(self, key, value):
        if self.fail:
            raise RuntimeError("keychain locked")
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
    """A page whose background tasks run at once, so the kept answer is written or removed before a test looks."""
    return SimpleNamespace(run_task=lambda fn, *a: asyncio.run(fn(*a)))


def _kept_text(account: dict, token: str = TOKEN) -> str:
    return json.dumps({"token": hashlib.sha256(token.encode()).hexdigest(), "account": account})


def test_a_refreshed_answer_is_kept_bound_to_its_token_not_the_token(running, store):
    refresh_account(running, answering(KEPT_ACCOUNT, token=TOKEN))
    raw = store.values[ACCOUNT_KEY]
    assert json.loads(raw) == json.loads(_kept_text(KEPT_ACCOUNT))
    assert TOKEN not in raw


def test_a_later_sign_in_overwrites_the_kept_answer(running, store):
    refresh_account(running, answering(KEPT_ACCOUNT, token=TOKEN))
    other = {**KEPT_ACCOUNT, "id": 2, "username": "bob"}
    refresh_account(running, answering(other, token="other token"))
    assert json.loads(store.values[ACCOUNT_KEY])["account"] == other


def test_a_stale_answer_is_not_kept(running, store):
    refresh_account(running, answering(OLDER_KEPT, lambda: forget_account(running), token=TOKEN))
    assert ACCOUNT_KEY not in store.values


def test_sign_out_removes_the_kept_answer(running, store):
    store.values[ACCOUNT_KEY] = _kept_text(KEPT_ACCOUNT)
    forget_account(running)
    assert ACCOUNT_KEY not in store.values


def test_the_kept_answer_is_read_for_the_sign_in_it_belongs_to():
    assert asyncio.run(read_saved_account(_SecureStore(_kept_text(KEPT_ACCOUNT)), TOKEN)) == KEPT_ACCOUNT


def test_a_kept_answer_of_another_sign_in_is_not_read(caplog):
    with caplog.at_level(logging.INFO):
        assert asyncio.run(read_saved_account(_SecureStore(_kept_text(KEPT_ACCOUNT)), "other token")) is None
    assert "belongs to another sign-in" in caplog.text


def test_no_token_reads_nothing():
    assert asyncio.run(read_saved_account(_SecureStore(_kept_text(KEPT_ACCOUNT)), None)) is None


@pytest.mark.parametrize(
    "raw",
    [
        "{not json",
        "[]",
        '"text"',
        json.dumps({"token": "x", "account": {"username": "alice", "language": "en"}}),
        json.dumps({"token": 1, "account": KEPT_ACCOUNT}),
        json.dumps({"account": KEPT_ACCOUNT}),
    ],
    ids=["not json", "a list", "a string", "no id", "token not text", "no token"],
)
def test_a_corrupt_kept_answer_is_ignored_with_a_warning(raw, caplog):
    with caplog.at_level(logging.WARNING):
        assert asyncio.run(read_saved_account(_SecureStore(raw), TOKEN)) is None
    assert "the saved account is unreadable" in caplog.text


def test_unreadable_storage_starts_without_the_kept_answer_and_is_logged(caplog):
    with caplog.at_level(logging.WARNING):
        assert asyncio.run(read_saved_account(_SecureStore(fail=True), TOKEN)) is None
    assert "could not read the saved account" in caplog.text


def test_a_failed_save_is_logged_and_does_not_fail_the_refresh(running, store, caplog):
    store.fail = True
    with caplog.at_level(logging.WARNING):
        refresh_account(running, answering(KEPT_ACCOUNT, token=TOKEN))
    assert "could not save the account" in caplog.text


def test_the_kept_answer_never_reaches_a_log_record(running, store, caplog):
    with caplog.at_level(logging.DEBUG):
        refresh_account(running, answering(KEPT_ACCOUNT, token=TOKEN))
        asyncio.run(read_saved_account(store, TOKEN))
        forget_account(running)
    for needle in ("alice", "alice@example.com", TOKEN, hashlib.sha256(TOKEN.encode()).hexdigest()):
        assert needle not in caplog.text
