#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:58:28.633479
Revised: 2026/12/13 23:13:45.308512

Tests for the pure geometry/color math in views/title/rating_widget.py —
the arc gauge's coordinate conversions and the score-to-color banding. Also
covers build_rating_gauge (apply_typed / _update / on_pan / on_tap callbacks),
mini_arc_badge (value=None, source variants), and compact_rating_chip (v=100
rainbow, tyrian, tooltip variants). No real Flutter runtime needed: callbacks
are called directly with fake event objects.
"""

import math
from types import SimpleNamespace

import flet as ft
import flet.canvas as cv
import pytest

from views.title.rating_widget import (
    _SCORE_BANDS,
    _arc_point,
    _score_color,
    _translucent,
    _value_from_pointer,
    build_rating_gauge,
    clamp_rating,
    compact_rating_chip,
    make_rating_arc_shapes,
    mini_arc_badge,
    rating_from_text,
)


class _Page:
    """Proper class (not SimpleNamespace) so branding.logo() can weakref it."""


def fake_page(theme_mode: ft.ThemeMode = ft.ThemeMode.DARK) -> _Page:
    page = _Page()
    page._renar_lang = "en"
    page.theme_mode = theme_mode
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None))
    page.navigate = lambda route: None
    return page


class TestClampRating:
    def test_none_stays_none(self):
        assert clamp_rating(None) is None

    def test_in_range_value_rounds_to_int(self):
        assert clamp_rating(57.4) == 57
        assert clamp_rating(57.6) == 58

    def test_below_one_clamps_to_one(self):
        assert clamp_rating(0) == 1
        assert clamp_rating(-50) == 1

    def test_above_hundred_clamps_to_hundred(self):
        assert clamp_rating(101) == 100
        assert clamp_rating(9999) == 100

    def test_boundary_values_pass_through(self):
        assert clamp_rating(1) == 1
        assert clamp_rating(100) == 100


class TestArcPoint:
    def test_value_zero_is_left_endpoint(self):
        x, y = _arc_point(0, 0, 10, 0)
        assert x == pytest.approx(-10, abs=1e-9)
        assert y == pytest.approx(0, abs=1e-9)

    def test_value_hundred_is_right_endpoint(self):
        x, y = _arc_point(0, 0, 10, 100)
        assert x == pytest.approx(10, abs=1e-9)
        assert y == pytest.approx(0, abs=1e-9)

    def test_value_fifty_is_top_of_arc(self):
        x, y = _arc_point(0, 0, 10, 50)
        assert x == pytest.approx(0, abs=1e-9)
        assert y == pytest.approx(-10, abs=1e-9)  # canvas y-down: "up" is negative

    def test_respects_centre_offset(self):
        x, y = _arc_point(100, 200, 10, 0)
        assert x == pytest.approx(90, abs=1e-9)
        assert y == pytest.approx(200, abs=1e-9)


class TestValueFromPointer:
    def test_pointer_at_left_endpoint_is_one(self):
        assert _value_from_pointer(0, 0, -10, 0) == 1

    def test_pointer_at_right_endpoint_is_hundred(self):
        assert _value_from_pointer(0, 0, 10, 0) == 100

    def test_pointer_at_top_is_fifty(self):
        assert _value_from_pointer(0, 0, 0, -10) == 50

    def test_pointer_below_baseline_right_side_clamps_to_hundred(self):
        assert _value_from_pointer(0, 0, 5, 10) == 100

    def test_pointer_below_baseline_left_side_clamps_to_one(self):
        assert _value_from_pointer(0, 0, -5, 10) == 1

    def test_round_trips_through_arc_point(self):
        for v in (1, 25, 50, 75, 100):
            x, y = _arc_point(0, 0, 50, v)
            assert _value_from_pointer(0, 0, x, y) == v


class TestScoreColor:
    def test_band_ceilings_are_inclusive(self):
        for ceiling, color in _SCORE_BANDS:
            assert _score_color(ceiling) == color

    def test_one_above_a_ceiling_is_the_next_band(self):
        for i in range(len(_SCORE_BANDS) - 1):
            ceiling, _color = _SCORE_BANDS[i]
            next_color = _SCORE_BANDS[i + 1][1]
            assert _score_color(ceiling + 1) == next_color

    def test_value_past_every_band_falls_back_to_the_last(self):
        assert _score_color(1000) == _SCORE_BANDS[-1][1]

    def test_zero_falls_in_the_first_band(self):
        assert _score_color(0) == _SCORE_BANDS[0][1]


class TestTranslucent:
    def test_returns_a_color_string_different_from_the_input(self):
        result = _translucent("#ff0000")
        assert isinstance(result, str)
        assert result != "#ff0000"


class TestMakeRatingArcShapes:
    def test_none_rating_returns_track_only(self):
        shapes = make_rating_arc_shapes(None)
        assert len(shapes) == 1
        assert isinstance(shapes[0], cv.Arc)

    def test_rated_value_adds_a_progress_arc(self):
        shapes = make_rating_arc_shapes(75)
        assert len(shapes) == 2
        assert all(isinstance(s, cv.Arc) for s in shapes)

    def test_out_of_range_rating_gets_clamped_before_drawing(self):
        # Must not raise, and must draw the same as the clamped value.
        low = make_rating_arc_shapes(-10)
        one = make_rating_arc_shapes(1)
        assert low[1].sweep_angle == pytest.approx(one[1].sweep_angle)

        high = make_rating_arc_shapes(500)
        hundred = make_rating_arc_shapes(100)
        assert high[1].sweep_angle == pytest.approx(hundred[1].sweep_angle)

    def test_progress_sweep_is_proportional_to_value(self):
        shapes = make_rating_arc_shapes(50)
        assert shapes[1].sweep_angle == pytest.approx(math.pi / 2)


class TestBuildRatingGauge:
    """build_rating_gauge callbacks require calling stack.update() which in
    turn needs the control to be attached to a real Flet page. We patch
    BaseControl.update to a no-op so we can exercise the closure logic
    (apply_typed / _update / on_pan / on_tap) without a live renderer."""

    def _make_gauge(self, initial=50):
        from unittest.mock import patch

        page = fake_page()
        received = []
        with patch("flet.controls.base_control.BaseControl.update"):
            gauge = build_rating_gauge(page, initial, lambda v: received.append(v))
        return gauge, received, page

    def test_returns_a_stack_control(self):
        page = fake_page()
        with __import__("unittest.mock", fromlist=["patch"]).patch("flet.controls.base_control.BaseControl.update"):
            gauge = build_rating_gauge(page, 50, lambda v: None)
        assert isinstance(gauge, ft.Stack)

    def test_initial_value_none_defaults_to_70_in_field(self):
        from unittest.mock import patch

        page = fake_page()
        with patch("flet.controls.base_control.BaseControl.update"):
            gauge = build_rating_gauge(page, None, lambda v: None)
        value_field = gauge.controls[1].content.controls[0]
        assert value_field.value == "70"

    def _value_field(self, gauge):
        return gauge.controls[1].content.controls[0]

    def test_apply_typed_digit_fires_on_change(self):
        from unittest.mock import patch

        page = fake_page()
        received = []
        with patch("flet.controls.base_control.BaseControl.update"):
            gauge = build_rating_gauge(page, 50, lambda v: received.append(v))
            vf = self._value_field(gauge)
            vf.value = "80"
            vf.on_submit(SimpleNamespace(control=vf))
        assert 80 in received

    def test_apply_typed_non_digit_resets_field_to_current_value(self):
        from unittest.mock import patch

        page = fake_page()
        with patch("flet.controls.base_control.BaseControl.update"):
            gauge = build_rating_gauge(page, 50, lambda v: None)
            vf = self._value_field(gauge)
            vf.value = "abc"
            vf.on_submit(SimpleNamespace(control=vf))
        assert vf.value == "50"

    def test_apply_typed_above_100_clamps_to_100(self):
        from unittest.mock import patch

        page = fake_page()
        received = []
        with patch("flet.controls.base_control.BaseControl.update"):
            gauge = build_rating_gauge(page, 50, lambda v: received.append(v))
            vf = self._value_field(gauge)
            vf.value = "999"
            vf.on_submit(SimpleNamespace(control=vf))
        assert 100 in received

    def test_update_same_value_is_noop_no_on_change_called(self):
        from unittest.mock import patch

        page = fake_page()
        received = []
        with patch("flet.controls.base_control.BaseControl.update"):
            gauge = build_rating_gauge(page, 50, lambda v: received.append(v))
            vf = self._value_field(gauge)
            vf.value = "50"
            vf.on_submit(SimpleNamespace(control=vf))
        assert received == []

    def test_on_pan_update_fires_on_change(self):
        from unittest.mock import patch

        page = fake_page()
        received = []
        with patch("flet.controls.base_control.BaseControl.update"):
            gauge = build_rating_gauge(page, 50, lambda v: received.append(v))
            gesture = gauge.controls[0]
            gesture.on_pan_update(SimpleNamespace(local_position=SimpleNamespace(x=300, y=128)))
        assert len(received) > 0

    def test_on_tap_fires_on_change(self):
        from unittest.mock import patch

        page = fake_page()
        received = []
        with patch("flet.controls.base_control.BaseControl.update"):
            gauge = build_rating_gauge(page, 50, lambda v: received.append(v))
            gesture = gauge.controls[0]
            gesture.on_tap(SimpleNamespace(local_position=SimpleNamespace(x=300, y=128)))
        assert len(received) > 0

    def test_the_number_counts_while_it_is_typed(self):
        """Regression: it only counted on blur or submit, so on a phone Save
        stored the old rating."""
        from unittest.mock import patch

        received = []
        with patch("flet.controls.base_control.BaseControl.update"):
            gauge = build_rating_gauge(fake_page(), 70, received.append)
            vf = self._value_field(gauge)
            for typed in ("", "8", "85", "850", "x"):
                vf.value = typed
                vf.on_change(SimpleNamespace(control=vf))
                assert vf.value == typed, "the text is left alone while typing"
        assert received == [8, 85, 100]

    def test_on_blur_also_fires_on_change(self):
        from unittest.mock import patch

        page = fake_page()
        received = []
        with patch("flet.controls.base_control.BaseControl.update"):
            gauge = build_rating_gauge(page, 50, lambda v: received.append(v))
            vf = self._value_field(gauge)
            vf.value = "77"
            vf.on_blur(SimpleNamespace(control=vf))
        assert 77 in received


class TestMiniArcBadge:
    def test_none_value_returns_empty_container(self):
        page = fake_page()
        result = mini_arc_badge(page, None)
        assert isinstance(result, ft.Container)
        assert result.content is None

    def test_valued_without_source_returns_stack(self):
        page = fake_page()
        result = mini_arc_badge(page, 75)
        assert isinstance(result, ft.Stack)

    def test_source_overall_returns_column(self):
        page = fake_page()
        result = mini_arc_badge(page, 75, source="overall")
        assert isinstance(result, ft.Column)

    def test_source_renar_returns_column(self):
        page = fake_page()
        result = mini_arc_badge(page, 75, source="renar")
        assert isinstance(result, ft.Column)

    def test_source_tmdb_returns_column(self):
        page = fake_page()
        result = mini_arc_badge(page, 75, source="tmdb")
        assert isinstance(result, ft.Column)

    def test_unknown_source_returns_column_with_empty_fallback(self):
        page = fake_page()
        result = mini_arc_badge(page, 50, source="unknown_src")
        assert isinstance(result, ft.Column)

    def test_tooltip_wraps_result_in_container(self):
        page = fake_page()
        result = mini_arc_badge(page, 50, tooltip="50 ratings")
        assert isinstance(result, ft.Container)
        assert result.tooltip == "50 ratings"


class TestCompactRatingChip:
    def test_normal_value_returns_container(self):
        page = fake_page()
        result = compact_rating_chip(page, 75)
        assert isinstance(result, ft.Container)

    def test_value_100_uses_gradient(self):
        page = fake_page()
        chip_container = compact_rating_chip(page, 100)
        assert chip_container.gradient is not None

    def test_value_100_with_tooltip_wraps_in_outer_container(self):
        page = fake_page()
        result = compact_rating_chip(page, 100, tooltip="Perfect score")
        assert isinstance(result, ft.Container)
        assert result.tooltip == "Perfect score"

    def test_tyrian_value_99_uses_high_opacity(self):
        page = fake_page()
        result = compact_rating_chip(page, 99)
        assert result.bgcolor is not None

    def test_tooltip_wraps_chip_in_container(self):
        page = fake_page()
        result = compact_rating_chip(page, 75, tooltip="TMDB rating")
        assert result.tooltip == "TMDB rating"

    def test_light_theme_uses_black_text(self):
        page = fake_page(ft.ThemeMode.LIGHT)
        chip = compact_rating_chip(page, 50)
        assert chip.content.color == ft.Colors.BLACK

    def test_dark_theme_uses_white_text(self):
        page = fake_page(ft.ThemeMode.DARK)
        chip = compact_rating_chip(page, 50)
        assert chip.content.color == ft.Colors.WHITE


class TestCompactChipFollowsTheSystemTheme:
    def test_system_theme_with_a_light_os_uses_black_text(self):
        page = fake_page(ft.ThemeMode.SYSTEM)
        page.platform_brightness = ft.Brightness.LIGHT
        chip = compact_rating_chip(page, 50)
        assert chip.content.color == ft.Colors.BLACK

    def test_system_theme_with_a_dark_os_uses_white_text(self):
        page = fake_page(ft.ThemeMode.SYSTEM)
        page.platform_brightness = ft.Brightness.DARK
        chip = compact_rating_chip(page, 50)
        assert chip.content.color == ft.Colors.WHITE


class TestRatingFromText:
    @pytest.mark.parametrize(("text", "expected"), [("42", 42), ("1", 1), ("100", 100), (" 75 ", 75)])
    def test_a_number_in_range_is_kept(self, text, expected):
        assert rating_from_text(text) == expected

    @pytest.mark.parametrize(("text", "expected"), [("0", 1), ("000", 1), ("250", 100), ("999", 100)])
    def test_a_number_out_of_range_is_clamped_to_the_gauge(self, text, expected):
        assert rating_from_text(text) == expected

    @pytest.mark.parametrize("text", ["", "   ", None, "abc", "4.5", "-3", "²", "٣", "½"])
    def test_text_that_is_no_number_gives_none(self, text):
        assert rating_from_text(text) is None


class TestGaugeFieldSink:
    def test_the_sink_receives_the_text_field_showing_the_value(self):
        received = []
        build_rating_gauge(fake_page(), 50, lambda v: None, field_sink=received.append)
        assert len(received) == 1
        assert isinstance(received[0], ft.TextField)
        assert received[0].value == "50"
