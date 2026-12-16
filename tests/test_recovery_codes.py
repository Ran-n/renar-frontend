#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 00:00:00.000000
Revised: 2026/12/14 17:52:59.031970

Tests for views/auth/recovery_codes.py: "I saved them" is the only way on, so it runs its callback once, and a
coroutine callback is awaited before the tap returns.
"""

import asyncio

import pytest
from tests_support_authenticator import FakePage, button

from views.auth.recovery_codes import recovery_codes

CODES = ["aaaa-1111", "bbbb-2222"]


def test_i_saved_them_runs_its_callback_once():
    saved = []
    column = recovery_codes(FakePage(), CODES, lambda e=None: saved.append(e))
    tap = button(column, "I saved them")
    asyncio.run(tap.on_click(None))
    asyncio.run(tap.on_click(None))
    assert saved == [None]


def test_a_coroutine_callback_is_awaited():
    done = []

    async def on_saved(e=None):
        await asyncio.sleep(0)
        done.append(True)

    column = recovery_codes(FakePage(), CODES, on_saved)
    asyncio.run(button(column, "I saved them").on_click(None))
    assert done == [True]


def test_a_way_on_that_fails_gives_the_button_back():
    calls = []

    def on_saved(e=None):
        calls.append(e)
        return False  # the way on failed: the callback has shown why, and the codes stay on screen

    tap = button(recovery_codes(FakePage(), CODES, on_saved), "I saved them")
    asyncio.run(tap.on_click(None))
    assert tap.disabled is False
    asyncio.run(tap.on_click(None))
    assert len(calls) == 2


def test_a_coroutine_way_on_that_fails_gives_the_button_back():
    async def on_saved(e=None):
        return False

    tap = button(recovery_codes(FakePage(), CODES, on_saved), "I saved them")
    asyncio.run(tap.on_click(None))
    assert tap.disabled is False


def test_a_way_on_that_succeeds_keeps_the_button_off():
    tap = button(recovery_codes(FakePage(), CODES, lambda e=None: None), "I saved them")
    asyncio.run(tap.on_click(None))
    assert tap.disabled is True


def test_a_way_on_that_raises_gives_the_button_back_and_the_error_goes_on():
    def on_saved(e=None):
        raise RuntimeError("the codes could not be kept")

    tap = button(recovery_codes(FakePage(), CODES, on_saved), "I saved them")
    with pytest.raises(RuntimeError):
        asyncio.run(tap.on_click(None))
    assert tap.disabled is False
