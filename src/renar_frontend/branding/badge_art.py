#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 16:12:01.952946
Revised: 2026/12/23 16:26:57.641254

The drawing of each badge a user can earn by watching, with the ring of its
tier. The marks beside a username (premium, verified, tester) are in
branding/__init__.py: those say what an account is, these what it did.
"""

from functools import cache

import flet as ft

from branding import _asset_b64

# The tier's ring; a badge without tiers and a streak milestone have none.
TIER_COLORS = {1: "#B87333", 2: "#AEB6C1", 3: "#E5B530"}
DRAWN = frozenset({"on_air", "binge", "premiere_night", "finale", "daily_streak"})


@cache
def _art(code: str) -> str | None:
    """The drawing as base64, None (logged) when its file is missing."""
    return _asset_b64(f"award_{code}.svg") if code in DRAWN else None


def badge_art(code: str, size: int, tier: int | None = None) -> ft.Container:
    """The badge `code` at `size`, in the ring of `tier`. One this version has
    no drawing for shows a medal."""
    ring = TIER_COLORS.get(tier)
    width = max(2, round(size / 16))
    inner = size - 2 * (width + max(1, width // 2))
    art = _art(code)
    picture = (
        ft.Image(src=art, width=inner, height=inner, fit=ft.BoxFit.CONTAIN)
        if art
        else ft.Icon(ft.Icons.MILITARY_TECH, size=inner, color=ft.Colors.PRIMARY)
    )
    return ft.Container(
        content=picture,
        width=size,
        height=size,
        border_radius=size / 2,
        border=ft.Border.all(width, ring or ft.Colors.TRANSPARENT),
        alignment=ft.Alignment.CENTER,
    )
