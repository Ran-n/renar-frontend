#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/15 17:38:22.479575
Revised: 2026/12/14 01:17:26.701535

Tests for the share card modules (share_avatar, share_badges, share_canvas, share_comment,
share_comment_layout, share_cover, share_files, share_footer, share_hero, share_icons, share_marks,
share_palette, share_text, share_title_cards): colour helpers, text wrapping, the drawing helpers
and the card builders. Pillow is imported lazily by these modules, and the tests drive them through
their own entry points.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import base64
import os
import tempfile
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import share_avatar
import share_badges
import share_canvas
import share_comment
import share_comment_layout
import share_cover
import share_files
import share_footer
import share_hero
import share_icons
import share_marks
import share_palette
import share_text
import share_title_cards


def _make_canvas(w=400, h=400):
    Image, ImageDraw, _, _ = share_canvas._pil()
    canvas = Image.new("RGBA", (w, h), (40, 40, 40, 255))
    draw = ImageDraw.Draw(canvas)
    return canvas, draw


def _png_bytes(w=100, h=150):
    Image, _, _, _ = share_canvas._pil()
    buf = BytesIO()
    Image.new("RGB", (w, h), (128, 64, 32)).save(buf, "PNG")
    return buf.getvalue()


def _fake_api(url="http://example.com/img.jpg"):
    api = MagicMock()
    api.poster_src.return_value = url
    return api


def _mock_http_response(image_bytes):
    resp = MagicMock()
    resp.content = image_bytes
    resp.raise_for_status.return_value = None
    return resp


# ---------------------------------------------------------------------------
# Existing tests (kept verbatim)
# ---------------------------------------------------------------------------


def test_hex_to_rgb_basic():
    assert share_palette._hex_to_rgb("#ff8019") == (255, 128, 25)
    assert share_palette._hex_to_rgb("000000") == (0, 0, 0)
    assert share_palette._hex_to_rgb("#ffffff") == (255, 255, 255)


def test_hex_to_rgb_mixed_case():
    assert share_palette._hex_to_rgb("#AABBCC") == (170, 187, 204)
    assert share_palette._hex_to_rgb("#aAbBcC") == (170, 187, 204)


def test_score_color_low_scores():
    assert share_palette._score_color(0) == share_palette._GARNET
    assert share_palette._score_color(24) == share_palette._GARNET


def test_score_color_mid_scores():
    red = (244, 67, 54)
    assert share_palette._score_color(25) == red
    assert share_palette._score_color(49) == red


def test_score_color_good_scores():
    green = (76, 175, 80)
    assert share_palette._score_color(70) == green
    assert share_palette._score_color(79) == green


def test_score_color_top_band():
    purple = (156, 39, 176)
    assert share_palette._score_color(90) == purple
    assert share_palette._score_color(98) == purple


def test_score_color_tyrian():
    assert share_palette._score_color(99) == share_palette._TYRIAN_PURPLE


def test_score_color_above_100_falls_to_last_band():
    assert share_palette._score_color(100) == share_palette._SCORE_BANDS[-1][1]
    assert share_palette._score_color(200) == share_palette._SCORE_BANDS[-1][1]


def test_text_on_light_fill():
    near_black = (28, 24, 20)
    assert share_badges._text_on((255, 255, 255)) == near_black
    assert share_badges._text_on((251, 192, 45)) == near_black


def test_text_on_dark_fill():
    assert share_badges._text_on((0, 0, 0)) == share_palette._FG
    assert share_badges._text_on((13, 37, 63)) == share_palette._FG


# ---------------------------------------------------------------------------
# PIL lazy-import and font cache
# ---------------------------------------------------------------------------


class TestPilAndFont:
    def test_pil_returns_four_tuple(self):
        result = share_canvas._pil()
        assert len(result) == 4

    def test_font_returns_font_object(self):
        _, _, _, ImageFont = share_canvas._pil()
        font = share_text._font("regular", 20)
        assert font is not None

    def test_font_cached(self):
        f1 = share_text._font("semibold", 30)
        f2 = share_text._font("semibold", 30)
        assert f1 is f2

    def test_font_weights(self):
        for weight in ("regular", "medium", "semibold", "extrabold"):
            assert share_text._font(weight, 24) is not None


# ---------------------------------------------------------------------------
# init / _output_dir
# ---------------------------------------------------------------------------


