#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 17:46:37.150493
Revised: 2026/12/09 00:02:18.707319

views/profile/about_rows.py: the Breren logo in the brightness of the active theme,
the author's contact links and the license title.
"""

import base64
import logging
from types import SimpleNamespace
from unittest.mock import patch

import flet as ft
import pytest

from branding import sync_logo_theme
from views.profile import about_rows

ASSETS = about_rows._ASSETS


def _page(mode: ft.ThemeMode, platform=ft.Brightness.DARK) -> SimpleNamespace:
    return SimpleNamespace(theme_mode=mode, platform_brightness=platform)


def _logo_bytes(control: ft.Image) -> bytes:
    return base64.b64decode(control.src)


@pytest.fixture(autouse=True)
def _fresh_logo_cache():
    """The logo copies are read once per run (views are built on the UI loop);
    each test starts and ends with nothing cached, so a test's own asset folder
    or failing read is really read."""
    about_rows._svg_data.cache_clear()
    yield
    about_rows._svg_data.cache_clear()


class TestBrerenLogo:
    def test_a_light_theme_gets_the_light_copy(self):
        logo = about_rows.breren_logo(_page(ft.ThemeMode.LIGHT))
        assert _logo_bytes(logo) == (ASSETS / "breren-logo-light.svg").read_bytes()

    def test_a_dark_theme_gets_the_dark_copy(self):
        logo = about_rows.breren_logo(_page(ft.ThemeMode.DARK))
        assert _logo_bytes(logo) == (ASSETS / "breren-logo-dark.svg").read_bytes()

    def test_a_system_theme_follows_the_platform_brightness(self):
        light = about_rows.breren_logo(_page(ft.ThemeMode.SYSTEM, ft.Brightness.LIGHT))
        dark = about_rows.breren_logo(_page(ft.ThemeMode.SYSTEM, ft.Brightness.DARK))
        assert _logo_bytes(light) == (ASSETS / "breren-logo-light.svg").read_bytes()
        assert _logo_bytes(dark) == (ASSETS / "breren-logo-dark.svg").read_bytes()

    def test_the_logo_is_forty_pixels(self):
        logo = about_rows.breren_logo(_page(ft.ThemeMode.DARK))
        assert (logo.width, logo.height) == (40, 40)

    def test_a_missing_logo_is_logged_and_shows_a_placeholder(self, tmp_path, monkeypatch, caplog):
        monkeypatch.setattr(about_rows, "_ASSETS", tmp_path)
        with caplog.at_level(logging.ERROR, logger="views.profile.about_rows"):
            logo = about_rows.breren_logo(_page(ft.ThemeMode.DARK))
        assert isinstance(logo, ft.Icon)
        assert any("breren-logo-dark.svg" in record.getMessage() for record in caplog.records)


class TestLinks:
    def test_the_author_mail_link(self):
        assert about_rows.author_mailto() == "mailto:ran.hash@proton.me"

    def test_the_problem_mail_link_names_the_version(self):
        assert about_rows.problem_mailto("0.26.0") == "mailto:ran.hash@proton.me?subject=Renar%200.26.0%20problem"


class TestLicenseTitle:
    def test_the_title_is_the_license_name_and_version(self):
        about_rows.app_license_name.cache_clear()
        assert about_rows.license_title(lambda text: text) == "PayBack License (PBL) v2.0"

    def test_an_unreadable_license_falls_back_to_the_plain_word_and_is_logged(self, caplog):
        with (
            patch.object(about_rows, "app_license_name", side_effect=OSError("gone")),
            caplog.at_level(logging.ERROR, logger="views.profile.about_rows"),
        ):
            title = about_rows.license_title(lambda text: f"<{text}>")
        assert title == "<License>"
        assert any("license can't be read" in record.getMessage() for record in caplog.records)

    @pytest.mark.parametrize("error", [ValueError("bad"), KeyError("app"), TypeError("x")])
    def test_a_malformed_stamp_falls_back_too(self, error):
        with patch.object(about_rows, "app_license_name", side_effect=error):
            assert about_rows.license_title(lambda text: text) == "License"


class _Page:
    """A page that, unlike SimpleNamespace, can be weakly referenced, as the branding registry needs."""

    def __init__(self, mode: ft.ThemeMode) -> None:
        self.theme_mode = mode
        self.platform_brightness = ft.Brightness.DARK


class TestFollowsTheThemeChange:
    def test_a_theme_change_repoints_the_mark_to_the_new_copy(self):
        page = _Page(ft.ThemeMode.DARK)
        logo = about_rows.breren_logo(page)
        page.theme_mode = ft.ThemeMode.LIGHT
        sync_logo_theme(page)
        assert _logo_bytes(logo) == (ASSETS / "breren-logo-light.svg").read_bytes()

    def test_the_mark_switches_back_on_a_return_to_a_dark_theme(self):
        page = _Page(ft.ThemeMode.LIGHT)
        logo = about_rows.breren_logo(page)
        page.theme_mode = ft.ThemeMode.DARK
        sync_logo_theme(page)
        assert _logo_bytes(logo) == (ASSETS / "breren-logo-dark.svg").read_bytes()

    def test_a_missing_copy_at_a_theme_change_leaves_the_mark_as_it_was(self, tmp_path, monkeypatch):
        page = _Page(ft.ThemeMode.DARK)
        logo = about_rows.breren_logo(page)
        before = logo.src
        monkeypatch.setattr(about_rows, "_ASSETS", tmp_path)
        page.theme_mode = ft.ThemeMode.LIGHT
        sync_logo_theme(page)
        assert logo.src == before
