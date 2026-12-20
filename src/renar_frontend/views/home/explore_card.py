#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/20 17:57:06.701303
Revised: 2026/12/20 21:42:17.462402

One title in Explore's grid, drawn as one card: the poster, the name on up to two lines, and a foot with the year, the
grade and the add button.
"""

from collections.abc import Callable
from dataclasses import dataclass

import flet as ft

from api_client import ApiClient
from i18n import tr
from views.home.explore_books import BOOK, author_line
from views.title.rating_widget import compact_rating_chip
from views.ui import poster_image

# A cell is a 2:3 poster over about 80 px of card, on a phone's three 120 px columns as on a desktop's 140 px ones.
CELL_RATIO = 0.465
_RADIUS = 12
_NAME = 12
_FOOT = 36  # the add button's height: a near miss would open the title instead of adding it


@dataclass(frozen=True)
class CardParts:
    """What the card has beside the catalog's own facts."""

    media_type: str
    rating: dict | None  # Renar's {"average", "count"}
    button: ft.IconButton  # add_button's
    on_open: Callable


def add_button(page: ft.Page, added: bool) -> ft.IconButton:
    button = ft.IconButton(
        ft.Icons.ADD_CIRCLE,
        icon_size=26,
        icon_color=ft.Colors.PRIMARY,
        tooltip=tr(page)("Add to library"),
        width=_FOOT,
        height=_FOOT,
        padding=0,
    )
    if added:
        show_added(page, button)
    return button


def show_added(page: ft.Page, button: ft.IconButton) -> None:
    """A plain check, so what is left to add stands out from what is already there."""
    button.icon = ft.Icons.CHECK
    button.icon_color = ft.Colors.PRIMARY
    button.tooltip = tr(page)("Already in your library")
    button.disabled = True
    button.on_click = None


def show_addable(button: ft.IconButton) -> None:
    button.icon = ft.Icons.ADD_CIRCLE
    button.disabled = False


def _picture(api: ApiClient, result: dict, is_book: bool) -> ft.Container:
    return poster_image(
        api,
        result.get("poster_url"),
        ft.Icons.MENU_BOOK if is_book else ft.Icons.MOVIE,
        width=None,
        height=None,
        # a cell is up to 150 px wide, which is 360 to 450 real pixels on a phone's screen. Open Library has no
        # cover between 180 px wide and the large one, which w500 asks for.
        size="w500" if is_book else "w342",
        border_radius=0,  # the card's own corners cut it
        icon_size=36,
        expand=True,
        # covers come in every shape, unlike 2:3 film posters: shown whole, never cropped
        fit=ft.BoxFit.CONTAIN if is_book else ft.BoxFit.COVER,
    )


def _name(title: str) -> ft.Stack:
    """The name on up to two lines. The two empty lines behind it keep the height when it takes one, so the posters
    and the feet of a row stay level at any text size."""
    name = ft.Text(title, size=_NAME, weight=ft.FontWeight.W_500, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS)
    return ft.Stack([ft.Text("\n", size=_NAME, max_lines=2), ft.Container(content=name, left=0, top=0, right=0)])


def _foot(page: ft.Page, result: dict, parts: CardParts) -> ft.Row:
    author = author_line(result) if parts.media_type == BOOK else None
    facts = ft.Text(
        "\n".join(str(fact) for fact in (author, result.get("year")) if fact),
        size=11,
        max_lines=2,
        overflow=ft.TextOverflow.ELLIPSIS,
        color=ft.Colors.ON_SURFACE_VARIANT,
        expand=True,
    )
    grade = _grade(page, result, parts.rating)
    return ft.Row(
        [facts, *([grade] if grade else []), parts.button],
        height=_FOOT,
        spacing=2,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def _grade(page: ft.Page, result: dict, rating: dict | None) -> ft.Control | None:
    """Renar's own average, else the catalog's (its votes in the tooltip); nothing for a title nobody graded."""
    _ = tr(page)
    if rating:
        count = rating.get("count") or 0
        tip = _("Renar · 1 rating" if count == 1 else "Renar · {count} ratings").format(count=count) if count else None
        return compact_rating_chip(page, rating["average"], tooltip=tip)
    if result.get("vote_average"):
        count = result.get("vote_count") or 0
        tip = _("1 vote" if count == 1 else "{count} votes").format(count=count) if count else None
        return compact_rating_chip(page, result["vote_average"], tooltip=tip)
    return None


def explore_card(page: ft.Page, api: ApiClient, result: dict, *, parts: CardParts) -> ft.Container:
    words = ft.Column(
        [_name(result["title"]), _foot(page, result, parts)],
        spacing=0,
        tight=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    return ft.Container(
        on_click=parts.on_open,
        ink=True,
        border_radius=_RADIUS,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Column(
            [
                _picture(api, result, parts.media_type == BOOK),
                ft.Container(content=words, padding=ft.Padding(left=8, top=6, right=2, bottom=2)),
            ],
            spacing=0,
            # every child takes the cell's whole width, the poster included
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
    )