class TestInitAndOutputDir:
    def test_init_none_is_noop(self):
        original = share_files._cache_dir
        share_files.init(None)
        assert share_files._cache_dir == original

    def test_init_creates_share_subdir(self, tmp_path):
        share_files.init(str(tmp_path))
        assert share_files._cache_dir == tmp_path / "share"
        assert share_files._cache_dir.is_dir()
        share_files._cache_dir = None  # restore for other tests

    @pytest.mark.parametrize("variable", ["FLET_APP_STORAGE_CACHE", "FLET_APP_STORAGE_TEMP", "FLET_APP_STORAGE_DATA"])
    def test_output_dir_uses_the_apps_own_storage_when_unset(self, tmp_path, monkeypatch, variable):
        """Web has no StoragePaths, but Flet exports the app's folders: cards go there."""
        for name in ("FLET_APP_STORAGE_CACHE", "FLET_APP_STORAGE_TEMP", "FLET_APP_STORAGE_DATA"):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.setenv(variable, str(tmp_path))
        monkeypatch.setattr(share_files, "_cache_dir", None)
        assert share_files._output_dir() == tmp_path / "share"
        assert (tmp_path / "share").is_dir()

    def test_without_app_storage_cards_go_to_a_private_folder_removed_at_exit(self, monkeypatch):
        for name in ("FLET_APP_STORAGE_CACHE", "FLET_APP_STORAGE_TEMP", "FLET_APP_STORAGE_DATA"):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.setattr(share_files, "_cache_dir", None)
        registered = []
        monkeypatch.setattr(share_files.atexit, "register", lambda f, *args: registered.append((f, args)))

        directory = share_files._output_dir()

        assert directory.is_dir()
        assert directory.name.startswith("renar-share-")
        assert directory.parent == Path(tempfile.gettempdir())
        assert share_files._output_dir() == directory  # one folder for the whole run
        (directory / "card.png").write_bytes(b"png")
        [(remove, args)] = registered
        remove(*args)
        assert not directory.exists()

    def test_output_dir_uses_cache_dir_when_set(self, tmp_path):
        share_files._cache_dir = tmp_path
        d = share_files._output_dir()
        assert d == tmp_path
        share_files._cache_dir = None


# ---------------------------------------------------------------------------
# _wrap
# ---------------------------------------------------------------------------


class TestWrap:
    def setup_method(self):
        self.canvas, self.draw = _make_canvas()
        self.font = share_text._font("regular", 28)

    def test_wrap_empty_text_returns_original(self):
        result = share_text._wrap(self.draw, "", self.font, fit=share_text.LineFit(300, 3))
        assert result == [""]

    def test_wrap_whitespace_returns_original(self):
        result = share_text._wrap(self.draw, "   ", self.font, fit=share_text.LineFit(300, 3))
        assert result == ["   "]

    def test_wrap_single_word_fits(self):
        result = share_text._wrap(self.draw, "Hello", self.font, fit=share_text.LineFit(300, 3))
        assert result == ["Hello"]

    def test_wrap_two_words_on_one_line(self):
        result = share_text._wrap(self.draw, "Hello World", self.font, fit=share_text.LineFit(600, 3))
        assert len(result) == 1
        assert "Hello" in result[0]
        assert "World" in result[0]

    def test_wrap_long_text_splits_across_lines(self):
        text = "The quick brown fox jumps over the lazy dog"
        result = share_text._wrap(self.draw, text, self.font, fit=share_text.LineFit(200, 3))
        assert len(result) >= 2
        assert all(isinstance(line, str) for line in result)

    def test_wrap_truncates_with_ellipsis_when_max_lines_exceeded(self):
        text = "word " * 30
        result = share_text._wrap(self.draw, text, self.font, fit=share_text.LineFit(200, 2))
        assert len(result) <= 2
        assert result[-1].endswith("…")

    def test_wrap_respects_max_lines(self):
        text = "a b c d e f g h i j k l m n o p"
        result = share_text._wrap(self.draw, text, self.font, fit=share_text.LineFit(60, 1))
        assert len(result) == 1

    def test_wrap_very_narrow_truncates_single_word(self):
        result = share_text._wrap(self.draw, "Supercalifragilistic", self.font, fit=share_text.LineFit(3, 1))
        assert len(result) == 1


# ---------------------------------------------------------------------------
# _tracked_width / _draw_tracked / _draw_tracked_halo
# ---------------------------------------------------------------------------


class TestTrackedWidthAndDraw:
    def setup_method(self):
        self.canvas, self.draw = _make_canvas()
        self.font = share_text._font("extrabold", 28)

    def test_tracked_width_empty_string_returns_zero(self):
        assert share_text._tracked_width(self.draw, "", self.font, tracking=3) == 0.0

    def test_tracked_width_single_char(self):
        w = share_text._tracked_width(self.draw, "A", self.font, tracking=3)
        assert w > 0

    def test_tracked_width_multi_char_adds_tracking(self):
        w1 = share_text._tracked_width(self.draw, "AB", self.font, tracking=0)
        w3 = share_text._tracked_width(self.draw, "AB", self.font, tracking=3)
        assert w3 > w1

    def test_draw_tracked_does_not_raise(self):
        share_text._draw_tracked(self.draw, (10, 50), "HELLO", look=share_text.TextLook(self.font, (235, 219, 178)))

    def test_draw_tracked_halo_paints_onto_the_canvas(self):
        before = self.canvas.tobytes()
        share_text._draw_tracked_halo(
            self.canvas, (10, 50), "WORLD", look=share_text.TextLook(self.font, (254, 128, 25))
        )
        assert self.canvas.tobytes() != before


