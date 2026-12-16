#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Revised: 2026/12/11 19:35:54.059899

Text on the open screens follows a theme switch in place. A view draws its text with the shade of the theme it was
built under (text_colors.text_primary / text_error / text_accent), so after a switch the screen on show would keep the
old shade while its fills moved. Rebuilding the screen would lose scroll position and typed input, so instead the
switch takes a snapshot of those shades first (snapshot_text), and afterwards every Text on every open view and overlay
that still holds an old shade is set to the matching new one (follow_text_shades). Flet then sends the change with the
caller's page.update().
"""

import dataclasses

import flet as ft

from .text_colors import page_text_shade, text_accent
from .themes import accents


def _roots(page: ft.Page) -> list:
    """What is on screen on `page`: its views and its overlay (dialogs, sheets)."""
    return [*(getattr(page, "views", None) or []), *(getattr(page, "overlay", None) or [])]


def snapshot_text(page: ft.Page) -> dict[str, object]:
    """The text shade of each text helper on `page` as its theme stands now: "primary" and "error", then "accent:<key>"
    for every accent. A shade is a hex string, or the Material token when the theme has no text shade of its own.
    Empty when nothing is on screen (the start-up switch), as there is then no text to follow."""
    if not _roots(page):
        return {}
    shades: dict[str, object] = {
        "primary": page_text_shade(page, "primary", ft.Colors.PRIMARY),
        "error": page_text_shade(page, "error", ft.Colors.ERROR),
    }
    for key in accents(page):
        shades[f"accent:{key}"] = text_accent(page, key)
    return shades


def _swaps(before: dict[str, object], after: dict[str, object]) -> list[tuple[object, object]]:
    """Old colour to new colour for each shade that changed. An old colour that two shades map to differently is left
    out: a Text holding it cannot tell which shade it was drawn with, so it keeps its colour."""
    pairs = [(before[key], after[key]) for key in before if key in after and before[key] != after[key]]
    return [(old, new) for old, new in pairs if all(other == new for o, other in pairs if o == old)]


def _nodes(value: object, seen: set[int]):
    """Every Flet control reachable from `value` (a control, or a list of them), each once."""
    if isinstance(value, (list, tuple)):
        for item in value:
            yield from _nodes(item, seen)
        return
    if not dataclasses.is_dataclass(value) or isinstance(value, type) or id(value) in seen:
        return
    seen.add(id(value))
    yield value
    for field in dataclasses.fields(value):
        yield from _nodes(getattr(value, field.name, None), seen)


def _set_color(obj: object, attr: str, swaps: list[tuple[object, object]]) -> None:
    current = getattr(obj, attr, None)
    for old, new in swaps:
        if current == old:
            setattr(obj, attr, new)
            return


def _recolour(node: object, swaps: list[tuple[object, object]]) -> None:
    """Text and text spans: their colour, and the colour of their style. Icons, fills and backgrounds are left alone."""
    if isinstance(node, ft.Text):
        _set_color(node, "color", swaps)
    if isinstance(node, (ft.Text, ft.TextSpan)) and node.style is not None:
        _set_color(node.style, "color", swaps)


def follow_text_shades(page: ft.Page, before: dict[str, object]) -> None:
    """Recolour the text on every open view and overlay of `page` from the shades in `before` (snapshot_text, taken
    before the switch) to the shades of the theme now on the page. Nothing else on a screen is rebuilt."""
    swaps = _swaps(before, snapshot_text(page))
    if not swaps:
        return
    seen: set[int] = set()
    for node in _nodes(_roots(page), seen):
        _recolour(node, swaps)
