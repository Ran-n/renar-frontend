#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/20 17:57:06.984901
Revised: 2026/12/20 22:50:58.178076

How the place picker's choices look (item 53): a tile is a mark over its name, in equal columns so the rows line up
and the width is used at any size; the chosen one is filled and outlined.
"""

from collections.abc import Callable
from dataclasses import dataclass

import flet as ft

SCREEN_ICON = 22
LOGO = 36
_GRID = 12
_PER_ROW = 4


@dataclass(frozen=True)
class Choice:
    """One tile: what it stands for, how it is drawn, whether it is the chosen one."""

    key: tuple[str, str | int]
    mark: ft.Control
    name: str
    chosen: bool


def tile(choice: Choice, on_pick: Callable[[tuple[str, str | int]], None], *, lines: int) -> ft.Container:
    """`lines` is how many the name may take; a longer one is cut there and whole in the tooltip."""
    made = ft.Container(
        content=ft.Column(
            [
                choice.mark,
                ft.Text(
                    choice.name,
                    size=11,
                    max_lines=lines,
                    overflow=ft.TextOverflow.ELLIPSIS,
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
            spacing=4,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        data=choice.key,
        tooltip=choice.name,
        on_click=lambda e: on_pick(choice.key),
        ink=True,
        alignment=ft.Alignment.TOP_CENTER,
        border_radius=12,
        padding=ft.Padding.symmetric(horizontal=2, vertical=6),
    )
    mark_chosen(made, choice.chosen)
    return made


def mark_chosen(made: ft.Container, chosen: bool) -> None:
    """Show a tile as chosen or not, in place: a tap goes on reaching the same tiles, where new ones in their
    stead would drop a tap made while they were being drawn."""
    name = made.content.controls[1]
    name.weight = ft.FontWeight.W_600 if chosen else None
    name.color = ft.Colors.ON_PRIMARY_CONTAINER if chosen else ft.Colors.ON_SURFACE
    made.bgcolor = ft.Colors.PRIMARY_CONTAINER if chosen else None
    # always there, so choosing a tile never moves the others
    made.border = ft.Border.all(1.5, ft.Colors.PRIMARY if chosen else ft.Colors.TRANSPARENT)


def mark_tiles(tiles: list[ft.Control], key: tuple[str, str | int | None]) -> None:
    """Mark the tile standing for `key` chosen and every other one not."""
    for each in tiles:
        mark_chosen(each, each.data == key)


def screen_row(choices: list[Choice], on_pick: Callable) -> ft.Row:
    tiles = [tile(choice, on_pick, lines=1) for choice in choices]
    for each in tiles:
        each.expand = True
    return ft.Row(tiles, spacing=4)


def platform_grid(choices: list[Choice], on_pick: Callable) -> ft.ResponsiveRow:
    tiles = [tile(choice, on_pick, lines=2) for choice in choices]
    for each in tiles:
        each.col = _GRID // _PER_ROW
    return ft.ResponsiveRow(tiles, columns=_GRID, spacing=4, run_spacing=2)


def heading(text: str) -> ft.Text:
    return ft.Text(text, size=12, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE_VARIANT)