# ---------------------------------------------------------------------------
# _status_colored_meta
# ---------------------------------------------------------------------------


class TestStatusColoredMeta:
    def test_empty_inputs(self):
        result = share_title_cards._status_colored_meta([], [], None)
        assert result == []

    def test_lead_lines_all_dim(self):
        result = share_title_cards._status_colored_meta(["2024", "10 ep"], [], None)
        assert all(color == share_palette._FG_DIM for _, color in result)
        assert [t for t, _ in result] == ["2024", "10 ep"]

    def test_empty_lead_lines_skipped(self):
        result = share_title_cards._status_colored_meta(["", "2024", ""], [], None)
        assert len(result) == 1
        assert result[0][0] == "2024"

    def test_extra_last_colored_with_status_color(self):
        result = share_title_cards._status_colored_meta([], ["Ongoing"], share_palette._GREEN)
        assert result[-1] == ("Ongoing", share_palette._GREEN)

    def test_extra_non_last_is_dim(self):
        result = share_title_cards._status_colored_meta([], ["a", "b", "c"], share_palette._RED)
        assert result[0][1] == share_palette._FG_DIM
        assert result[1][1] == share_palette._FG_DIM
        assert result[2][1] == share_palette._RED

    def test_no_status_color_all_dim(self):
        result = share_title_cards._status_colored_meta([], ["a", "b"], None)
        assert all(color == share_palette._FG_DIM for _, color in result)


# ---------------------------------------------------------------------------
# _paste
# ---------------------------------------------------------------------------


class TestPaste:
    def test_paste_composites_overlay(self):
        Image, _, _, _ = share_canvas._pil()
        base = Image.new("RGBA", (100, 100), (0, 0, 0, 255))
        overlay = Image.new("RGBA", (20, 20), (255, 0, 0, 255))
        share_canvas._paste(base, overlay, (0, 0))
        assert base.getpixel((5, 5)) == (255, 0, 0, 255)


# ---------------------------------------------------------------------------
# _rounded_panel
# ---------------------------------------------------------------------------


class TestRoundedPanel:
    def test_size_matches_input(self):
        panel = share_canvas._rounded_panel(200, 100, 16)
        assert panel.size == (200, 100)

    def test_mode_is_rgba(self):
        panel = share_canvas._rounded_panel(100, 100, 8)
        assert panel.mode == "RGBA"

    def test_corners_are_transparent(self):
        panel = share_canvas._rounded_panel(200, 200, 40)
        _, _, _, a = panel.getpixel((0, 0))
        assert a == 0


# ---------------------------------------------------------------------------
# _drop_shadow
# ---------------------------------------------------------------------------


class TestDropShadow:
    def test_returns_image_and_padding(self):
        shadow, pad = share_canvas._drop_shadow(100, 50, 10)
        assert pad > 0
        assert shadow.size == (100 + 2 * pad, 50 + 2 * pad)

    def test_mode_is_rgba(self):
        shadow, _ = share_canvas._drop_shadow(80, 80, 8)
        assert shadow.mode == "RGBA"


# ---------------------------------------------------------------------------
# _empty_backdrop
# ---------------------------------------------------------------------------


class TestEmptyBackdrop:
    def test_size_matches_input(self):
        result = share_cover._empty_backdrop(400, 200)
        assert result.size == (400, 200)

    def test_mode_is_rgba(self):
        result = share_cover._empty_backdrop(300, 150)
        assert result.mode == "RGBA"

    def test_logo_exception_path_is_handled(self):
        # Force base64 → not-an-image so Image.open raises inside the try block
        bad_b64 = base64.b64encode(b"not-a-valid-png").decode()
        with patch.object(share_cover, "LOGO_B64", bad_b64):
            result = share_cover._empty_backdrop(200, 100)
        assert result.size == (200, 100)

    def test_no_logo_skips_overlay(self):
        # LOGO_B64 falsy → the if-branch is skipped entirely
        with patch.object(share_cover, "LOGO_B64", None):
            result = share_cover._empty_backdrop(200, 100)
        assert result.size == (200, 100)


# ---------------------------------------------------------------------------
# _fetch_cover
# ---------------------------------------------------------------------------


