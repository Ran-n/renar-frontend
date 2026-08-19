#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 18:03:13.966228
Revised: 2026/08/19 12:15:35.407527

Tests for the pure pixel-to-Alignment-fraction conversion in
views/auth/welcome_view.py.
"""

import pytest

from views.auth.welcome_view import _spot_alignment


class TestSpotAlignment:
    def test_top_left_corner_is_minus_one_minus_one(self):
        a = _spot_alignment(0, 0, 1000, 800)
        assert a.x == pytest.approx(-1.0)
        assert a.y == pytest.approx(-1.0)

    def test_bottom_right_corner_is_one_one(self):
        a = _spot_alignment(1000, 800, 1000, 800)
        assert a.x == pytest.approx(1.0)
        assert a.y == pytest.approx(1.0)

    def test_center_is_zero_zero(self):
        a = _spot_alignment(500, 400, 1000, 800)
        assert a.x == pytest.approx(0.0)
        assert a.y == pytest.approx(0.0)

    def test_target_outside_the_page_clamps_to_the_edge(self):
        a = _spot_alignment(-500, 2000, 1000, 800)
        assert a.x == pytest.approx(-1.0)
        assert a.y == pytest.approx(1.0)
