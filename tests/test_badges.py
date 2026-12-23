#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 16:12:02.168732
Revised: 2026/12/23 16:26:58.243337

The words of the badges: names, tiers, reasons and the streak line, in every
language, and one shelf entry per badge.
"""

import pytest

import badges
from i18n.translations import TRANSLATIONS


def _badge(code: str = "binge", tier: int = 1, **fields) -> dict:
    return {"id": tier, "code": code, "tier": tier, "count": 5, "title": None} | fields


def _same(text: str) -> str:
    return text


def test_every_badge_has_its_name_and_reasons_translated():
    phrases = {*badges.NAMES.values(), *(s for pair in badges._REASONS.values() for s in pair)}
    for lang, table in TRANSLATIONS.items():
        assert phrases <= table.keys(), lang


@pytest.mark.parametrize(
    ("badge", "text"),
    [
        (_badge("on_air", count=10), "10 episodes within a day of airing"),
        (_badge("premiere_night", count=1), "A season premiere within a day of airing"),
        (_badge("daily_streak", tier=30, count=30), "30 days in a row"),
    ],
)
def test_the_reason_says_what_it_took(badge, text):
    assert badges.reason(badge, _same) == text


def test_a_badge_newer_than_the_app_still_reads_well():
    unknown = _badge("long_haul")
    assert badges.name(unknown, _same) == "Long haul"
    assert badges.reason(unknown, _same) == ""


def test_the_caption_is_the_title_or_the_reason():
    assert badges.caption(_badge(title={"id": 1, "title": "Dark"}), _same) == "Dark"
    assert badges.caption(_badge("finale", count=5), _same) == "5 series finales within a day of airing"


def test_a_streak_milestone_has_no_tier():
    assert badges.tier_label(_badge(tier=2), _same) == "Silver"
    assert badges.tier_label(_badge("daily_streak", tier=7), _same) == ""


@pytest.mark.parametrize(
    ("current", "longest", "text"),
    [
        (0, 730, "Daily streak: 0 days · longest 730"),
        (1, 1, "Daily streak: 1 day · longest 1"),
        (7, 7, "Daily streak: 7 days · longest 7"),
    ],
)
def test_the_streak_line(current, longest, text):
    assert badges.streak_line({"current": current, "longest": longest}, _same) == text


def test_the_shelf_has_one_entry_per_badge_and_title():
    dark, lost = {"id": 1, "title": "Dark"}, {"id": 2, "title": "Lost"}
    earned = [
        _badge(tier=1, title=dark),
        _badge("daily_streak", tier=30),
        _badge(tier=2, title=dark),
        _badge(tier=1, title=lost),
        _badge("daily_streak", tier=7),
    ]
    entries = badges.shelf_entries(earned)
    assert [[(b["code"], b["tier"]) for b in tiers] for tiers in entries] == [
        [("binge", 2), ("binge", 1)],
        [("daily_streak", 30)],
        [("binge", 1)],
        [("daily_streak", 7)],
    ]
