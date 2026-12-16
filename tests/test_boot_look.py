#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/02 22:47:34.963177
Revised: 2026/12/10 08:57:28.868764

Tests for branding/boot_look.py: the app records whether its first screen follows the OS, for the phone's boot screen
to paint the same look before Python runs (0.27.2 painted the dark default before a light sign-in screen), and the
signed-out looks the launcher stamps into the boot screen's Dart.
"""

import asyncio
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import flet as ft
import pytest

from branding.boot_look import BOOT_FOLLOWS_OS_KEY, has_boot_screen, remember_boot_look, signed_out_boot_looks
from branding.themes import (
    DEFAULT_THEME,
    SIGNED_OUT_LIGHT_THEME,
    THEMES,
    Session,
    match_signed_out_theme,
)


class FakePage(SimpleNamespace):
    """Hashable SimpleNamespace so branding's WeakKeyDictionary can hold it."""

    __hash__ = object.__hash__


# Size reason: over the limits until BACKLOG B63 splits it.
def _page(platform=ft.PagePlatform.ANDROID, web=False, brightness=ft.Brightness.LIGHT, chosen=False) -> FakePage:
    page = FakePage(platform=platform, web=web, platform_brightness=brightness, _renar_theme_chosen=chosen)
    page.tasks = []
    page.run_task = page.tasks.append
    page._renar_theme = DEFAULT_THEME
    page._renar_custom_theme = None
    return page


def _saved(page: FakePage) -> list:
    """Run the writes `page` was handed and return what they set."""
    prefs = AsyncMock()
    with patch("flet.SharedPreferences", return_value=prefs):
        for task in page.tasks:
            asyncio.run(task())
    return [call.args for call in prefs.set.call_args_list]


class TestHasBootScreen:
    @pytest.mark.parametrize("platform", [ft.PagePlatform.ANDROID, ft.PagePlatform.IOS])
    def test_the_phone_apps_have_it(self, platform):
        assert has_boot_screen(_page(platform)) is True

    @pytest.mark.parametrize("platform", [ft.PagePlatform.WINDOWS, ft.PagePlatform.LINUX, ft.PagePlatform.MACOS])
    def test_the_desktop_apps_do_not(self, platform):
        assert has_boot_screen(_page(platform)) is False

    def test_a_phones_browser_does_not(self):
        assert has_boot_screen(_page(ft.PagePlatform.ANDROID, web=True)) is False


class TestRememberBootLook:
    def test_records_that_the_first_screen_follows_the_os(self):
        page = _page()
        remember_boot_look(page, True)
        assert _saved(page) == [(BOOT_FOLLOWS_OS_KEY, True)]

    def test_records_the_default_once_signed_in(self):
        page = _page()
        remember_boot_look(page, False)
        assert _saved(page) == [(BOOT_FOLLOWS_OS_KEY, False)]

    def test_writes_only_when_the_look_changes(self):
        page = _page()
        for follows in (True, True, False, False, True):
            remember_boot_look(page, follows)
        assert _saved(page) == [(BOOT_FOLLOWS_OS_KEY, v) for v in (True, False, True)]

    def test_writes_nothing_where_there_is_no_boot_screen(self):
        page = _page(ft.PagePlatform.WINDOWS)
        remember_boot_look(page, True)
        assert page.tasks == []

    def test_a_failed_write_is_logged(self, caplog):
        page = _page()
        remember_boot_look(page, True)
        prefs = AsyncMock()
        prefs.set = AsyncMock(side_effect=RuntimeError("prefs unavailable"))
        with patch("flet.SharedPreferences", return_value=prefs), caplog.at_level(logging.WARNING):
            asyncio.run(page.tasks[0]())
        assert "could not record the boot screen's look" in caplog.text


class TestMatchSignedOutThemeRecordsTheLook:
    def _match(self, page: FakePage, session: Session) -> None:
        with patch("branding.themes.show_theme"):
            match_signed_out_theme(page, session)

    def test_signed_out_follows_the_os(self):
        page = _page()
        self._match(page, Session.SIGNED_OUT)
        assert _saved(page) == [(BOOT_FOLLOWS_OS_KEY, True)]

    def test_the_welcome_tour_follows_the_os(self):
        page = _page()
        self._match(page, Session.ONBOARDING)
        assert _saved(page) == [(BOOT_FOLLOWS_OS_KEY, True)]

    def test_signed_in_gets_the_default(self):
        page = _page()
        self._match(page, Session.SIGNED_IN)
        assert _saved(page) == [(BOOT_FOLLOWS_OS_KEY, False)]

    def test_a_chosen_theme_records_nothing(self):
        # The boot screen reads the chosen theme itself.
        page = _page(chosen=True)
        self._match(page, Session.SIGNED_OUT)
        assert page.tasks == []


class TestSignedOutBootLooks:
    def test_each_brightness_paints_its_gruvbox_background(self):
        looks = signed_out_boot_looks()
        assert looks[True][0] == THEMES[SIGNED_OUT_LIGHT_THEME]["bgcolor"]
        assert looks[False][0] == THEMES[DEFAULT_THEME]["bgcolor"]

    def test_each_brightness_uses_its_gruvbox_accent(self):
        looks = signed_out_boot_looks()
        assert looks[True][1] == THEMES[SIGNED_OUT_LIGHT_THEME]["accents"]["yellow"]
        assert looks[False][1] == THEMES[DEFAULT_THEME]["accents"]["yellow"]

    def test_the_colours_are_hex(self):
        for bg, accent in signed_out_boot_looks().values():
            assert bg.startswith("#") and len(bg) == 7
            assert accent is None or (accent.startswith("#") and len(accent) == 7)
