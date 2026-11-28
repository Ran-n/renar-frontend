#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 15:03:08.585121
Revised: 2026/11/25 15:03:08.585121

Tests for views/auth/current_account.py: which answer is remembered when
several are under way, and what an answer takes away.
"""

from types import SimpleNamespace

import pytest
from tests_support_account import Question, answering

from views.auth.confirm_code import CodeTarget, code_sent_at
from views.auth.current_account import (
    correct_address,
    current_account,
    forget_account,
    outdate_answers,
    refresh_account,
    remember_saved,
)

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
