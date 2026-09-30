#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/30 17:58:03.050976
Revised: 2026/09/30 09:38:46.381388

Tests for branding/themes.py's color helpers: _shift's hex blending and
surface_colors' theme-driven (bgcolor, text_color) pair, used by the
confirm-email banner and generic notifier (see views/ui.py) since SnackBar
doesn't reliably inherit this app's custom ColorScheme roles.
Async theme-application functions (apply_theme, apply_custom_theme, etc.)
are tested here as well, with ft.SharedPreferences mocked out.
"""

import asyncio
import json
import os
import tempfile
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft

from branding.themes import (
    DEFAULT_THEME,
    THEMES,
    _contrast_on,
    _shift,
    _splash_cache_path,
    accents,
    apply_custom_theme,
    apply_theme,
    build_theme_from_palette,
    cache_splash_colors,
    cached_splash_colors,
    delete_custom_theme,
    format_episode_label,
    get_custom_theme,
    get_theme,
    list_custom_themes,
    load_saved_theme,
    revert_to_last_theme,
    save_custom_theme,
    splash_colors,
    surface_colors,
)


class FakePage(SimpleNamespace):
    """Hashable SimpleNamespace so branding's WeakKeyDictionary can hold it."""

    __hash__ = object.__hash__


def fake_page(theme: str | None = "gruvbox") -> FakePage:
    page = FakePage()
    page._renar_custom_theme = None
    if theme is not None:
        page._renar_theme = theme
    theme_spec = THEMES.get(theme or DEFAULT_THEME, THEMES[DEFAULT_THEME])
    page.theme_mode = theme_spec["mode"]
    page.bgcolor = theme_spec["bgcolor"]
    page.theme = theme_spec["theme"]
    return page


def fake_page_with_window(theme: str = "gruvbox", window_parent=None) -> FakePage:
    page = fake_page(theme)
    page.window = MagicMock()
    page.window.parent = window_parent
    return page


def make_prefs(*, get_return=None, raises=False) -> AsyncMock:
    prefs = AsyncMock()
    if raises:
        prefs.get = AsyncMock(side_effect=Exception("prefs unavailable"))
        prefs.set = AsyncMock(side_effect=Exception("prefs unavailable"))
        prefs.remove = AsyncMock(side_effect=Exception("prefs unavailable"))
    else:
        prefs.get = AsyncMock(return_value=get_return)
        prefs.set = AsyncMock()
        prefs.remove = AsyncMock()
    return prefs


# ---------- _shift ----------


class TestShift:
    def test_zero_amount_is_a_noop(self):
        assert _shift("#112233", "#ffffff", 0) == "#112233"

    def test_full_amount_reaches_target(self):
        assert _shift("#112233", "#ffffff", 1) == "#ffffff"

    def test_partial_amount_blends_each_channel(self):
        assert _shift("#000000", "#ffffff", 0.2) == "#333333"

    def test_strips_leading_hash_on_both_colors(self):
        assert _shift("112233", "ffffff", 0) == "#112233"


# ---------- _contrast_on ----------


class TestContrastOn:
    def test_white_background_returns_black_text(self):
        assert _contrast_on("#ffffff") == "#000000"

    def test_black_background_returns_white_text(self):
        assert _contrast_on("#000000") == "#ffffff"

    def test_just_under_cutoff_stays_white(self):
        grey = round(0.549 * 255)
        assert _contrast_on(f"#{grey:02x}{grey:02x}{grey:02x}") == "#ffffff"

    def test_just_over_cutoff_switches_to_black(self):
        grey = round(0.551 * 255)
        assert _contrast_on(f"#{grey:02x}{grey:02x}{grey:02x}") == "#000000"


# ---------- surface_colors ----------


