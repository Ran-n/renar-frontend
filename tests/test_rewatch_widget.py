#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 18:06:30.242926
Revised: 2026/08/19 12:15:34.951578

Tests for the pure helpers in views/title/rewatch_widget.py: the tally-mark
icon's outline/filled color switch and the raw-timestamp trim.
"""

import flet as ft
import flet.canvas as cv

from views.title.rewatch_widget import _format_watched_at, make_rewatch_arc_shapes


class TestMakeRewatchArcShapes:
    def test_zero_count_uses_the_muted_color(self):
        shapes = make_rewatch_arc_shapes(0)
        assert all(s.paint.color == ft.Colors.ON_SURFACE_VARIANT for s in shapes)

    def test_positive_count_uses_the_accent_color(self):
        shapes = make_rewatch_arc_shapes(3)
        assert all(s.paint.color == ft.Colors.PRIMARY for s in shapes)

    def test_always_returns_three_line_segments(self):
        assert len(make_rewatch_arc_shapes(1)) == 3
        assert all(isinstance(s, cv.Line) for s in make_rewatch_arc_shapes(1))


class TestFormatWatchedAt:
    def test_trims_seconds_and_replaces_t_with_space(self):
        assert _format_watched_at("2026-08-18T14:33:20.294880") == "2026-08-18 14:33"

    def test_already_minute_precision_timestamp_passes_through(self):
        assert _format_watched_at("2026-08-18T14:33") == "2026-08-18 14:33"
