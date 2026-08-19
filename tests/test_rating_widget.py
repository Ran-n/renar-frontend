#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:58:28.633479
Revised: 2026/08/19 12:15:34.860380

Tests for the pure geometry/color math in views/title/rating_widget.py —
the arc gauge's coordinate conversions and the score-to-color banding. No
Flet page needed: these are plain functions over numbers and color strings,
independent of any control tree.
"""

import math

import flet.canvas as cv
import pytest

from views.title.rating_widget import (
    _SCORE_BANDS,
    _arc_point,
    _score_color,
    _translucent,
    _value_from_pointer,
    clamp_rating,
    make_rating_arc_shapes,
)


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
