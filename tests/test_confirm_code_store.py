#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:11:12.428790
Revised: 2026/12/14 18:34:28.244387

The stored confirmation code (`views/auth/confirm_code.py`): the address an earlier build left in plain preferences is
removed at start, a used or voided code forgets the stored address even when this run holds no stamp, and a save never
lands after the forget that follows it.
"""

import asyncio
import logging
from types import SimpleNamespace

import flet_secure_storage as fss
import pytest

from views.auth import confirm_code
from views.auth.confirm_code import (
    _EMAIL_KEY,
    _SENT_AT_KEY,
    forget_code,
    forget_stored_code,
    restore_code_sent,
    stamp_code_sent,
)

ADDRESS = "alice@example.test"


class FakePrefs:
    def __init__(self, data: dict | None = None):
        self.data: dict = dict(data or {})
        self.removed: list[str] = []

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value):
        self.data[key] = value

    async def remove(self, key):
        self.removed.append(key)
        self.data.pop(key, None)


class FakeSecure:
    """The one secure store. `hold_set`, when set, keeps a write open until the test releases it."""

    def __init__(self, data: dict | None = None):
        self.data: dict = dict(data or {})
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


async def _settle(page: FakePage) -> None:
    await asyncio.gather(*page.tasks)


@pytest.fixture
def stores(monkeypatch):
    prefs, secure = FakePrefs(), FakeSecure()
    monkeypatch.setattr(confirm_code.ft, "SharedPreferences", lambda: prefs)
    monkeypatch.setattr(fss, "SecureStorage", lambda: secure)
    monkeypatch.setattr(confirm_code, "_stored_lock", asyncio.Lock())  # a fresh lock for each test's own loop
    return SimpleNamespace(prefs=prefs, secure=secure)


def test_a_start_removes_the_address_an_earlier_build_left_in_plain_preferences(stores):
    stores.prefs.data = {_SENT_AT_KEY: 5.0, _EMAIL_KEY: "old-plain@example.test"}
    stores.secure.data = {_EMAIL_KEY: ADDRESS}
    page = SimpleNamespace()
    asyncio.run(restore_code_sent(page))
    assert _EMAIL_KEY not in stores.prefs.data
    assert _EMAIL_KEY in stores.prefs.removed
    assert page._persisted_confirm_code == {"sent_at": 5.0, "email": ADDRESS}


def test_a_start_with_no_stamp_still_removes_the_plain_address(stores):
    stores.prefs.data = {_EMAIL_KEY: "old-plain@example.test"}
    page = SimpleNamespace()
    asyncio.run(restore_code_sent(page))
    assert _EMAIL_KEY not in stores.prefs.data
    assert not hasattr(page, "_persisted_confirm_code")


def test_a_start_takes_up_the_stamp_from_secure_storage(stores):
    stores.prefs.data = {_SENT_AT_KEY: 5.0}
    stores.secure.data = {_EMAIL_KEY: ADDRESS}
    page = SimpleNamespace()
    asyncio.run(restore_code_sent(page))
    assert page._persisted_confirm_code == {"sent_at": 5.0, "email": ADDRESS}


def test_a_failed_plain_removal_is_logged_and_the_stamp_is_still_taken_up(stores, caplog):
    stores.prefs.data = {_SENT_AT_KEY: 5.0, _EMAIL_KEY: "old-plain@example.test"}
    stores.secure.data = {_EMAIL_KEY: ADDRESS}

    async def broken_remove(key):
        raise OSError("preferences busy")

    stores.prefs.remove = broken_remove
    page = SimpleNamespace()
    with caplog.at_level(logging.WARNING):
        asyncio.run(restore_code_sent(page))
    assert page._persisted_confirm_code == {"sent_at": 5.0, "email": ADDRESS}
    assert any("could not remove the address an earlier build kept" in r.getMessage() for r in caplog.records)


def test_the_plain_address_goes_even_when_the_stamp_cannot_be_read(stores):
    stores.prefs.data = {_SENT_AT_KEY: 5.0, _EMAIL_KEY: "old-plain@example.test"}

    async def broken_get(key):
        raise OSError("keystore locked")

    stores.secure.get = broken_get
    page = SimpleNamespace()
    asyncio.run(restore_code_sent(page))
    assert _EMAIL_KEY not in stores.prefs.data
    assert not hasattr(page, "_persisted_confirm_code")


def test_forgetting_a_code_without_a_stamp_still_removes_the_stored_address(stores):
    stores.prefs.data = {_SENT_AT_KEY: 5.0, _EMAIL_KEY: "old-plain@example.test"}
    stores.secure.data = {_EMAIL_KEY: ADDRESS}
    page = FakePage()

    async def scenario():
        forget_code(page)
        await _settle(page)

    asyncio.run(scenario())
    assert _EMAIL_KEY not in stores.secure.data
    assert _SENT_AT_KEY not in stores.prefs.data


def test_a_save_landing_after_a_forget_does_not_write_the_address_back(stores):
    async def scenario():
        page = FakePage()
        await confirm_code._stored_lock.acquire()  # the save and the removal queue behind this
        stamp_code_sent(page, ADDRESS)
        forget_stored_code(page)
        confirm_code._stored_lock.release()
        await _settle(page)

    asyncio.run(scenario())
    assert _EMAIL_KEY not in stores.secure.data
    assert "set" not in stores.secure.calls


def test_a_forget_waits_for_a_save_already_in_progress(stores):
    async def scenario():
        page = FakePage()
        stores.secure.hold_set = asyncio.Event()
        stamp_code_sent(page, ADDRESS)
        await asyncio.sleep(0)
        await asyncio.sleep(0)  # the save is now inside its slow write
        forget_stored_code(page)
        await asyncio.sleep(0)
        stores.secure.hold_set.set()
        await _settle(page)

    asyncio.run(scenario())
    assert stores.secure.calls == ["set", "remove"]
    assert _EMAIL_KEY not in stores.secure.data


def test_a_code_stamped_after_a_forget_is_saved_for_the_new_sign_in(stores):
    async def scenario():
        page = FakePage()
        forget_stored_code(page)
        stamp_code_sent(page, ADDRESS)
        await _settle(page)

    asyncio.run(scenario())
    assert stores.secure.data.get(_EMAIL_KEY) == ADDRESS
