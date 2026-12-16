#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 19:28:41.112029
Revised: 2026/12/14 19:28:41.112029

Episode counts on a feed row read in the singular at one ("1/1 ep", "1 ep").
"""

import flet as ft
import pytest
from test_social_view import MINIMAL_ENTRY, build_view, make_api


def _texts(control) -> list[str]:
    """Every Text value under `control`, depth first."""
    found = [control.value] if isinstance(control, ft.Text) and isinstance(control.value, str) else []
    for attr in ("content", "title", "subtitle", "leading", "trailing"):
        child = getattr(control, attr, None)
        if isinstance(child, ft.Control):
            found += _texts(child)
    for child in getattr(control, "controls", None) or []:
        found += _texts(child)
    return found


@pytest.mark.parametrize(
    ("watched", "total", "line"), [(1, 1, "1/1 ep"), (1, None, "1 ep"), (2, 10, "2/10 eps"), (3, None, "3 eps")]
)
def test_a_feed_row_counts_episodes_in_the_singular_at_one(watched, total, line):
    """Regression: a one-episode show read "1/1 eps", and one episode watched read "1 eps"."""
    entry = {**MINIMAL_ENTRY, "media_type": "tv_show", "episodes_watched": watched, "total_episodes": total}
    view, _, _ = build_view(make_api(feed=[entry]))
    assert line in [part for text in _texts(view) for part in text.split(" · ")], _texts(view)
