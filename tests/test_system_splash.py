#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 07:47:06.724913
Revised: 2026/12/22 15:14:04.664180

Tests for branding/system_splash.py (TODO 60): the Android system splash follows the chosen theme. The style each
built-in and custom theme takes, the resources the styles are generated into (kept in step with THEMES), the call
sites in branding/themes.py, the no-op off Android, and the agreement between the Python, Dart and Kotlin sides of
the flet_splash_theme extension and the fixed colours of pyproject.toml.
"""

import asyncio
import logging
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest

from branding.system_splash import (
    FOLLOW_OS_STYLE,
    builtin_palette,
    builtin_style_name,
    color_distance,
    custom_style_name,
    is_android,
    nearest_builtin,
    oklab,
    show_splash_style,
)
from branding.themes import (
    DEFAULT_THEME,
    SPLASH_BG_DARK,
    SPLASH_BG_LIGHT,
    THEMES,
    Session,
    load_saved_theme,
    match_signed_out_theme,
    show_custom_theme,
    show_theme,
)


class FakePage(SimpleNamespace):
    """Hashable SimpleNamespace so branding's WeakKeyDictionary can hold it; run_task records the tasks."""

    __hash__ = object.__hash__


def _page(platform=ft.PagePlatform.ANDROID, web=False) -> FakePage:
    page = FakePage(platform=platform, web=web, tasks=[])
    page.run_task = lambda handler, *args: page.tasks.append((handler, args))
    page.window = MagicMock()
    page.window.parent = None
    page._renar_theme = DEFAULT_THEME
    page._renar_custom_theme = None
    return page


def _run_tasks(page: FakePage) -> None:
    for handler, args in page.tasks:
        asyncio.run(handler(*args))


def _extension_answering(answer) -> SimpleNamespace:
    """A stand-in for the flet_splash_theme module whose SplashTheme.set_style gives `answer` (or raises it)."""
    if isinstance(answer, Exception):
        service = SimpleNamespace(set_style=AsyncMock(side_effect=answer))
    else:
        service = SimpleNamespace(set_style=AsyncMock(return_value=answer))
    return SimpleNamespace(SplashTheme=lambda: service, service=service)


# ---------- the mapping ----------


class TestBuiltinStyles:
    def test_every_builtin_has_a_style_of_its_own(self):
        names = [builtin_style_name(key) for key in THEMES]
        assert len(set(names)) == len(THEMES)
        assert all(name.startswith("renar_splash_") for name in names)

    @pytest.mark.parametrize(
        ("key", "expected"),
        [
            ("gruvbox", ("#282828", False)),
            ("gruvbox_hard", ("#1d2021", False)),
            ("gruvbox_light", ("#fbf1c7", True)),
            ("midnight", (SPLASH_BG_DARK, False)),
            ("light", (SPLASH_BG_LIGHT, True)),
        ],
    )
    def test_builtin_backgrounds_are_the_painted_ones(self, key, expected):
        assert builtin_palette()[key] == expected

    @pytest.mark.parametrize("key", list(THEMES))
    def test_a_builtin_is_nearest_to_a_builtin_of_its_own_colour(self, key):
        palette = builtin_palette()
        background, light = palette[key]
        nearest = nearest_builtin(background, light, palette)
        assert palette[nearest][0] == background


class TestNearestRule:
    def test_custom_light_theme_takes_the_nearest_light_builtin(self):
        assert custom_style_name({"mode": "light", "seed_color": "#3366ff"}) == builtin_style_name("light")

    def test_custom_dark_theme_takes_the_nearest_dark_builtin(self):
        assert custom_style_name({"mode": "dark", "seed_color": "#3366ff"}) == builtin_style_name("midnight")

    def test_the_nearest_is_found_by_colour_not_by_name(self):
        palette = builtin_palette()
        assert nearest_builtin("#fbf1c6", True, palette) == "gruvbox_light"
        assert nearest_builtin("#2a2a2a", False, palette) == "gruvbox"

    def test_a_colour_never_takes_a_builtin_of_the_other_brightness(self):
        palette = builtin_palette()
        assert palette[nearest_builtin("#fffbfe", False, palette)][1] is False
        assert palette[nearest_builtin("#101010", True, palette)][1] is True

    def test_a_tie_goes_to_the_built_in_listed_first(self):
        palette = {"first": ("#101010", False), "second": ("#101010", False)}
        assert nearest_builtin("#202020", False, palette) == "first"

    def test_no_builtin_of_the_kind_is_an_error(self):
        with pytest.raises(ValueError, match="no built-in theme is dark"):
            nearest_builtin("#101010", False, {"only": ("#fffbfe", True)})


class TestPerceptualDistance:
    def test_black_and_white_are_one_lightness_step_apart(self):
        assert oklab("#ffffff")[0] == pytest.approx(1.0, abs=1e-3)
        assert oklab("#000000")[0] == pytest.approx(0.0, abs=1e-6)
        assert color_distance("#000000", "#ffffff") == pytest.approx(1.0, abs=1e-3)

    def test_distance_is_zero_for_the_same_colour_and_symmetric(self):
        assert color_distance("#123456", "#123456") == 0
        assert color_distance("#123456", "#abcdef") == pytest.approx(color_distance("#abcdef", "#123456"))


# ---------- the call sites in branding/themes.py ----------