class TestFetchCover:
    def test_no_url_returns_none(self):
        api = _fake_api(None)
        result = share_cover._fetch_cover(api, None, (100, 100))
        assert result is None

    def test_api_returns_none_src_returns_none(self):
        api = MagicMock()
        api.poster_src.return_value = None
        result = share_cover._fetch_cover(api, "http://x.com/img.jpg", (100, 100))
        assert result is None

    def test_successful_fetch_returns_correct_size(self):
        api = _fake_api()
        resp = _mock_http_response(_png_bytes(100, 150))
        with patch.object(share_cover._http(), "get", return_value=resp):
            result = share_cover._fetch_cover(api, "http://x.com/img.jpg", (80, 80))
        assert result is not None
        assert result.size == (80, 80)

    def test_http_error_returns_none(self):
        api = _fake_api()
        with patch.object(share_cover._http(), "get", side_effect=Exception("network down")):
            result = share_cover._fetch_cover(api, "http://x.com/img.jpg", (80, 80))
        assert result is None

    def test_wide_image_cover_crops_to_box(self):
        api = _fake_api()
        resp = _mock_http_response(_png_bytes(300, 100))
        with patch.object(share_cover._http(), "get", return_value=resp):
            result = share_cover._fetch_cover(api, "http://x.com/img.jpg", (80, 80))
        assert result.size == (80, 80)

    def test_size_param_forwarded_to_api(self):
        api = _fake_api()
        resp = _mock_http_response(_png_bytes(100, 100))
        with patch.object(share_cover._http(), "get", return_value=resp):
            share_cover._fetch_cover(api, "http://x.com/img.jpg", (80, 80), size="original")
        api.poster_src.assert_called_once_with("http://x.com/img.jpg", size="original")


# ---------------------------------------------------------------------------
# _backdrop_layer
# ---------------------------------------------------------------------------


class TestBackdropLayer:
    def test_no_url_returns_empty_backdrop(self):
        api = MagicMock()
        result = share_cover._backdrop_layer(api, None, 200, h=100)
        assert result.size == (200, 100)
        assert result.mode == "RGBA"

    def test_failed_fetch_returns_empty_backdrop(self):
        api = MagicMock()
        api.poster_src.return_value = None
        result = share_cover._backdrop_layer(api, "http://x.com/bg.jpg", 200, h=100)
        assert result.size == (200, 100)

    def test_successful_fetch_returns_rgba(self):
        api = _fake_api()
        resp = _mock_http_response(_png_bytes(200, 100))
        with patch.object(share_cover._http(), "get", return_value=resp):
            result = share_cover._backdrop_layer(api, "http://x.com/bg.jpg", 200, h=100)
        assert result.mode == "RGBA"
        assert result.size == (200, 100)


# ---------------------------------------------------------------------------
# _bottom_scrim
# ---------------------------------------------------------------------------


class TestBottomScrim:
    def test_returns_same_size(self):
        Image, _, _, _ = share_canvas._pil()
        canvas = Image.new("RGBA", (300, 200), (40, 40, 40, 255))
        result = share_cover._bottom_scrim(canvas, (300, 200))
        assert result.size == (300, 200)

    def test_bottom_pixels_are_darker(self):
        Image, _, _, _ = share_canvas._pil()
        canvas = Image.new("RGBA", (100, 200), (200, 200, 200, 255))
        result = share_cover._bottom_scrim(canvas, (100, 200))
        _, _, _, top_a = result.getpixel((50, 0))
        _, _, _, bot_a = result.getpixel((50, 199))
        assert bot_a <= top_a


# ---------------------------------------------------------------------------
# _poster_tile
# ---------------------------------------------------------------------------


class TestPosterTile:
    def test_missing_photo_returns_panel_fill(self):
        api = MagicMock()
        api.poster_src.return_value = None
        tile = share_cover._poster_tile(api, None, (60, 90), radius=8)
        assert tile.size == (60, 90)
        assert tile.mode == "RGBA"

    def test_with_photo_returns_correct_size(self):
        api = _fake_api()
        resp = _mock_http_response(_png_bytes(60, 90))
        with patch.object(share_cover._http(), "get", return_value=resp):
            tile = share_cover._poster_tile(api, "http://x.com/p.jpg", (60, 90), radius=8)
        assert tile.size == (60, 90)

    def test_corners_are_masked(self):
        api = MagicMock()
        api.poster_src.return_value = None
        tile = share_cover._poster_tile(api, None, (60, 90), radius=30)
        _, _, _, a = tile.getpixel((0, 0))
        assert a == 0


# ---------------------------------------------------------------------------
# _source_glyph
# ---------------------------------------------------------------------------


class TestSourceGlyph:
    def test_unknown_source_returns_none(self):
        assert share_icons._source_glyph("foobar", 32) is None

    def test_tmdb_source_returns_image(self):
        result = share_icons._source_glyph("tmdb", 32)
        assert result is not None
        assert result.size == (32, 32)

    def test_renar_source_returns_image_when_logo_available(self):
        result = share_icons._source_glyph("renar", 32)
        assert result is not None

    def test_renar_source_exception_returns_none(self):
        bad_b64 = base64.b64encode(b"not-a-valid-png").decode()
        with patch.object(share_icons, "LOGO_B64", bad_b64):
            result = share_icons._source_glyph("renar", 32)
        assert result is None

    def test_renar_source_empty_logo_returns_none(self):
        with patch.object(share_icons, "LOGO_B64", None):
            result = share_icons._source_glyph("renar", 32)
        assert result is None


