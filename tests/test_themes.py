#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/30 17:58:03.050976
Revised: 2026/12/21 08:15:40.653420

Tests for branding/themes.py's color helpers: _shift's hex blending and
surface_colors' theme-driven (bgcolor, text_color) pair, used by the
confirm-email banner and generic notifier (see views/ui.py) since SnackBar
doesn't reliably inherit this app's custom ColorScheme roles.
Async theme-application functions (apply_theme, apply_custom_theme, etc.)
are tested here as well, with ft.SharedPreferences mocked out.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
import json
import os
import tempfile
import threading
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest

from branding.themes import (
    DEFAULT_THEME,
    SIGNED_OUT_LIGHT_THEME,
    THEMES,
    Session,
    _shift,
    _splash_cache_path,
    accents,
    apply_custom_theme,
    apply_theme,
    build_theme_from_palette,
    cache_splash_colors,
    cached_splash_colors,
    contrast_on,
    delete_custom_theme,
    fit_splash_cache,
    format_episode_label,
    get_custom_theme,
    get_theme,
    hex_channels,
    list_custom_themes,
    load_saved_theme,
    match_signed_out_theme,
    revert_to_last_theme,
    save_custom_theme,
    show_custom_theme,
    show_theme,
    splash_colors,
    surface_colors,
    theme_background,
    theme_was_chosen,
    themed_view,
)


class FakePage(SimpleNamespace):
    """Hashable SimpleNamespace so branding's WeakKeyDictionary can hold it."""

    __hash__ = object.__hash__
    web = False
    platform = None  # no boot screen (branding/boot_look.py), as on a desktop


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


# ---------- hex_channels (the one hex parser) ----------


class TestHexChannels:
    @pytest.mark.parametrize(
        ("colour", "expected"),
        [("#fff", (255, 255, 255)), ("112233", (17, 34, 51)), ("#1a2b3c", (26, 43, 60)), ("#ABCDEF", (171, 205, 239))],
    )
    def test_reads_short_and_long_hex_with_or_without_the_hash(self, colour, expected):
        assert hex_channels(colour) == expected

    @pytest.mark.parametrize("colour", ["#AARRGGBB", "#ffffffff", "red", "", "#zzzzzz", "##fff", "#fffff", None, 7])
    def test_refuses_anything_else_with_a_value_error(self, colour):
        with pytest.raises(ValueError):
            hex_channels(colour)

    def test_every_colour_reader_refuses_the_same_input(self):
        from branding.themes import relative_luminance

        for reader in (relative_luminance, contrast_on, lambda c: _shift(c, "#ffffff", 0.5)):
            with pytest.raises(ValueError):
                reader("#AARRGGBB")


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


# ---------- contrast_on ----------


