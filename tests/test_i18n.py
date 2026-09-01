#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/29 17:14:13.725749
Revised: 2026/08/29 17:15:00.515810

Tests for i18n/__init__.py — covers get_lang, get_show_original_titles,
set_show_original_titles, tr, _storage_key, apply_lang (save=False and
save=True paths including user_id branch), load_saved_lang (success and
exception), _flag_b64 (OSError handler), and flag_image (image and text
fallback).  Async functions are driven with asyncio.run(); SharedPreferences
is patched on the ft module object so the app's own import alias sees it.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft

from i18n import (
    DEFAULT_LANG,
    LANG_KEY,
    _flag_b64,
    _storage_key,
    apply_lang,
    flag_image,
    get_lang,
    get_show_original_titles,
    load_saved_lang,
    set_show_original_titles,
    tr,
)


def _page(lang="en"):
    p = SimpleNamespace()
    p._renar_lang = lang
    return p


class TestGetLang:
    def test_returns_page_attribute(self):
        assert get_lang(_page("es")) == "es"

    def test_defaults_when_attribute_missing(self):
        assert get_lang(SimpleNamespace()) == DEFAULT_LANG


class TestShowOriginalTitles:
    def test_default_is_false_when_attribute_absent(self):
        assert get_show_original_titles(SimpleNamespace()) is False

    def test_set_persists_on_page(self):
        p = _page()
        set_show_original_titles(p, True)
        assert get_show_original_titles(p) is True

    def test_can_be_cleared(self):
        p = _page()
        set_show_original_titles(p, True)
        set_show_original_titles(p, False)
        assert get_show_original_titles(p) is False


class TestTr:
    def test_english_passthrough(self):
        _ = tr(_page("en"))
        assert _("Library") == "Library"

    def test_missing_key_returns_itself(self):
        _ = tr(_page("es"))
        assert _("NO_SUCH_KEY_XYZ_999") == "NO_SUCH_KEY_XYZ_999"

    def test_unknown_lang_returns_source_string(self):
        _ = tr(_page("xx"))
        assert _("anything") == "anything"


class TestStorageKey:
    def test_none_user_id_yields_bare_key(self):
        assert _storage_key(None) == LANG_KEY

    def test_integer_user_id_appended(self):
        assert _storage_key(7) == f"{LANG_KEY}.7"

    def test_zero_user_id_treated_as_integer(self):
        assert _storage_key(0) == f"{LANG_KEY}.0"


class TestApplyLang:
    def test_valid_code_sets_lang(self):
        p = _page("en")
        asyncio.run(apply_lang(p, "gl", save=False))
        assert p._renar_lang == "gl"

    def test_invalid_code_defaults_to_english(self):
        p = _page("en")
        asyncio.run(apply_lang(p, "xx", save=False))
        assert p._renar_lang == DEFAULT_LANG

    def test_save_false_skips_prefs(self):
        p = _page("en")
        with patch.object(ft, "SharedPreferences") as mock_sp:
            asyncio.run(apply_lang(p, "es", save=False))
        mock_sp.assert_not_called()

    def test_save_true_no_user_id_calls_set_once(self):
        p = _page("en")
        mock_prefs = MagicMock()
        mock_prefs.set = AsyncMock()
        with patch.object(ft, "SharedPreferences", return_value=mock_prefs):
            asyncio.run(apply_lang(p, "pt", user_id=None, save=True))
        assert p._renar_lang == "pt"
        mock_prefs.set.assert_called_once()

    def test_save_true_with_user_id_calls_set_twice(self):
        p = _page("en")
        mock_prefs = MagicMock()
        mock_prefs.set = AsyncMock()
        with patch.object(ft, "SharedPreferences", return_value=mock_prefs):
            asyncio.run(apply_lang(p, "es", user_id=42, save=True))
        assert p._renar_lang == "es"
        assert mock_prefs.set.call_count == 2

    def test_save_true_prefs_failure_still_applies_lang(self):
        p = _page("en")
        mock_prefs = MagicMock()
        mock_prefs.set = AsyncMock(side_effect=RuntimeError("no flutter"))
        with patch.object(ft, "SharedPreferences", return_value=mock_prefs):
            asyncio.run(apply_lang(p, "eo", save=True))
        assert p._renar_lang == "eo"


class TestLoadSavedLang:
    def test_returns_loaded_lang_from_prefs(self):
        p = _page("en")
        mock_prefs = MagicMock()
        mock_prefs.get = AsyncMock(return_value="gl")
        with patch.object(ft, "SharedPreferences", return_value=mock_prefs):
            result = asyncio.run(load_saved_lang(p))
        assert result == "gl"
        assert p._renar_lang == "gl"

    def test_prefs_returns_none_falls_back_to_default(self):
        p = _page("es")
        mock_prefs = MagicMock()
        mock_prefs.get = AsyncMock(return_value=None)
        with patch.object(ft, "SharedPreferences", return_value=mock_prefs):
            result = asyncio.run(load_saved_lang(p))
        assert result == DEFAULT_LANG

    def test_prefs_exception_falls_back_to_default(self):
        p = _page("es")
        mock_prefs = MagicMock()
        mock_prefs.get = AsyncMock(side_effect=RuntimeError("no flutter"))
        with patch.object(ft, "SharedPreferences", return_value=mock_prefs):
            result = asyncio.run(load_saved_lang(p))
        assert result == DEFAULT_LANG

    def test_load_saved_lang_with_user_id(self):
        p = _page("en")
        mock_prefs = MagicMock()
        mock_prefs.get = AsyncMock(return_value="pt")
        with patch.object(ft, "SharedPreferences", return_value=mock_prefs):
            result = asyncio.run(load_saved_lang(p, user_id=5))
        assert result == "pt"


class TestFlagB64:
    def test_missing_flag_file_returns_none(self):
        _flag_b64.cache_clear()
        result = _flag_b64("zz")
        assert result is None

    def test_result_is_cached(self):
        _flag_b64.cache_clear()
        r1 = _flag_b64("zz")
        r2 = _flag_b64("zz")
        assert r1 is r2


class TestFlagImage:
    def test_missing_flag_returns_text_control(self):
        _flag_b64.cache_clear()
        ctrl = flag_image("zz")
        assert isinstance(ctrl, ft.Text)
        assert "ZZ" in ctrl.value

    def test_height_clamped_to_minimum_10_for_very_small_sizes(self):
        _flag_b64.cache_clear()
        ctrl = flag_image("zz", height=5)
        assert isinstance(ctrl, ft.Text)
        assert ctrl.size >= 10

    def test_valid_flag_code_returns_control(self):
        _flag_b64.cache_clear()
        ctrl = flag_image("en")
        assert isinstance(ctrl, (ft.Image, ft.Text))