class TestSurfaceColors:
    def test_uses_theme_color_scheme_when_available(self):
        bg, fg = surface_colors(fake_page("gruvbox"))
        assert bg and fg
        assert bg != fg

    def test_falls_back_to_computed_shift_without_a_color_scheme(self):
        bg, fg = surface_colors(fake_page("nord"))
        assert bg.startswith("#") and len(bg) == 7
        assert fg in ("#000000", "#ffffff")

    def test_light_theme_shifts_toward_black(self):
        bg, fg = surface_colors(fake_page("solarized_light"))
        assert fg == "#000000"

    def test_unknown_theme_falls_back_to_default(self):
        bg, fg = surface_colors(fake_page("does-not-exist"))
        default_bg, default_fg = surface_colors(fake_page("gruvbox"))
        assert (bg, fg) == (default_bg, default_fg)

    def test_custom_theme_dark_computes_shifted_colors(self):
        page = FakePage()
        page._renar_custom_theme = {"seed_color": "#ff0000", "mode": "dark"}
        bg, fg = surface_colors(page)
        assert bg.startswith("#") and len(bg) == 7
        assert fg == "#ffffff"

    def test_custom_theme_light_returns_black_text(self):
        page = FakePage()
        page._renar_custom_theme = {"seed_color": "#ff0000", "mode": "light"}
        bg, fg = surface_colors(page)
        assert fg == "#000000"

    def test_seed_only_theme_uses_shifted_bgcolor(self):
        bg, fg = surface_colors(fake_page("midnight"))
        assert bg.startswith("#") and len(bg) == 7


# ---------- format_episode_label ----------


class TestFormatEpisodeLabel:
    def test_literal_style(self):
        assert format_episode_label("literal", 2, 5, page=None) == "S02E05"

    def test_literal_pads_single_digits(self):
        assert format_episode_label("literal", 1, 1, page=None) == "S01E01"

    def test_unrecognized_style_falls_back_to_times_notation(self):
        assert format_episode_label("nonsense", 3, 7, page=None) == "3×07"

    def test_cross_style_uses_times_notation(self):
        assert format_episode_label("cross", 2, 4, page=None) == "2×04"


# ---------- accents ----------


class TestAccents:
    def test_built_in_theme_returns_theme_accents(self):
        page = FakePage()
        page._renar_theme = "gruvbox"
        page._renar_custom_theme = None
        result = accents(page)
        assert "blue" in result and "yellow" in result

    def test_custom_theme_overrides_matching_keys(self):
        page = FakePage()
        page._renar_custom_theme = {"seed_color": "#ff0000", "mode": "dark", "accents": {"blue": "#0000ff"}}
        result = accents(page)
        assert result["blue"] == "#0000ff"

    def test_custom_theme_falls_back_for_unset_accent_keys(self):
        page = FakePage()
        page._renar_custom_theme = {"seed_color": "#ff0000", "mode": "dark", "accents": {}}
        result = accents(page)
        default = accents(fake_page("gruvbox"))
        assert result["yellow"] == default["yellow"]


# ---------- splash_colors ----------


class TestSplashColors:
    def test_returns_bgcolor_and_yellow_for_dark_theme(self):
        page = fake_page("gruvbox")
        bg, accent = splash_colors(page)
        assert bg == page.bgcolor
        assert accent == THEMES["gruvbox"]["accents"]["yellow"]

    def test_falls_back_to_splash_bg_dark_when_no_bgcolor(self):
        from branding.themes import SPLASH_BG_DARK

        page = fake_page("midnight")
        page.bgcolor = None
        page.theme_mode = ft.ThemeMode.DARK
        bg, _ = splash_colors(page)
        assert bg == SPLASH_BG_DARK

    def test_falls_back_to_splash_bg_light_for_light_theme(self):
        from branding.themes import SPLASH_BG_LIGHT

        page = FakePage()
        page._renar_theme = "light"
        page._renar_custom_theme = None
        page.theme_mode = ft.ThemeMode.LIGHT
        page.bgcolor = None
        bg, _ = splash_colors(page)
        assert bg == SPLASH_BG_LIGHT


# ---------- _splash_cache_path ----------


class TestSplashCachePath:
    def test_uses_flet_app_storage_data_env_var(self):
        with patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": "/tmp/test"}):
            path = _splash_cache_path()
        assert path.startswith("/tmp/test")
        assert path.endswith(".splash_colors.json")

    def test_falls_back_to_module_parent_directory(self):
        env = os.environ.copy()
        env.pop("FLET_APP_STORAGE_DATA", None)
        with patch.dict(os.environ, env, clear=True):
            path = _splash_cache_path()
        assert path.endswith(".splash_colors.json")


# ---------- cache_splash_colors / cached_splash_colors ----------


