#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 18:02:45.563935
Revised: 2026/08/19 12:15:34.479013

Tests for the pure layout-budget and label helpers in views/home/home_view.py.
"""

from types import SimpleNamespace

from views.home.home_view import _visible_row_count, next_episode_label


def fake_page(height):
    return SimpleNamespace(height=height)


class TestVisibleRowCount:
    def test_default_height_with_hero(self):
        assert _visible_row_count(fake_page(850), hero_enabled=True) == 4

    def test_default_height_without_hero(self):
        assert _visible_row_count(fake_page(850), hero_enabled=False) == 7

    def test_none_height_falls_back_to_850(self):
        assert _visible_row_count(fake_page(None), hero_enabled=True) == _visible_row_count(
            fake_page(850), hero_enabled=True
        )

    def test_tiny_screen_with_hero_clamps_to_zero_not_negative(self):
        assert _visible_row_count(fake_page(100), hero_enabled=True) == 0

    def test_tiny_screen_without_hero_clamps_to_one_minimum(self):
        assert _visible_row_count(fake_page(100), hero_enabled=False) == 1

    def test_huge_screen_with_hero_clamps_to_max_fetch_minus_one(self):
        assert _visible_row_count(fake_page(100_000), hero_enabled=True) == 19

    def test_huge_screen_without_hero_clamps_to_max_fetch(self):
        assert _visible_row_count(fake_page(100_000), hero_enabled=False) == 20

    def test_taller_screen_never_shows_fewer_rows(self):
        short = _visible_row_count(fake_page(700), hero_enabled=False)
        tall = _visible_row_count(fake_page(1200), hero_enabled=False)
        assert tall >= short


class TestNextEpisodeLabel:
    def test_missing_season_returns_none(self):
        assert next_episode_label({"next_episode": 5}, "literal", page=None) is None

    def test_missing_episode_returns_none(self):
        assert next_episode_label({"next_season": 2}, "literal", page=None) is None

    def test_empty_item_returns_none(self):
        assert next_episode_label({}, "literal", page=None) is None

    def test_present_season_and_episode_formats_the_label(self):
        item = {"next_season": 2, "next_episode": 5}
        assert next_episode_label(item, "literal", page=None) == "S02E05"