# ---------------------------------------------------------------------------
# _grade_badge
# ---------------------------------------------------------------------------


class TestGradeBadge:
    def setup_method(self):
        self.canvas, _ = _make_canvas(600, 400)

    def test_no_value_renders_dash(self):
        share_badges._grade_badge(self.canvas, share_badges.GradeBadge(500, 50, share_badges.Grade(None, None), r=36))

    def test_normal_score_renders(self):
        share_badges._grade_badge(self.canvas, share_badges.GradeBadge(500, 50, share_badges.Grade(75, "renar"), r=36))

    def test_score_99_renders_tyrian(self):
        share_badges._grade_badge(self.canvas, share_badges.GradeBadge(500, 50, share_badges.Grade(99, "renar"), r=36))

    def test_score_100_renders_rainbow(self):
        share_badges._grade_badge(self.canvas, share_badges.GradeBadge(500, 50, share_badges.Grade(100, "tmdb"), r=36))

    def test_score_with_no_source(self):
        share_badges._grade_badge(self.canvas, share_badges.GradeBadge(500, 50, share_badges.Grade(85, None), r=36))

    def test_score_with_unknown_source(self):
        share_badges._grade_badge(self.canvas, share_badges.GradeBadge(500, 50, share_badges.Grade(60, "anidb"), r=36))

    def test_float_value_rounded(self):
        share_badges._grade_badge(self.canvas, share_badges.GradeBadge(500, 50, share_badges.Grade(73.7, "tmdb"), r=36))


# ---------------------------------------------------------------------------
# _branding_mark
# ---------------------------------------------------------------------------


class TestBrandingMark:
    def test_does_not_raise(self):
        canvas, _ = _make_canvas(800, 600)
        share_footer._branding_mark(canvas, 780, 580)

    def test_with_scale(self):
        canvas, _ = _make_canvas(800, 600)
        share_footer._branding_mark(canvas, 780, 580, scale=0.5)

    def test_logo_exception_is_handled(self):
        canvas, _ = _make_canvas(800, 600)
        bad_b64 = base64.b64encode(b"not-a-valid-png").decode()
        with patch.object(share_icons, "LOGO_B64", bad_b64):
            share_footer._branding_mark(canvas, 780, 580)

    def test_no_logo_skips_overlay(self):
        canvas, _ = _make_canvas(800, 600)
        with patch.object(share_icons, "LOGO_B64", None):
            share_footer._branding_mark(canvas, 780, 580)


# ---------------------------------------------------------------------------
# _draw_status_suffixed
# ---------------------------------------------------------------------------


class TestDrawStatusSuffixed:
    def setup_method(self):
        self.canvas, self.draw = _make_canvas()
        self.font = share_text._font("semibold", 24)

    def _painted_by(self, status) -> bool:
        before = self.canvas.tobytes()
        share_hero._draw_status_suffixed(
            self.canvas,
            (10, 50),
            share_hero.StatusLine("My Show", status),
            look=share_text.TextLook(self.font, share_palette._FG),
        )
        return self.canvas.tobytes() != before

    def test_no_status_draws_main_text_only(self):
        assert self._painted_by(None)

    def test_with_ended_status(self):
        assert self._painted_by(("Ended", True))

    def test_with_ongoing_status(self):
        assert self._painted_by(("Airing", False))


# ---------------------------------------------------------------------------
# _draw_avatar
# ---------------------------------------------------------------------------


class TestDrawAvatar:
    def setup_method(self):
        self.canvas, _ = _make_canvas(300, 300)
        self.api = MagicMock()
        self.api.poster_src.return_value = None

    def test_no_avatar_url_uses_initial(self):
        share_avatar._draw_avatar(
            self.canvas, self.api, share_avatar.Avatar(None, "Alice", None), spot=share_marks.Circle(100, 100, 30)
        )

    def test_with_ring_color(self):
        share_avatar._draw_avatar(
            self.canvas, self.api, share_avatar.Avatar(None, "Bob", "#ff8019"), spot=share_marks.Circle(100, 100, 30)
        )

    def test_with_photo(self):
        api = _fake_api()
        resp = _mock_http_response(_png_bytes(120, 120))
        with patch.object(share_cover._http(), "get", return_value=resp):
            share_avatar._draw_avatar(
                self.canvas,
                api,
                share_avatar.Avatar("http://x.com/av.jpg", "Carol", None),
                spot=share_marks.Circle(100, 100, 30),
            )

    def test_empty_author_name_uses_question_mark(self):
        share_avatar._draw_avatar(
            self.canvas, self.api, share_avatar.Avatar(None, "", None), spot=share_marks.Circle(100, 100, 30)
        )


# ---------------------------------------------------------------------------
# _draw_badge_glyph
# ---------------------------------------------------------------------------


