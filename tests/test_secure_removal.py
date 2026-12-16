#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:21:11.937579
Revised: 2026/12/14 18:21:11.937579

Removing the saved sign-in at sign-out: tried twice. One failure is a warning with its traceback, two failures end in
an error that says the token may sign back in; neither is raised, and the sign-out goes on.
"""

import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock

import pytest

from secure_removal import remove_secret
from session_keys import TOKEN_KEY


def _storage(*outcomes) -> MagicMock:
    storage = MagicMock()
    storage.remove = AsyncMock(side_effect=list(outcomes))
    return storage


def test_a_removal_that_works_first_time_is_not_retried(caplog):
    storage = _storage(None)
    with caplog.at_level(logging.WARNING, logger="secure_removal"):
        assert asyncio.run(remove_secret(storage, TOKEN_KEY, "sign-in token")) is True
    storage.remove.assert_awaited_once_with(TOKEN_KEY)
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_a_failure_then_a_success_is_one_warning_and_no_error(caplog):
    storage = _storage(RuntimeError("keychain locked"), None)
    with caplog.at_level(logging.WARNING, logger="secure_removal"):
        assert asyncio.run(remove_secret(storage, TOKEN_KEY, "sign-in token")) is True
    assert storage.remove.await_count == 2
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert warnings[0].exc_info is not None
    assert not [r for r in caplog.records if r.levelno == logging.ERROR]


def test_two_failures_are_a_warning_then_an_error_with_the_traceback_and_nothing_is_raised(caplog):
    storage = _storage(RuntimeError("locked"), RuntimeError("still locked"))
    with caplog.at_level(logging.WARNING, logger="secure_removal"):
        assert asyncio.run(remove_secret(storage, TOKEN_KEY, "sign-in token")) is False
    assert storage.remove.await_count == 2
    levels = [r.levelno for r in caplog.records]
    assert levels == [logging.WARNING, logging.ERROR]
    assert all(r.exc_info is not None for r in caplog.records)
    assert "may sign back in" in caplog.records[-1].getMessage()
    assert "sign-in token" in caplog.records[-1].getMessage()


@pytest.mark.parametrize("error", [OSError("disk"), PermissionError("denied")])
def test_any_error_from_the_store_is_handled_the_same_way(error):
    storage = _storage(error, error)
    assert asyncio.run(remove_secret(storage, TOKEN_KEY, "sign-in token")) is False