class TestSplashColorsCaching:
    def _write_and_read(self, page) -> dict | None:
        with tempfile.TemporaryDirectory() as tmpdir, patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": tmpdir}):
            cache_splash_colors(page)
            return cached_splash_colors()

    def test_round_trip_stores_and_retrieves_colors(self):
        page = fake_page("gruvbox")
        result = self._write_and_read(page)
        assert result is not None
        assert result["bg"] == page.bgcolor
        assert isinstance(result["accent"], str)
        assert result["light"] is False

    def test_cached_splash_colors_returns_none_when_no_file(self):
        with tempfile.TemporaryDirectory() as tmpdir, patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": tmpdir}):
            result = cached_splash_colors()
        assert result is None

    def test_cached_splash_colors_returns_none_for_malformed_json(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_file = os.path.join(tmpdir, ".splash_colors.json")
            with open(cache_file, "w") as f:
                f.write("not valid json{{{")
            with patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": tmpdir}):
                result = cached_splash_colors()
        assert result is None

    def test_cached_splash_colors_returns_none_for_malformed_dict(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_file = os.path.join(tmpdir, ".splash_colors.json")
            with open(cache_file, "w") as f:
                json.dump({"wrong": "keys"}, f)
            with patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": tmpdir}):
                result = cached_splash_colors()
        assert result is None

    def test_cache_splash_skips_write_when_accent_is_a_token(self):
        page = FakePage()
        page._renar_theme = "midnight"
        page._renar_custom_theme = None
        page.theme_mode = ft.ThemeMode.DARK
        page.bgcolor = None
        with tempfile.TemporaryDirectory() as tmpdir, patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": tmpdir}):
            cache_splash_colors(page)
            result = cached_splash_colors()
        assert result is None

    def test_cache_splash_handles_ioerror_gracefully(self):
        page = fake_page("gruvbox")
        with patch("builtins.open", side_effect=OSError("disk full")):
            cache_splash_colors(page)


# ---------- get_theme / get_custom_theme ----------


class TestGetTheme:
    def test_returns_stored_renar_theme(self):
        page = FakePage()
        page._renar_theme = "nord"
        assert get_theme(page) == "nord"

    def test_returns_default_when_attribute_missing(self):
        assert get_theme(FakePage()) == DEFAULT_THEME

    def test_get_custom_theme_returns_none_when_not_set(self):
        assert get_custom_theme(FakePage()) is None

    def test_get_custom_theme_returns_stored_spec(self):
        page = FakePage()
        spec = {"seed_color": "#ff0000", "mode": "dark"}
        page._renar_custom_theme = spec
        assert get_custom_theme(page) is spec


# ---------- build_theme_from_palette ----------


class TestBuildThemeFromPalette:
    def test_seed_only_spec_returns_theme_without_color_scheme(self):
        spec = {"seed_color": "#ff0000", "mode": "dark"}
        theme = build_theme_from_palette(spec)
        assert isinstance(theme, ft.Theme)

    def test_spec_with_theme_colors_sets_color_scheme(self):
        spec = {"seed_color": "#ff0000", "mode": "dark", "theme_colors": {"primary": "#00ff00"}}
        theme = build_theme_from_palette(spec)
        assert isinstance(theme, ft.Theme)
        assert theme.color_scheme is not None

    def test_light_mode_blends_toward_white(self):
        spec = {"seed_color": "#ff0000", "mode": "light", "theme_colors": {"primary": "#ff0000"}}
        theme = build_theme_from_palette(spec)
        assert isinstance(theme, ft.Theme)


# ---------- apply_theme ----------


class TestApplyTheme:
    def _run(self, coro):
        return asyncio.run(coro)

    def test_sets_renar_theme_and_clears_custom(self):
        page = fake_page_with_window()
        prefs = make_prefs()
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
            patch("os.path.isfile", return_value=False),
        ):
            self._run(apply_theme(page, "nord", save=True))
        assert page._renar_theme == "nord"
        assert page._renar_custom_theme is None

    def test_unknown_theme_resolves_to_default(self):
        page = fake_page_with_window()
        prefs = make_prefs()
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
            patch("os.path.isfile", return_value=False),
        ):
            self._run(apply_theme(page, "no-such-theme", save=True))
        assert page._renar_theme == DEFAULT_THEME

    def test_themed_icon_file_used_when_present(self):
        page = fake_page_with_window()
        prefs = make_prefs()
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
            patch("os.path.isfile", return_value=True),
        ):
            self._run(apply_theme(page, "gruvbox", save=True))
        assert "icon-theme-gruvbox" in page.window.icon

    def test_window_update_called_when_parent_set(self):
        page = fake_page_with_window(window_parent=object())
        prefs = make_prefs()
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
            patch("os.path.isfile", return_value=False),
        ):
            self._run(apply_theme(page, "gruvbox", save=True))
        page.window.update.assert_called_once()

    def test_save_false_skips_prefs_write(self):
        page = fake_page_with_window()
        prefs = make_prefs()
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
            patch("os.path.isfile", return_value=False),
        ):
            self._run(apply_theme(page, "gruvbox", save=False))
        prefs.set.assert_not_called()

    def test_prefs_exception_is_swallowed_gracefully(self):
        page = fake_page_with_window()
        prefs = make_prefs(raises=True)
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
            patch("os.path.isfile", return_value=False),
        ):
            self._run(apply_theme(page, "gruvbox", save=True))
        assert page._renar_theme == "gruvbox"


