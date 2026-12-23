#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 13:12:11.132780
Revised: 2026/12/23 13:12:11.132780

The line under a closed-test tester's name on a profile, saying what the
sailboat beside it (branding.tester_badge_icon) is for. Both profile screens
use it; everywhere else the sailboat stands alone.
"""

import flet as ft


def crew_line(user: dict, _) -> list[ft.Control]:
    """The line, ready to splice into a header column; empty for everyone else."""
    if not user.get("is_tester"):
        return []
    return [
        ft.Text(
            _("First crew: helped test Renar before its release"),
            size=13,
            color=ft.Colors.ON_SURFACE_VARIANT,
            text_align=ft.TextAlign.CENTER,
        )
    ]