class TestContrastOn:
    def test_white_background_returns_black_text(self):
        assert contrast_on("#ffffff") == "#000000"

    def test_black_background_returns_white_text(self):
        assert contrast_on("#000000") == "#ffffff"

    def test_mid_grey_takes_black_where_white_falls_short(self):
        """#8c8c8c: white reads at 3.4:1, black at 6.2:1. The old perceptual cutoff picked white here."""
        assert contrast_on("#8c8c8c") == "#000000"

    def test_the_text_it_picks_reaches_4_5_to_1_everywhere(self):
        from branding.themes import relative_luminance

        def ratio(a: float, b: float) -> float:
            hi, lo = sorted((a, b), reverse=True)
            return (hi + 0.05) / (lo + 0.05)

        for r in range(0, 256, 17):
            for g in range(0, 256, 17):
                for b in range(0, 256, 17):
                    colour = f"#{r:02x}{g:02x}{b:02x}"
                    text = relative_luminance(contrast_on(colour))
                    assert ratio(text, relative_luminance(colour)) >= 4.5, colour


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
        # #ff3333: black reads at 5.8:1 and white at 3.6:1, so the WCAG pick is black (was white by the old cutoff)
        assert (bg, fg) == ("#ff3333", "#000000")

    @pytest.mark.parametrize(
        ("seed", "mode", "text"),
        [
            ("#000000", "light", "#ffffff"),
            ("#ffffff", "light", "#000000"),
            ("#000000", "dark", "#ffffff"),
            ("#ffffff", "dark", "#000000"),
            ("#f5d442", "dark", "#000000"),
        ],
    )
    def test_custom_theme_text_is_readable_whatever_the_seed(self, seed, mode, text):
        # the text followed the mode alone: black on black for a black seed
        page = FakePage()
        page._renar_custom_theme = {"seed_color": seed, "mode": mode}
        _bg, fg = surface_colors(page)
        assert fg == text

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
            write = cache_splash_colors(page)
            if write is not None:
                write.result()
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

    def test_cache_splash_caches_a_named_accent_as_the_boot_screen_grey(self):
        # Midnight's accent is a named colour, which Dart can't paint: the cache keeps its background and the grey the
        # boot screen paints for it, so the next cold start paints Midnight (TODO 60), not the signed-out look.
        page = FakePage()
        page._renar_theme = "midnight"
        page._renar_custom_theme = None
        page.theme_mode = ft.ThemeMode.DARK
        page.bgcolor = None
        with tempfile.TemporaryDirectory() as tmpdir, patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": tmpdir}):
            cache_splash_colors(page).result()
            result = cached_splash_colors()
        assert result == {"bg": "#141218", "accent": "#bdbdbd", "light": False, "follows_os": False}

    def test_a_theme_it_cannot_paint_drops_the_previous_colors(self):
        # they stayed, and every start after painted the theme left behind
        page = FakePage()
        page._renar_theme = "midnight"
        page._renar_custom_theme = None
        page.theme_mode = ft.ThemeMode.DARK
        page.bgcolor = "amber800"  # a named background: Dart can't paint it, so nothing may stay cached
        with tempfile.TemporaryDirectory() as tmpdir, patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": tmpdir}):
            cache_splash_colors(fake_page("gruvbox")).result()
            assert cached_splash_colors() is not None
            cache_splash_colors(page).result()
            assert cached_splash_colors() is None
            assert os.listdir(tmpdir) == []

    def test_colors_that_cannot_be_deleted_are_logged(self, caplog):
        page = FakePage()
        page._renar_theme, page._renar_custom_theme = "midnight", None
        page.theme_mode, page.bgcolor = ft.ThemeMode.DARK, "amber800"  # a named background: the cache must be deleted
        with patch("branding.themes.os.remove", side_effect=PermissionError), caplog.at_level("WARNING"):
            cache_splash_colors(page).result()
        assert "could not delete the cached splash colors" in caplog.text

    def test_cache_splash_handles_ioerror_gracefully(self, caplog):
        page = fake_page("gruvbox")
        with patch("builtins.open", side_effect=OSError("disk full")), caplog.at_level("WARNING"):
            cache_splash_colors(page).result()
        assert "could not cache splash colors" in caplog.text

    def test_a_write_cut_short_keeps_the_previous_colors(self):
        def cut_short(_payload, f):
            f.write('{"bg":')
            raise OSError("disk full")

        with tempfile.TemporaryDirectory() as tmpdir, patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": tmpdir}):
            cache_splash_colors(fake_page("gruvbox")).result()
            before = cached_splash_colors()
            with patch("branding.themes.json.dump", side_effect=cut_short):
                cache_splash_colors(fake_page("nord")).result()
            assert before is not None
            assert cached_splash_colors() == before

    def test_never_written_on_web(self):
        """The file would be shared by every visitor of the server."""
        page = fake_page("gruvbox")
        page.web = True
        assert self._write_and_read(page) is None

    def test_a_slow_disk_does_not_hold_the_caller(self):
        page = fake_page("gruvbox")
        disk_ready = threading.Event()

        def slow_write(_path, _payload):
            assert disk_ready.wait(5)

        with patch("branding.themes._write_splash_cache", side_effect=slow_write):
            write = cache_splash_colors(page)
            assert not write.done()
            disk_ready.set()
            write.result()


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
            self._run(apply_theme(page, "nord"))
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
            self._run(apply_theme(page, "no-such-theme"))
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
            self._run(apply_theme(page, "gruvbox"))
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
            self._run(apply_theme(page, "gruvbox"))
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
            show_theme(page, "gruvbox")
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
            self._run(apply_theme(page, "gruvbox"))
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
            self._run(apply_custom_theme(page, self._spec()))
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
            self._run(apply_custom_theme(page, self._spec("light")))
        assert page.theme_mode == ft.ThemeMode.LIGHT

    def test_window_update_called_when_parent_set(self):
        page = fake_page_with_window(window_parent=object())
        prefs = make_prefs()
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            self._run(apply_custom_theme(page, self._spec()))
        page.window.update.assert_called_once()

    def test_save_false_skips_prefs_write(self):
        page = fake_page_with_window()
        prefs = make_prefs()
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            show_custom_theme(page, self._spec())
        prefs.set.assert_not_called()

    def test_prefs_exception_is_swallowed_gracefully(self):
        page = fake_page_with_window()
        prefs = make_prefs(raises=True)
        with (
            patch("flet.SharedPreferences", return_value=prefs),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            self._run(apply_custom_theme(page, self._spec()))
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


class TestUnreadableCustomThemes:
    """A failed read was taken for "no themes", and the write that followed
    deleted every one the user had built."""

    @pytest.mark.parametrize(
        "change", [lambda: save_custom_theme({"seed_color": "#ff0000"}), lambda: delete_custom_theme(1)]
    )
    @pytest.mark.parametrize("get", [AsyncMock(side_effect=RuntimeError("busy")), AsyncMock(return_value="broken{")])
    def test_nothing_is_written_over_them(self, change, get):
        prefs = AsyncMock(get=get)
        with patch("flet.SharedPreferences", return_value=prefs), pytest.raises((RuntimeError, ValueError)):
            asyncio.run(change())
        prefs.set.assert_not_called()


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


# ---------- signed-out screens follow the OS ----------


def _theme_patches():
    return (
        patch("branding.sync_logo_theme"),
        patch("branding.themes.cache_splash_colors"),
        patch("os.path.isfile", return_value=False),
    )


def _os_page(brightness: ft.Brightness, theme: str = DEFAULT_THEME, chosen: bool = False) -> FakePage:
    page = fake_page_with_window(theme)
    page.platform_brightness = brightness
    page._renar_theme_chosen = chosen
    return page


def _match(page: FakePage, signed_in: bool, session: Session | None = None) -> bool:
    logo, cache, isfile = _theme_patches()
    with logo, cache, isfile:
        return match_signed_out_theme(page, session or (Session.SIGNED_IN if signed_in else Session.SIGNED_OUT))


class TestSplashCacheFollowsTheOs:
    """Regression: the cached signed-out look of a light OS painted a light frame on a dark cold start."""

    @pytest.mark.parametrize(
        ("cached_light", "brightness", "kept"),
        [(True, ft.Brightness.DARK, False), (False, ft.Brightness.LIGHT, False), (True, ft.Brightness.LIGHT, True)],
    )
    def test_a_look_that_follows_the_os_is_kept_only_while_the_os_agrees(self, cached_light, brightness, kept):
        page = _os_page(brightness)
        cached = {"bg": "#fbf1c7", "accent": "#b57614", "light": cached_light, "follows_os": True}
        assert (fit_splash_cache(page, cached) is cached) is kept

    def test_a_chosen_theme_is_kept_whatever_the_os(self):
        page = _os_page(ft.Brightness.DARK)
        cached = {"bg": "#eceff4", "accent": "#d08770", "light": True, "follows_os": False}
        assert fit_splash_cache(page, cached) is cached

    def test_a_cache_written_before_the_flag_is_kept(self):
        cached = {"bg": "#fbf1c7", "accent": "#b57614", "light": True}
        assert fit_splash_cache(_os_page(ft.Brightness.DARK), cached) is cached

    def test_no_cache_stays_none(self):
        assert fit_splash_cache(_os_page(ft.Brightness.DARK), None) is None

    def test_signing_in_on_the_same_theme_rewrites_the_cache_without_the_os_mark(self):
        page = _os_page(ft.Brightness.DARK)
        page._renar_follows_os = True  # signed out on a dark OS: the default theme, following the OS
        with patch("branding.themes.cache_splash_colors") as cache:
            assert match_signed_out_theme(page, Session.SIGNED_IN) is False
        cache.assert_called_once_with(page)
        assert page._renar_follows_os is False

    def test_the_same_session_again_writes_nothing(self):
        page = _os_page(ft.Brightness.DARK)
        page._renar_follows_os = True
        with patch("branding.themes.cache_splash_colors") as cache:
            match_signed_out_theme(page, Session.SIGNED_OUT)
        cache.assert_not_called()


class TestMatchSignedOutTheme:
    def test_light_os_signed_out_shows_gruvbox_light(self):
        page = _os_page(ft.Brightness.LIGHT)
        assert _match(page, signed_in=False) is True
        assert page._renar_theme == SIGNED_OUT_LIGHT_THEME
        assert page.theme_mode == ft.ThemeMode.LIGHT

    def test_dark_os_signed_out_keeps_the_dark_default(self):
        page = _os_page(ft.Brightness.DARK)
        assert _match(page, signed_in=False) is False
        assert page._renar_theme == DEFAULT_THEME

    def test_signing_in_brings_the_default_back(self):
        page = _os_page(ft.Brightness.LIGHT, theme=SIGNED_OUT_LIGHT_THEME)
        assert _match(page, signed_in=True) is True
        assert page._renar_theme == DEFAULT_THEME
        assert page.theme_mode == ft.ThemeMode.DARK

    def test_a_chosen_theme_always_wins(self):
        page = _os_page(ft.Brightness.LIGHT, theme="nord", chosen=True)
        assert _match(page, signed_in=False) is False
        assert page._renar_theme == "nord"

    def test_no_os_brightness_counts_as_dark(self):
        page = _os_page(None)
        assert _match(page, signed_in=False) is False
        assert page._renar_theme == DEFAULT_THEME

    def test_never_saves_anything(self):
        page = _os_page(ft.Brightness.LIGHT)
        prefs = make_prefs()
        with patch("flet.SharedPreferences", return_value=prefs):
            _match(page, signed_in=False)
        prefs.set.assert_not_called()
        assert theme_was_chosen(page) is False

    def test_the_welcome_tour_follows_a_light_device_though_signed_in(self):
        """Signed in, so the account's default would be dark. The tour keeps the device's look until a theme is set."""
        page = _os_page(ft.Brightness.LIGHT)
        assert _match(page, signed_in=True, session=Session.ONBOARDING) is True
        assert page._renar_theme == SIGNED_OUT_LIGHT_THEME
        assert page.theme_mode == ft.ThemeMode.LIGHT

    def test_the_welcome_tour_on_a_dark_device_keeps_the_dark_default(self):
        page = _os_page(ft.Brightness.DARK)
        assert _match(page, signed_in=True, session=Session.ONBOARDING) is False
        assert page._renar_theme == DEFAULT_THEME

    def test_the_welcome_tour_follows_a_device_switch_both_ways(self):
        page = _os_page(ft.Brightness.LIGHT)
        assert _match(page, signed_in=True, session=Session.ONBOARDING) is True
        page.platform_brightness = ft.Brightness.DARK
        assert _match(page, signed_in=True, session=Session.ONBOARDING) is True
        assert page._renar_theme == DEFAULT_THEME
        assert page.theme_mode == ft.ThemeMode.DARK

    def test_the_tour_never_overrides_a_chosen_theme(self):
        page = _os_page(ft.Brightness.LIGHT, theme="nord", chosen=True)
        assert _match(page, signed_in=True, session=Session.ONBOARDING) is False
        assert page._renar_theme == "nord"


class TestThemeWasChosen:
    def _load(self, page, prefs):
        logo, cache, isfile = _theme_patches()
        with patch("flet.SharedPreferences", return_value=prefs), logo, cache, isfile:
            asyncio.run(load_saved_theme(page))

    def test_unset_page_counts_as_not_chosen(self):
        assert theme_was_chosen(FakePage()) is False

    def test_nothing_saved_is_not_chosen(self):
        page = fake_page_with_window()
        self._load(page, make_prefs(get_return=None))
        assert theme_was_chosen(page) is False

    def test_saved_built_in_theme_is_chosen(self):
        page = fake_page_with_window()
        prefs = make_prefs()
        prefs.get = AsyncMock(side_effect=lambda k: "nord" if "custom" not in k else None)
        self._load(page, prefs)
        assert theme_was_chosen(page) is True

    def test_saved_custom_theme_is_chosen(self):
        page = fake_page_with_window()
        spec = {"seed_color": "#ff0000", "mode": "dark", "accents": {}}
        prefs = make_prefs()
        prefs.get = AsyncMock(side_effect=lambda k: json.dumps(spec) if "custom" in k else None)
        self._load(page, prefs)
        assert theme_was_chosen(page) is True

    def test_unreadable_prefs_are_not_chosen(self):
        page = fake_page_with_window()
        self._load(page, make_prefs(raises=True))
        assert theme_was_chosen(page) is False

    def test_picking_a_theme_marks_it_chosen(self):
        page = fake_page_with_window()
        logo, cache, isfile = _theme_patches()
        with patch("flet.SharedPreferences", return_value=make_prefs()), logo, cache, isfile:
            asyncio.run(apply_theme(page, "nord"))
        assert theme_was_chosen(page) is True

    def test_a_pick_that_fails_to_save_still_counts_this_session(self):
        page = fake_page_with_window()
        logo, cache, isfile = _theme_patches()
        with patch("flet.SharedPreferences", return_value=make_prefs(raises=True)), logo, cache, isfile:
            asyncio.run(apply_theme(page, "nord"))
        assert theme_was_chosen(page) is True

    def test_showing_without_saving_is_not_a_pick(self):
        page = fake_page_with_window()
        logo, cache, isfile = _theme_patches()
        with patch("flet.SharedPreferences", return_value=make_prefs()), logo, cache, isfile:
            show_theme(page, "nord")
        assert theme_was_chosen(page) is False

    def test_saving_a_custom_theme_marks_it_chosen(self):
        page = fake_page_with_window()
        spec = {"seed_color": "#ff0000", "mode": "light", "accents": {}}
        with (
            patch("flet.SharedPreferences", return_value=make_prefs()),
            patch("branding.sync_logo_theme"),
            patch("branding.themes.cache_splash_colors"),
        ):
            asyncio.run(apply_custom_theme(page, spec))
        assert theme_was_chosen(page) is True


class TestThemeBackground:
    """Every screen paints the theme's own background, and a switch repaints it in place (items 41 and 60): the same
    colour the boot screen paints, so a cold start keeps one background."""

    def test_gruvbox_soft_paints_its_palette_background(self):
        assert theme_background(fake_page("gruvbox")) == "#282828"

    def test_gruvbox_light_paints_its_palette_background(self):
        assert theme_background(fake_page("gruvbox_light")) == THEMES["gruvbox_light"]["bgcolor"]

    def test_nord_paints_its_palette_background(self):
        assert theme_background(fake_page("nord")) == THEMES["nord"]["bgcolor"]

    def test_a_custom_theme_paints_the_fallback_of_its_brightness(self):
        page = fake_page("gruvbox")
        page._renar_custom_theme = {"mode": "dark", "seed_color": "#112233"}
        assert theme_background(page) == "#141218"

    def test_a_themed_view_follows_a_switch_in_place(self):
        page = fake_page_with_window("gruvbox")
        view = themed_view(page, route="/home")
        assert view.bgcolor == "#282828"
        with (
            patch("branding.themes.cache_splash_colors"),
            patch("os.path.isfile", return_value=False),
        ):
            show_theme(page, "gruvbox_light")
        assert view.bgcolor == THEMES["gruvbox_light"]["bgcolor"]

    def test_a_themed_view_follows_a_switch_to_a_custom_theme(self):
        page = fake_page_with_window("gruvbox")
        view = themed_view(page, route="/home")
        with patch("branding.themes.cache_splash_colors"):
            show_custom_theme(page, {"mode": "light", "seed_color": "#00ff00"})
        assert view.bgcolor == "#fffbfe"
        assert page.bgcolor == "#fffbfe"