# ---------- apply_custom_theme ----------


class TestApplyCustomTheme:
    def _run(self, coro):
        return asyncio.run(coro)

    def _spec(self, mode="dark"):
        return {"seed_color": "#ff0000", "mode": mode, "accents": {}}

    def test_sets_custom_theme_on_page(self):
        page = fake_page_with_window()
        prefs = make_prefs()
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            self._run(apply_custom_theme(page, self._spec(), save=True))
        assert page._renar_custom_theme is not None
        assert page._renar_theme is None

    def test_light_mode_sets_light_theme_mode(self):
        page = fake_page_with_window()
        prefs = make_prefs()
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            self._run(apply_custom_theme(page, self._spec("light"), save=True))
        assert page.theme_mode == ft.ThemeMode.LIGHT

    def test_window_update_called_when_parent_set(self):
        page = fake_page_with_window(window_parent=object())
        prefs = make_prefs()
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            self._run(apply_custom_theme(page, self._spec(), save=True))
        page.window.update.assert_called_once()

    def test_save_false_skips_prefs_write(self):
        page = fake_page_with_window()
        prefs = make_prefs()
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            self._run(apply_custom_theme(page, self._spec(), save=False))
        prefs.set.assert_not_called()

    def test_prefs_exception_is_swallowed_gracefully(self):
        page = fake_page_with_window()
        prefs = make_prefs(raises=True)
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            self._run(apply_custom_theme(page, self._spec(), save=True))
        assert page._renar_custom_theme is not None


# ---------- revert_to_last_theme ----------