class TestCallSites:
    def test_show_theme_names_the_chosen_builtin_style(self):
        page = _page()
        with (
            patch("branding.system_splash.show_splash_style") as show,
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            show_theme(page, "nord")
        show.assert_called_once_with(page, "renar_splash_nord")

    def test_a_screen_that_follows_the_os_names_the_follow_os_style(self):
        """Signed out with no theme chosen: Android picks light or dark itself, never the last run's look."""
        page = _page()
        page._renar_follows_os = True
        with (
            patch("branding.system_splash.show_splash_style") as show,
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            show_theme(page, "gruvbox_light")
        show.assert_called_once_with(page, FOLLOW_OS_STYLE)

    def test_starting_to_follow_the_os_on_the_same_theme_switches_to_the_follow_os_style(self):
        """Signing out on Gruvbox (dark OS) keeps the theme, but the splash must now follow the OS."""
        page = _page()
        page.platform_brightness = ft.Brightness.DARK
        with (
            patch("branding.themes.theme_was_chosen", return_value=False),
            patch("branding.boot_look.remember_boot_look"),
            patch("branding.system_splash.show_splash_style") as show,
            patch("branding.themes.cache_splash_colors"),
        ):
            assert match_signed_out_theme(page, Session.SIGNED_OUT) is False
        show.assert_called_once_with(page, FOLLOW_OS_STYLE)

    def test_show_custom_theme_names_the_nearest_style(self):
        page = _page()
        spec = {"seed_color": "#ff0000", "mode": "dark", "accents": {}}
        with (
            patch("branding.system_splash.show_splash_style") as show,
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            show_custom_theme(page, spec)
        show.assert_called_once_with(page, "renar_splash_midnight")

    def test_start_sets_the_saved_theme_style(self):
        page = _page()
        prefs = AsyncMock()
        prefs.get = AsyncMock(side_effect=lambda key: "dracula" if "custom" not in key else None)
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.system_splash.show_splash_style") as show,
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            asyncio.run(load_saved_theme(page))
        show.assert_called_once_with(page, "renar_splash_dracula")

    def test_start_with_a_saved_custom_theme_sets_its_nearest_style(self):
        page = _page()
        spec = {"seed_color": "#ff0000", "mode": "light", "accents": {}}
        prefs = AsyncMock()
        saved = '{"seed_color": "#ff0000", "mode": "light", "accents": {}}'
        prefs.get = AsyncMock(side_effect=lambda key: saved if "custom" in key else None)
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.system_splash.show_splash_style") as show,
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            asyncio.run(load_saved_theme(page))
        assert show.call_args.args[1] == custom_style_name(spec)


# ---------- sending the style ----------


class TestShowSplashStyle:
    @pytest.mark.parametrize(
        "page",
        [
            _page(platform=ft.PagePlatform.WINDOWS),
            _page(platform=ft.PagePlatform.IOS),
            _page(platform=None),
            _page(web=True),
        ],
    )
    def test_nothing_happens_off_android(self, page):
        show_splash_style(page, "renar_splash_nord")
        assert page.tasks == []
        assert not is_android(page)

    def test_the_same_style_is_not_sent_twice(self):
        page = _page()
        for style in ("renar_splash_nord", "renar_splash_nord", "renar_splash_dracula"):
            show_splash_style(page, style)
        assert [args[1:] for _handler, args in page.tasks] == [("renar_splash_nord",), ("renar_splash_dracula",)]

    def test_the_style_reaches_the_extension(self):
        page = _page()
        extension = _extension_answering("applied")
        show_splash_style(page, "renar_splash_nord")
        with patch.dict(sys.modules, {"flet_splash_theme": extension}):
            _run_tasks(page)
        extension.service.set_style.assert_awaited_once_with("renar_splash_nord")

    @pytest.mark.parametrize("answer", ["applied", "unsupported"])
    def test_expected_answers_are_quiet(self, answer, caplog):
        page = _page()
        show_splash_style(page, "renar_splash_nord")
        with (
            patch.dict(sys.modules, {"flet_splash_theme": _extension_answering(answer)}),
            caplog.at_level(logging.WARNING),
        ):
            _run_tasks(page)
        assert not [r for r in caplog.records if r.levelno >= logging.WARNING]

    def test_an_unexpected_answer_is_logged(self, caplog):
        page = _page()
        show_splash_style(page, "renar_splash_nord")
        extension = _extension_answering("missing_plugin")
        with patch.dict(sys.modules, {"flet_splash_theme": extension}), caplog.at_level(logging.WARNING):
            _run_tasks(page)
        assert "missing_plugin" in caplog.text

    def test_an_error_is_logged_not_raised(self, caplog):
        page = _page()
        show_splash_style(page, "renar_splash_nord")
        extension = _extension_answering(RuntimeError("boom"))
        with patch.dict(sys.modules, {"flet_splash_theme": extension}), caplog.at_level(logging.WARNING):
            _run_tasks(page)
        assert "could not set the system splash style" in caplog.text

    def test_a_missing_extension_is_logged_not_raised(self, caplog):
        page = _page()
        show_splash_style(page, "renar_splash_nord")
        with patch.dict(sys.modules, {"flet_splash_theme": None}), caplog.at_level(logging.WARNING):
            _run_tasks(page)
        assert "extension is missing" in caplog.text

    @pytest.mark.parametrize("answer", ["missing_plugin", RuntimeError("boom")])
    def test_a_style_the_system_did_not_take_is_sent_again(self, answer):
        page = _page()
        show_splash_style(page, "renar_splash_nord")
        with patch.dict(sys.modules, {"flet_splash_theme": _extension_answering(answer)}):
            _run_tasks(page)
        show_splash_style(page, "renar_splash_nord")
        assert [args[1:] for _handler, args in page.tasks] == [("renar_splash_nord",), ("renar_splash_nord",)]

    def test_a_style_the_system_took_is_not_sent_again(self):
        page = _page()
        show_splash_style(page, "renar_splash_nord")
        with patch.dict(sys.modules, {"flet_splash_theme": _extension_answering("applied")}):
            _run_tasks(page)
        show_splash_style(page, "renar_splash_nord")
        assert len(page.tasks) == 1
