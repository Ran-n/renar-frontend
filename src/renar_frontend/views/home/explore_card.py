#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/20 17:57:06.701303
Revised: 2026/12/20 17:57:25.249300

One title in Explore's grid: the poster with its add button on it, the name on up to two lines, and a line with the
year (a book's author first) and Renar's rating.
"""

from collections.abc import Callable
from dataclasses import dataclass

import flet as ft

from api_client import ApiClient
from i18n import tr
from views.home.explore_books import BOOK, author_line
from views.title.rating_widget import compact_rating_chip
from views.ui import poster_image

# A cell is a 2:3 poster over about 56 px of text, on a phone's three 120 px columns as on a desktop's 140 px ones.
CELL_RATIO = 0.51
_BADGE = 32
_NAME = 12
_FACTS = 20  # the height of the line under the name
_TAP = 44  # the button reaches past its badge: a near miss would open the title instead of adding it


@dataclass(frozen=True)
class CardParts:
    """What the card has beside the catalog's own facts."""

    media_type: str
    rating: dict | None  # Renar's {"average", "count"}
    button: ft.IconButton  # add_button's
    on_open: Callable


def add_button(page: ft.Page, added: bool) -> ft.IconButton:
    _ = tr(page)
    button = ft.IconButton(
        ft.Icons.ADD,
        icon_size=22,
        icon_color=ft.Colors.WHITE,
        tooltip=_("Add to library"),
        width=_TAP,
        height=_TAP,
        padding=0,
    )
    if added:
        show_added(page, button)
    return button


def show_added(page: ft.Page, button: ft.IconButton) -> None:
    button.icon = ft.Icons.CHECK_CIRCLE
    button.icon_color = ft.Colors.PRIMARY
    button.tooltip = tr(page)("Already in your library")
    button.disabled = True
    button.on_click = None


def show_addable(button: ft.IconButton) -> None:
    button.icon = ft.Icons.ADD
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
        border_radius=10,
        icon_size=36,
        # covers come in every shape, unlike 2:3 film posters: shown whole, never cropped
        fit=ft.BoxFit.CONTAIN if is_book else ft.BoxFit.COVER,
    )


def _with_button(picture: ft.Control, button: ft.IconButton) -> ft.Stack:
    """The button in the bottom corner, where the thumb is (the owner's choice). The dark disc behind
    it keeps it readable on any picture and in any theme."""
    inset = (_TAP - _BADGE) / 2
    badge = ft.Container(
        width=_BADGE,
        height=_BADGE,
        border_radius=_BADGE / 2,
        bgcolor=ft.Colors.with_opacity(0.62, ft.Colors.BLACK),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.3, ft.Colors.WHITE)),
        bottom=inset,
        right=inset,
    )
    return ft.Stack(
        [
            ft.Container(content=picture, left=0, top=0, right=0, bottom=0),
            badge,
            ft.Container(content=button, bottom=0, right=0),
        ],
        expand=True,
    )


def _caption(title: str, facts: ft.Row) -> ft.Stack:
    """The name on up to two lines with the facts right under it. The invisible two lines behind keep the height when
    the name takes one, so the posters of a row stay level at any text size."""
    name = ft.Text(title, size=_NAME, weight=ft.FontWeight.W_500, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS)
    reserved = ft.Column([ft.Text("\n", size=_NAME, max_lines=2), ft.Container(height=_FACTS)], spacing=0, tight=True)
    shown = ft.Column([name, facts], spacing=0, tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    return ft.Stack([reserved, ft.Container(content=shown, left=0, top=0, right=0)])


def _facts(page: ft.Page, result: dict, parts: CardParts) -> ft.Row:
    author = author_line(result) if parts.media_type == BOOK else None
    line = ft.Text(
        " · ".join(str(fact) for fact in (author, result.get("year")) if fact),
        size=11,
        max_lines=1,
        overflow=ft.TextOverflow.ELLIPSIS,
        color=ft.Colors.ON_SURFACE_VARIANT,
        expand=True,
    )
    chips = [_rating_chip(page, parts.rating)] if parts.rating else []
    return ft.Row([line, *chips], height=_FACTS, spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER)


def _rating_chip(page: ft.Page, rating: dict) -> ft.Control:
    _ = tr(page)
    count = rating.get("count") or 0
    tip = _("Renar · 1 rating" if count == 1 else "Renar · {count} ratings").format(count=count) if count else None
    return compact_rating_chip(page, rating["average"], tooltip=tip)


def explore_card(page: ft.Page, api: ApiClient, result: dict, *, parts: CardParts) -> ft.Container:
    return ft.Container(
        on_click=parts.on_open,
        ink=True,
        border_radius=10,
        content=ft.Column(
            [
                _with_button(_picture(api, result, parts.media_type == BOOK), parts.button),
                _caption(result["title"], _facts(page, result, parts)),
            ],
            spacing=4,
            # every child takes the cell's whole width, the poster included
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
    )
