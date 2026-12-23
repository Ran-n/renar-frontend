#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 16:12:01.895772
Revised: 2026/12/23 16:26:57.593368

Words and grouping of the badges the server awards (renar-backend's badges/):
what each is called, its tier, why it was earned, and one shelf entry per badge
however many of its tiers someone has. No Flet: the drawings are in
branding/badge_art.py and the shelf in views/profile/badge_shelf.py.
"""

from collections.abc import Callable

Translate = Callable[[str], str]

STREAK = "daily_streak"
NAMES = {
    "on_air": "On air",
    "binge": "Binge",
    "premiere_night": "Premiere night",
    "finale": "Finale",
    STREAK: "Daily streak",
}
_TIERS = {1: "Bronze", 2: "Silver", 3: "Gold"}
# code -> (the sentence for one, the sentence for more)
_REASONS = {
    "on_air": ("An episode within a day of airing", "{n} episodes within a day of airing"),
    "binge": ("An episode in 24 hours", "{n} episodes in 24 hours"),
    "premiere_night": (
        "A season premiere within a day of airing",
        "Season premieres of {n} shows within a day of airing",
    ),
    "finale": ("A series finale within a day of airing", "{n} series finales within a day of airing"),
    STREAK: ("{n} day in a row", "{n} days in a row"),
}


def name(badge: dict, _: Translate) -> str:
    """What the badge is called. One newer than this version shows its code in
    words, never a blank."""
    known = NAMES.get(badge["code"])
    return _(known) if known else badge["code"].replace("_", " ").capitalize()


def tier_of(badge: dict) -> int | None:
    """The tier its ring shows; None for a streak, whose tiers are days."""
    return None if badge["code"] == STREAK else badge["tier"]


def tier_label(badge: dict, _: Translate) -> str:
    """Bronze, silver or gold; empty for a badge that has none."""
    label = _TIERS.get(tier_of(badge))
    return _(label) if label else ""


def reason(badge: dict, _: Translate) -> str:
    """Why it was earned, from the server's facts; empty for an unknown badge."""
    sentences = _REASONS.get(badge["code"])
    if sentences is None:
        return ""
    return _(sentences[0] if badge["count"] == 1 else sentences[1]).format(n=badge["count"])


def caption(badge: dict, _: Translate) -> str:
    """The line under the name on the shelf: the title it was earned with, or
    how much it took."""
    return badge["title"]["title"] if badge.get("title") else reason(badge, _)


def streak_line(streak: dict, _: Translate) -> str:
    days = _("{n} day" if streak["current"] == 1 else "{n} days").format(n=streak["current"])
    return _("Daily streak: {days} · longest {longest}").format(days=days, longest=streak["longest"])


def shelf_entries(badges: list[dict]) -> list[list[dict]]:
    """One entry per badge and title, each with its tiers, highest first, in
    the server's order. Every streak milestone is an entry of its own."""
    entries: dict[tuple, list[dict]] = {}
    for badge in badges:
        about = badge["tier"] if badge["code"] == STREAK else (badge.get("title") or {}).get("id")
        entries.setdefault((badge["code"], about), []).append(badge)
    return [sorted(tiers, key=lambda b: b["tier"], reverse=True) for tiers in entries.values()]
