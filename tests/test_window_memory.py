#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/09 11:30:00.000000
Revised: 2026/12/08 23:53:51.296033

The desktop window remembers its size and position. A saved geometry is applied
only when it is plausible: inside the size bounds, and with its position on the
screen; the first run opens at 480 x 850. Moves and resizes are stored.
"""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import flet as ft
import pytest

from renar_frontend import window_memory as wm
from renar_frontend.window_memory import Geometry, Screen, remember, restore, usable_geometry

SCREEN = Screen(left=0, top=0, width=1920, height=1080)
SAVED = {"width": 600, "height": 900, "left": 100, "top": 80}


def test_no_saved_geometry_opens_at_the_first_run_default():
    assert usable_geometry(None, SCREEN) == Geometry(480, 850)


def test_a_saved_geometry_on_screen_is_restored_in_full():
    assert usable_geometry(SAVED, SCREEN) == Geometry(600, 900, 100, 80)


@pytest.mark.parametrize("saved", [{"width": 200, "height": 900}, {"width": 600, "height": 300}])
def test_a_window_too_small_falls_back_to_the_default_size(saved):
    saved |= {"left": 10, "top": 10}
    assert usable_geometry(saved, SCREEN) == Geometry(480, 850)


def test_a_window_too_large_falls_back_to_the_default_size():
    assert usable_geometry({"width": 50000, "height": 900, "left": 0, "top": 0}, SCREEN) == Geometry(480, 850)


@pytest.mark.parametrize("left,top", [(-2000, 10), (5000, 10), (10, -2000), (10, 5000)])
def test_a_position_off_the_screen_is_dropped_but_the_size_kept(left, top):
    saved = {"width": 600, "height": 900, "left": left, "top": top}
    assert usable_geometry(saved, SCREEN) == Geometry(600, 900)


def test_a_window_showing_only_a_sliver_is_off_the_screen():
    saved = {"width": 600, "height": 900, "left": 1900, "top": 10}
    assert usable_geometry(saved, SCREEN) == Geometry(600, 900)


def test_without_a_known_screen_the_position_is_not_restored():
    assert usable_geometry(SAVED, None) == Geometry(600, 900)


@pytest.mark.parametrize("bad", [{"width": "600", "height": 900, "left": 0, "top": 0}, {"width": True, "height": 900}])
def test_a_damaged_saved_value_falls_back_to_the_default(bad):
    assert usable_geometry(bad, SCREEN) == Geometry(480, 850)


def _desktop_page(saved_raw=None):
    store = AsyncMock()
    store.get = AsyncMock(return_value=saved_raw)
    store.set = AsyncMock()
    page = SimpleNamespace(
        web=False,
        platform=ft.PagePlatform.WINDOWS,
        window=SimpleNamespace(width=None, height=None, left=None, top=None),
    )
    return page, store


def test_restore_applies_a_saved_desktop_geometry(monkeypatch):
    page, store = _desktop_page(json.dumps(SAVED))
    monkeypatch.setattr(wm, "virtual_screen", lambda: SCREEN)
    with patch.object(wm.ft, "SharedPreferences", return_value=store):
        asyncio.run(restore(page))
    assert (page.window.width, page.window.height, page.window.left, page.window.top) == (600, 900, 100, 80)


def test_restore_on_a_damaged_store_opens_at_the_default(monkeypatch, caplog):
    page, store = _desktop_page("{not json")
    monkeypatch.setattr(wm, "virtual_screen", lambda: SCREEN)
    with patch.object(wm.ft, "SharedPreferences", return_value=store):
        asyncio.run(restore(page))
    assert (page.window.width, page.window.height) == (480, 850)
    assert page.window.left is None


def test_a_phone_keeps_the_fixed_first_run_size(monkeypatch):
    page, store = _desktop_page(json.dumps(SAVED))
    page.platform = ft.PagePlatform.ANDROID
    with patch.object(wm.ft, "SharedPreferences", return_value=store):
        asyncio.run(restore(page))
    store.get.assert_not_called()
    assert (page.window.width, page.window.height) == (480, 850)


def test_remember_stores_the_current_geometry_as_json():
    page, store = _desktop_page()
    page.window.width, page.window.height, page.window.left, page.window.top = 640, 900, 50, 60
    with patch.object(wm.ft, "SharedPreferences", return_value=store):
        asyncio.run(remember(page))
    store.set.assert_awaited_once_with(wm.PREFS_KEY, json.dumps({"width": 640, "height": 900, "left": 50, "top": 60}))


def test_remember_skips_a_window_whose_position_is_not_known_yet():
    page, store = _desktop_page()
    page.window.width, page.window.height = 640, 900
    with patch.object(wm.ft, "SharedPreferences", return_value=store):
        asyncio.run(remember(page))
    store.set.assert_not_called()


def test_a_failed_save_is_logged_not_raised(caplog):
    page, store = _desktop_page()
    page.window.width, page.window.height, page.window.left, page.window.top = 640, 900, 50, 60
    store.set = AsyncMock(side_effect=OSError("disk full"))
    with patch.object(wm.ft, "SharedPreferences", return_value=store):
        asyncio.run(remember(page))
    assert "could not save the window geometry" in caplog.text
