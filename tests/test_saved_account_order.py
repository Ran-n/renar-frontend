#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 02:23:13.738454
Revised: 2026/12/16 01:27:35.938648

The kept account answer (`views/auth/saved_account.py`): a write and a sign-out's removal run one at a time, and a
write scheduled before a sign-out is never kept after it. A sign-out counts on its own page only.
"""

import asyncio

import flet_secure_storage as fss
import pytest

from session_keys import ACCOUNT_KEY
from views.auth import saved_account
from views.auth.saved_account import forget_saved_account, keep_for_offline

pytestmark = pytest.mark.regression

ACCOUNT = {"id": 7, "language": "en", "email": "a@example.test"}
TOKEN = "sign-in token"


class FakeStore:
    """The one secure store every call reaches. `hold_set`, when set, keeps a write open until the test releases it."""

    def __init__(self):
        self.data: dict[str, str] = {}
        self.calls: list[str] = []
        self.hold_set: asyncio.Event | None = None

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value):
        self.calls.append("set")
        if self.hold_set is not None:
            await self.hold_set.wait()
        self.data[key] = value

    async def remove(self, key):
        self.calls.append("remove")
        self.data.pop(key, None)


class FakePage:
    """`run_task` as Flet offers it: the coroutine starts as a task on the running loop."""

    def __init__(self):
        self.tasks: list[asyncio.Future] = []

    def run_task(self, handler, *args, **kwargs):
        self.tasks.append(asyncio.ensure_future(handler(*args, **kwargs)))


@pytest.fixture
def store(monkeypatch):
    fake = FakeStore()
    monkeypatch.setattr(fss, "SecureStorage", lambda: fake)
    monkeypatch.setattr(saved_account, "_saved_lock", asyncio.Lock())  # a fresh lock for each test's own loop
    return fake


async def _settle(*pages: FakePage) -> None:
    for page in pages:
        await asyncio.gather(*page.tasks)


def test_a_sign_out_waits_for_a_write_already_in_progress(store):
    async def scenario():
        page = FakePage()
        store.hold_set = asyncio.Event()
        keep_for_offline(page, TOKEN, ACCOUNT)
        await asyncio.sleep(0)
        await asyncio.sleep(0)  # the write is now inside its slow set
        forget_saved_account(page)
        await asyncio.sleep(0)
        store.hold_set.set()
        await _settle(page)

    asyncio.run(scenario())
    assert ACCOUNT_KEY not in store.data  # the removal ran after the write, so nothing is kept


def test_a_write_scheduled_before_a_sign_out_is_skipped_even_when_it_starts_after_the_removal(store):
    async def scenario():
        page = FakePage()
        await saved_account._saved_lock.acquire()  # the write and the removal queue behind this
        keep_for_offline(page, TOKEN, ACCOUNT)
        forget_saved_account(page)
        saved_account._saved_lock.release()
        await _settle(page)

    asyncio.run(scenario())
    assert "set" not in store.calls
    assert ACCOUNT_KEY not in store.data


def test_a_write_after_a_sign_out_lands_for_the_new_sign_in(store):
    async def scenario():
        page = FakePage()
        forget_saved_account(page)
        keep_for_offline(page, TOKEN, ACCOUNT)
        await _settle(page)

    asyncio.run(scenario())
    assert store.calls == ["remove", "set"]
    assert ACCOUNT_KEY in store.data


def test_a_sign_out_on_one_page_does_not_skip_a_write_on_another(store):
    async def scenario():
        signed_out, other = FakePage(), FakePage()
        forget_saved_account(signed_out)
        keep_for_offline(other, TOKEN, ACCOUNT)
        await _settle(signed_out, other)

    asyncio.run(scenario())
    assert ACCOUNT_KEY in store.data


@pytest.mark.parametrize(("failures", "removed", "level"), [(1, True, "WARNING"), (2, False, "ERROR")])
def test_a_failed_removal_is_tried_once_more_and_an_error_if_both_fail(store, caplog, failures, removed, level):
    store.data[ACCOUNT_KEY] = "kept"
    real_remove = store.remove
    left = {"failures": failures}

    async def flaky_remove(key):
        if left["failures"]:
            left["failures"] -= 1
            raise OSError("keystore busy")
        await real_remove(key)

    store.remove = flaky_remove
    asyncio.run(saved_account.remove_saved_account())
    assert (ACCOUNT_KEY not in store.data) is removed
    assert any(r.levelname == level and "could not remove the saved account" in r.getMessage() for r in caplog.records)