class TestDrawBadgeGlyph:
    def test_premium_badge_does_not_raise(self):
        canvas, _ = _make_canvas(200, 200)
        share_marks._draw_badge_glyph(canvas, share_marks.Circle(100, 100, 20), "premium")

    def test_verified_badge_does_not_raise(self):
        canvas, _ = _make_canvas(200, 200)
        share_marks._draw_badge_glyph(canvas, share_marks.Circle(100, 100, 20), "verified")


# ---------------------------------------------------------------------------
# _mini_grade_pill
# ---------------------------------------------------------------------------


class TestMiniGradePill:
    def setup_method(self):
        self.canvas, self.draw = _make_canvas(400, 200)

    def test_normal_score_returns_positive_width(self):
        w = share_badges._mini_grade_pill(self.canvas, self.draw, share_badges.MiniGrade(200, 80, 75, 28))
        assert w > 0

    def test_score_100_returns_positive_width(self):
        w = share_badges._mini_grade_pill(self.canvas, self.draw, share_badges.MiniGrade(200, 80, 100, 28))
        assert w > 0

    def test_score_99_renders_tyrian(self):
        w = share_badges._mini_grade_pill(self.canvas, self.draw, share_badges.MiniGrade(200, 80, 99, 28))
        assert w > 0

    def test_score_clamped_below_zero(self):
        w = share_badges._mini_grade_pill(self.canvas, self.draw, share_badges.MiniGrade(200, 80, -10, 28))
        assert w > 0


# ---------------------------------------------------------------------------
# _draw_seen_glyph
# ---------------------------------------------------------------------------


class TestDrawSeenGlyph:
    def test_does_not_raise(self):
        canvas, _ = _make_canvas(200, 200)
        share_marks._draw_seen_glyph(canvas, share_marks.Circle(100, 100, 12))


# ---------------------------------------------------------------------------
# _reaction_pill
# ---------------------------------------------------------------------------


class TestReactionPill:
    def setup_method(self):
        self.canvas, self.draw = _make_canvas(400, 200)

    def test_up_returns_positive_width(self):
        w = share_icons._reaction_pill(self.canvas, self.draw, share_icons.Reaction(10, 100, "up", 42))
        assert w > 0

    def test_down_returns_positive_width(self):
        w = share_icons._reaction_pill(self.canvas, self.draw, share_icons.Reaction(10, 100, "down", 7))
        assert w > 0

    def test_zero_count_renders_zero(self):
        w = share_icons._reaction_pill(self.canvas, self.draw, share_icons.Reaction(10, 100, "up", 0))
        assert w > 0


# ---------------------------------------------------------------------------
# build_title_card
# ---------------------------------------------------------------------------