class TestRevertToLastTheme:
    def _run(self, coro):
        return asyncio.run(coro)

    def test_reverts_to_saved_built_in_theme(self):
        page = fake_page_with_window()
        prefs = make_prefs(get_return="nord")
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
            patch("os.path.isfile", return_value=False),
        ):
            self._run(revert_to_last_theme(page))
        assert page._renar_theme == "nord"

    def test_falls_back_to_default_when_prefs_unavailable(self):
        page = fake_page_with_window()
        bad_prefs = make_prefs(raises=True)
        with (
            patch("flet.SharedPreferences", return_value=bad_prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
            patch("os.path.isfile", return_value=False),
        ):
            self._run(revert_to_last_theme(page))
        assert page._renar_theme == DEFAULT_THEME


# ---------- list_custom_themes ----------


class TestListCustomThemes:
    def _run(self, coro):
        return asyncio.run(coro)

    def test_returns_empty_list_when_no_saved_themes(self):
        prefs = make_prefs(get_return=None)
        with patch("flet.SharedPreferences", return_value=prefs):
            result = self._run(list_custom_themes())
        assert result == []

    def test_returns_parsed_themes_list(self):
        stored = [{"id": 1, "seed_color": "#ff0000"}]
        prefs = make_prefs(get_return=json.dumps(stored))
        with patch("flet.SharedPreferences", return_value=prefs):
            result = self._run(list_custom_themes())
        assert result == stored

    def test_returns_empty_list_on_prefs_exception(self):
        prefs = make_prefs(raises=True)
        with patch("flet.SharedPreferences", return_value=prefs):
            result = self._run(list_custom_themes())
        assert result == []

    def test_returns_empty_list_on_malformed_stored_json(self):
        # json.loads used to sit outside the try/except (see this function's
        # docstring) — a corrupted stored value would raise straight out of
        # this coroutine. A caller with no except of its own around this
        # call (custom_themes_view.py's load(), before it was audited) would
        # silently lose the coroutine and leave its page stuck on its
        # loading spinner forever, since nothing else would ever repaint it.
        prefs = make_prefs(get_return="not valid json{{{")
        with patch("flet.SharedPreferences", return_value=prefs):
            result = self._run(list_custom_themes())
        assert result == []


# ---------- save_custom_theme ----------


class TestSaveCustomTheme:
    def _run(self, coro):
        return asyncio.run(coro)

    def _prefs(self, existing: list | None = None) -> AsyncMock:
        prefs = AsyncMock()
        raw = json.dumps(existing) if existing else None
        prefs.get = AsyncMock(return_value=raw)
        prefs.set = AsyncMock()
        return prefs

    def test_new_theme_gets_id_1_when_list_is_empty(self):
        prefs = self._prefs(None)
        with patch("flet.SharedPreferences", return_value=prefs):
            result = self._run(save_custom_theme({"seed_color": "#ff0000", "mode": "dark"}))
        assert result["id"] == 1

    def test_new_theme_prepended_to_front(self):
        existing = [{"id": 1, "seed_color": "#aaaaaa"}]
        prefs = self._prefs(existing)
        with patch("flet.SharedPreferences", return_value=prefs):
            self._run(save_custom_theme({"seed_color": "#bbbbbb", "mode": "dark"}))
        saved_raw = prefs.set.call_args[0][1]
        saved = json.loads(saved_raw)
        assert saved[0]["seed_color"] == "#bbbbbb"
        assert saved[0]["id"] == 2

    def test_update_existing_theme_by_id(self):
        existing = [{"id": 1, "seed_color": "#ff0000"}, {"id": 2, "seed_color": "#00ff00"}]
        prefs = self._prefs(existing)
        with patch("flet.SharedPreferences", return_value=prefs):
            result = self._run(save_custom_theme({"id": 1, "seed_color": "#0000ff"}))
        assert result["seed_color"] == "#0000ff"
        saved = json.loads(prefs.set.call_args[0][1])
        assert saved[0]["seed_color"] == "#0000ff"
        assert saved[1]["seed_color"] == "#00ff00"


# ---------- delete_custom_theme ----------


class TestDeleteCustomTheme:
    def _run(self, coro):
        return asyncio.run(coro)

    def test_removes_matching_theme_by_id(self):
        existing = [{"id": 1}, {"id": 2}]
        prefs = AsyncMock()
        prefs.get = AsyncMock(return_value=json.dumps(existing))
        prefs.set = AsyncMock()
        with patch("flet.SharedPreferences", return_value=prefs):
            self._run(delete_custom_theme(1))
        saved = json.loads(prefs.set.call_args[0][1])
        assert all(t["id"] != 1 for t in saved)
        assert len(saved) == 1

    def test_no_op_when_id_not_found(self):
        existing = [{"id": 2}]
        prefs = AsyncMock()
        prefs.get = AsyncMock(return_value=json.dumps(existing))
        prefs.set = AsyncMock()
        with patch("flet.SharedPreferences", return_value=prefs):
            self._run(delete_custom_theme(99))
        saved = json.loads(prefs.set.call_args[0][1])
        assert len(saved) == 1


# ---------- load_saved_theme ----------


class TestLoadSavedTheme:
    def _run(self, coro):
        return asyncio.run(coro)

    def test_loads_built_in_theme_by_name(self):
        page = fake_page_with_window()
        prefs = AsyncMock()
        prefs.get = AsyncMock(return_value=None)
        prefs.get = AsyncMock(side_effect=lambda k: "nord" if "custom" not in k else None)
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
            patch("os.path.isfile", return_value=False),
        ):
            name = self._run(load_saved_theme(page))
        assert name == "nord"

    def test_loads_custom_theme_from_prefs(self):
        page = fake_page_with_window()
        spec = {"seed_color": "#ff0000", "mode": "dark", "accents": {}}
        prefs = AsyncMock()
        prefs.get = AsyncMock(side_effect=lambda k: json.dumps(spec) if "custom" in k else None)
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            name = self._run(load_saved_theme(page))
        assert page._renar_custom_theme is not None
        assert name == DEFAULT_THEME

    def test_falls_back_to_default_when_prefs_raises(self):
        page = fake_page_with_window()
        prefs = make_prefs(raises=True)
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
            patch("os.path.isfile", return_value=False),
        ):
            name = self._run(load_saved_theme(page))
        assert name == DEFAULT_THEME
