#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/15 17:38:22.479575
Revised: 2026/08/15 17:38:54.347438

Tests for share_image.py pure utility functions: colour helpers, text-wrap
logic and the score-band mapper. These functions have no Flet or network
dependency, so they run cheaply in the test suite without Pillow installed
(the lazy _pil() import is never triggered here).
"""

import share_image


def test_hex_to_rgb_basic():
    assert share_image._hex_to_rgb("#ff8019") == (255, 128, 25)
    assert share_image._hex_to_rgb("000000") == (0, 0, 0)
    assert share_image._hex_to_rgb("#ffffff") == (255, 255, 255)


def test_hex_to_rgb_mixed_case():
    assert share_image._hex_to_rgb("#AABBCC") == (170, 187, 204)
    assert share_image._hex_to_rgb("#aAbBcC") == (170, 187, 204)


def test_score_color_low_scores():
    # 0–24 → _GARNET
    assert share_image._score_color(0) == share_image._GARNET
    assert share_image._score_color(24) == share_image._GARNET


def test_score_color_mid_scores():
    # 25–49 → red
    red = (244, 67, 54)
    assert share_image._score_color(25) == red
    assert share_image._score_color(49) == red


def test_score_color_good_scores():
    # 70–79 → green
    green = (76, 175, 80)
    assert share_image._score_color(70) == green
    assert share_image._score_color(79) == green


def test_score_color_top_band():
    # 90–98 → purple
    purple = (156, 39, 176)
    assert share_image._score_color(90) == purple
    assert share_image._score_color(98) == purple


def test_score_color_tyrian():
    # 99 → tyrian purple
    assert share_image._score_color(99) == share_image._TYRIAN_PURPLE


def test_score_color_above_100_falls_to_last_band():
    # values above the last ceiling (99) fall through to the last band
    assert share_image._score_color(100) == share_image._SCORE_BANDS[-1][1]
    assert share_image._score_color(200) == share_image._SCORE_BANDS[-1][1]


def test_text_on_light_fill():
    # light fill → near-black text
    near_black = (28, 24, 20)
    assert share_image._text_on((255, 255, 255)) == near_black
    assert share_image._text_on((251, 192, 45)) == near_black  # yellow band


def test_text_on_dark_fill():
    # dark fill → cream _FG text
    assert share_image._text_on((0, 0, 0)) == share_image._FG
    assert share_image._text_on((13, 37, 63)) == share_image._FG  # TMDB navy
