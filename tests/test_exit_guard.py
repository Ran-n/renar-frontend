#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:43:33.478457
Revised: 2026/11/25 09:43:59.754955

Tests for exit_guard.py: the second Back that closes the app on Android.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import flet as ft
import pytest

import exit_guard
from exit_guard import ExitGuard


def _page(*, platform=ft.PagePlatform.ANDROID, web=False, views=1):
    return SimpleNamespace(
        web=web,
        platform=platform,
        views=[ft.View(route=f"/{i}") for i in range(views)],
        show_dialog=MagicMock(),
        _renar_lang="en",
    )


@pytest.fixture
def clock(monkeypatch):
    now = SimpleNamespace(value=100.0)
    monkeypatch.setattr(exit_guard, "time", SimpleNamespace(monotonic=lambda: now.value))
    return now


def _press(page):
    view = SimpleNamespace(confirm_pop=AsyncMock())
    asyncio.run(page.views[0].on_confirm_pop(SimpleNamespace(control=view)))
    return view.confirm_pop.await_args.args[0]


def test_only_the_first_view_asks():
    page = _page(views=2)
    ExitGuard(page).protect()
    assert page.views[0].can_pop is False
    assert page.views[1].can_pop is True
    assert page.views[1].on_confirm_pop is None


@pytest.mark.parametrize(
    "page",
    [
        _page(platform=ft.PagePlatform.WINDOWS),
        _page(platform=ft.PagePlatform.IOS),
        _page(web=True),  # a phone's browser reports ANDROID too
    ],
)
def test_only_the_android_app_asks(page):
    ExitGuard(page).protect()
    assert page.views[0].can_pop is True


def test_an_empty_stack_is_left_alone():
    page = _page(views=0)
    ExitGuard(page).protect()
    assert page.views == []


@pytest.mark.regression
def test_the_first_press_stays_and_the_second_leaves(clock):
    page = _page()
    ExitGuard(page).protect()
    assert _press(page) is False
    page.show_dialog.assert_called_once()
    assert page.show_dialog.call_args.args[0].content.value == "Press back again to exit"
    clock.value += 1.5
    assert _press(page) is True
    page.show_dialog.assert_called_once()


def test_a_late_second_press_asks_again(clock):
    page = _page()
    ExitGuard(page).protect()
    assert _press(page) is False
    clock.value += 2.1
    assert _press(page) is False
    assert page.show_dialog.call_count == 2


def test_leaving_starts_over(clock):
    page = _page()
    ExitGuard(page).protect()
    assert [_press(page), _press(page), _press(page)] == [False, True, False]