class TestBuildTitleCard:
    def setup_method(self):
        self.api = MagicMock()
        self.api.poster_src.return_value = None

    def test_basic_film_card(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_title_cards.build_title_card(
            self.api,
            share_title_cards.TitleCard(
                title="Blade Runner 2049",
                poster_url=None,
                backdrop_url=None,
                year=2017,
                rating=82,
                rating_source="renar",
                kind="Film",
            ),
        )
        share_files._cache_dir = None
        assert path.exists()
        assert path.suffix == ".png"

    def test_status_ended_true_gives_red(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_title_cards.build_title_card(
            self.api,
            share_title_cards.TitleCard(
                title="Breaking Bad",
                poster_url=None,
                backdrop_url=None,
                year=2008,
                rating=97,
                rating_source="tmdb",
                kind="TV Show",
                show_ended=True,
            ),
        )
        share_files._cache_dir = None
        assert path.exists()

    def test_status_ended_false_gives_green(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_title_cards.build_title_card(
            self.api,
            share_title_cards.TitleCard(
                title="Ongoing Show",
                poster_url=None,
                backdrop_url=None,
                year=2020,
                rating=70,
                rating_source="renar",
                kind="TV Show",
                show_ended=False,
            ),
        )
        share_files._cache_dir = None
        assert path.exists()

    def test_episode_card_with_status_aired(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_title_cards.build_title_card(
            self.api,
            share_title_cards.TitleCard(
                title="Pilot",
                poster_url=None,
                backdrop_url=None,
                air_date="2020-09-01",
                rating=88,
                rating_source="renar",
                kind="Episode",
                show_name="My Show",
                show_status=("Airing", False),
                episode_label="1×01",
                extra_meta=["Aired"],
                episode_status_kind="aired",
            ),
        )
        share_files._cache_dir = None
        assert path.exists()

    def test_episode_card_with_status_unaired(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_title_cards.build_title_card(
            self.api,
            share_title_cards.TitleCard(
                title="Next Episode",
                poster_url=None,
                backdrop_url=None,
                air_date="2025-12-01",
                rating=None,
                rating_source=None,
                kind="Episode",
                show_name="My Show",
                episode_label="2×01",
                episode_status_kind="unaired",
            ),
        )
        share_files._cache_dir = None
        assert path.exists()

    def test_no_status_color_when_both_none(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_title_cards.build_title_card(
            self.api,
            share_title_cards.TitleCard(
                title="A Film",
                poster_url=None,
                backdrop_url=None,
                rating=None,
                rating_source=None,
            ),
        )
        share_files._cache_dir = None
        assert path.exists()

    def test_output_is_valid_png(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_title_cards.build_title_card(
            self.api,
            share_title_cards.TitleCard(
                title="Test",
                poster_url=None,
                backdrop_url=None,
            ),
        )
        share_files._cache_dir = None
        Image, _, _, _ = share_canvas._pil()
        img = Image.open(path)
        assert img.size == (share_palette._CARD_W, share_palette._CARD_H)


# ---------------------------------------------------------------------------
# build_season_card
# ---------------------------------------------------------------------------


class TestBuildSeasonCard:
    def setup_method(self):
        self.api = MagicMock()
        self.api.poster_src.return_value = None

    def test_basic_season_card(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_title_cards.build_season_card(
            self.api,
            share_title_cards.SeasonCard(
                season_label="Season",
                show_title="Breaking Bad",
                season_title="Season 3",
                meta="13 episodes",
            ),
        )
        share_files._cache_dir = None
        assert path.exists()

    def test_season_status_airing(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_title_cards.build_season_card(
            self.api,
            share_title_cards.SeasonCard(
                season_label="Season",
                show_title="My Show",
                season_title="Season 1",
                season_status_kind="airing",
                show_status=("Airing", False),
            ),
        )
        share_files._cache_dir = None
        assert path.exists()

    def test_season_status_aired(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_title_cards.build_season_card(
            self.api,
            share_title_cards.SeasonCard(
                season_label="Season",
                show_title="My Show",
                season_title="Season 2",
                season_status_kind="aired",
            ),
        )
        share_files._cache_dir = None
        assert path.exists()

    def test_season_status_unaired(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_title_cards.build_season_card(
            self.api,
            share_title_cards.SeasonCard(
                season_label="Season",
                show_title="Future Show",
                season_title="Season 1",
                season_status_kind="unaired",
                extra_meta=["Coming 2026"],
            ),
        )
        share_files._cache_dir = None
        assert path.exists()

    def test_season_status_unknown_is_none(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_title_cards.build_season_card(
            self.api,
            share_title_cards.SeasonCard(
                season_label="Season",
                show_title="Some Show",
                season_title="Season 4",
                season_status_kind=None,
            ),
        )
        share_files._cache_dir = None
        assert path.exists()


# ---------------------------------------------------------------------------
# build_comment_card
# ---------------------------------------------------------------------------


class TestBuildCommentCard:
    def setup_method(self):
        self.api = MagicMock()
        self.api.poster_src.return_value = None

    def test_basic_comment_card(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_comment.build_comment_card(
            self.api,
            share_comment_layout.CommentCard(
                title="Blade Runner 2049",
                poster_url=None,
                comment_text="Absolutely stunning visuals and a deeply contemplative narrative.",
                author_name="alice",
            ),
        )
        share_files._cache_dir = None
        assert path.exists()
        assert path.suffix == ".png"

    def test_comment_card_with_all_fields(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_comment.build_comment_card(
            self.api,
            share_comment_layout.CommentCard(
                title="Pilot",
                poster_url=None,
                comment_text="Great opening. Sets up the story beautifully.",
                author_name="bob",
                author_avatar=None,
                author_ring_color="#ff8019",
                author_name_color="#88c070",
                author_badge="premium",
                author_seen=True,
                author_rating=85,
                created_at="Aug 28, 2026",
                likes=42,
                dislikes=3,
                kind="Episode",
                show_title="My Show",
                episode_label="1×01",
            ),
        )
        share_files._cache_dir = None
        assert path.exists()

    def test_comment_card_verified_badge(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_comment.build_comment_card(
            self.api,
            share_comment_layout.CommentCard(
                title="A Film",
                poster_url=None,
                comment_text="Short review.",
                author_name="carol",
                author_badge="verified",
                author_seen=False,
                author_rating=None,
            ),
        )
        share_files._cache_dir = None
        assert path.exists()

    def test_comment_card_episode_without_show_title(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_comment.build_comment_card(
            self.api,
            share_comment_layout.CommentCard(
                title="Episode Name",
                poster_url=None,
                comment_text="Nice.",
                author_name="dave",
                kind="Episode",
                episode_label="2×05",
                show_title=None,
            ),
        )
        share_files._cache_dir = None
        assert path.exists()

    def test_comment_card_halo_name_color(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_comment.build_comment_card(
            self.api,
            share_comment_layout.CommentCard(
                title="Film",
                poster_url=None,
                comment_text="Text",
                author_name="eve",
                author_name_color="#282828",
            ),
        )
        share_files._cache_dir = None
        assert path.exists()

    def test_comment_card_output_is_valid_png(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_comment.build_comment_card(
            self.api,
            share_comment_layout.CommentCard(
                title="Check",
                poster_url=None,
                comment_text="Some words here.",
                author_name="frank",
                likes=10,
                dislikes=2,
            ),
        )
        share_files._cache_dir = None
        Image, _, _, _ = share_canvas._pil()
        img = Image.open(path)
        assert img.mode == "RGB"
        w, h = img.size
        assert w > 0 and h > 0

    def test_comment_card_rating_100(self, tmp_path):
        share_files.init(str(tmp_path))
        path = share_comment.build_comment_card(
            self.api,
            share_comment_layout.CommentCard(
                title="Perfect Film",
                poster_url=None,
                comment_text="A masterpiece.",
                author_name="grace",
                author_rating=100,
                author_seen=True,
            ),
        )
        share_files._cache_dir = None
        assert path.exists()


class TestSeasonCardGrade:
    """The season card shows the viewer's own season grade as its badge,
    and no badge at all while the season is ungraded."""

    def setup_method(self):
        self.api = MagicMock()
        self.api.poster_src.return_value = None

    def _card(self, tmp_path, **kwargs):
        share_files.init(str(tmp_path))
        try:
            path = share_title_cards.build_season_card(
                self.api,
                share_title_cards.SeasonCard(
                    season_label="Season",
                    show_title="Dark",
                    season_title="Season 1",
                    **kwargs,
                ),
            )
        finally:
            share_files._cache_dir = None
        Image, _, _, _ = share_canvas._pil()
        return Image.open(path).convert("RGB")

    def test_graded_card_differs_from_ungraded_only_by_the_badge(self, tmp_path):
        from PIL import ImageChops

        plain = self._card(tmp_path)
        graded = self._card(tmp_path, rating=88)
        box = ImageChops.difference(plain, graded).getbbox()
        assert box is not None  # a badge was drawn
        left, top, right, bottom = box
        # confined to the top-right corner, where every card's badge sits
        assert left > plain.width // 2
        assert bottom < plain.height // 2

    def test_ungraded_card_has_no_badge(self, tmp_path):
        from PIL import ImageChops

        assert ImageChops.difference(self._card(tmp_path), self._card(tmp_path, rating=None)).getbbox() is None

    def test_badge_is_score_colored(self, tmp_path):
        """A low and a high grade draw differently colored badges."""
        from PIL import ImageChops

        assert ImageChops.difference(self._card(tmp_path, rating=10), self._card(tmp_path, rating=95)).getbbox()


class TestCardFiles:
    def test_two_cards_never_share_a_file(self, tmp_path):
        with (
            patch.object(share_files, "_cache_dir", tmp_path),
            patch.object(share_files.time, "time", return_value=1.0),
        ):
            assert share_files._new_card_path("grid") != share_files._new_card_path("grid")

    def test_old_cards_are_deleted_and_recent_ones_kept(self, tmp_path):
        old, recent = tmp_path / "title-1.png", tmp_path / "title-2.png"
        for card in (old, recent):
            card.write_bytes(b"png")
        os.utime(old, (1, 1))
        with patch.object(share_files, "_cache_dir", tmp_path):
            share_files._new_card_path("title")
        assert not old.exists() and recent.exists()

    def test_a_card_that_cannot_be_deleted_is_logged(self, tmp_path, caplog):
        card = tmp_path / "title-1.png"
        card.write_bytes(b"png")
        os.utime(card, (1, 1))
        with patch.object(share_files.Path, "unlink", side_effect=PermissionError):
            share_files._delete_old_cards(tmp_path)
        assert "could not delete the old share card" in caplog.text


class TestNeutralAvatarRing:
    def _ring_edge(self, ring_color):
        canvas, _ = _make_canvas(200, 200)
        share_avatar._draw_avatar(
            canvas, MagicMock(), share_avatar.Avatar(None, "A", ring_color), spot=share_marks.Circle(100, 100, 50)
        )
        return max(min(canvas.getpixel((x, 100))[:3]) for x in range(50, 53))

    def test_a_black_ring_is_outlined_on_the_dark_card(self):
        assert self._ring_edge("#000000") > 90
        assert self._ring_edge("#d65d0e") < 60


def test_the_cover_client_is_built_once_with_the_shared_tls_context(monkeypatch):
    from api_client import _tls_context

    monkeypatch.setattr(share_cover, "_client", None)
    built = []

    def fake_new_http_client(**kwargs):
        built.append(kwargs)
        return MagicMock(name="client")

    monkeypatch.setattr(share_cover, "new_http_client", fake_new_http_client)
    first = share_cover._http()
    assert share_cover._http() is first
    assert len(built) == 1
    assert built[0]["verify"] is _tls_context()
