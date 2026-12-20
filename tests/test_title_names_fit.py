#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/20 17:57:07.151689
Revised: 2026/12/20 21:42:17.886638

Names that used to be cut: Explore's cards (one line, the year in it), a title page's top bar and its banner.
"""

from unittest.mock import MagicMock

import flet as ft
import pytest
from tests_support_dialogs import add_dialogs

from api_client import ApiClient
from views.home.explore_card import CardParts, add_button, explore_card
from views.title.bar_title import bar_title, set_bar_title

LONG = "Silent Night, Deadly Night 5: The Toy Maker"


def _card(result: dict, media_type: str = "film", rating: dict | None = None) -> ft.Container:
    page = MagicMock()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    add_dialogs(page)
    api = MagicMock(spec=ApiClient)
    api.poster_src.return_value = None
    return explore_card(page, api, result, parts=CardParts(media_type, rating, add_button(page, False), lambda e: None))


def _caption(result: dict, media_type: str = "film") -> list:
    name, foot = _card(result, media_type).content.controls[1].content.controls
    return name.controls[1].content, foot


def test_a_card_s_name_takes_two_lines_and_the_year_has_its_own():
    """Regression: "Silent Night Death Ni…" was cut at one line, and the year was the first thing lost."""
    text, facts = _caption({"title": LONG, "year": 1991})
    assert (text.value, text.max_lines) == (LONG, 2)
    assert facts.controls[0].value == "1991"


def test_a_short_name_keeps_the_height_of_two_lines_so_posters_stay_level():
    reserved = _card({"title": "M"}).content.controls[1].content.controls[0].controls[0]
    assert reserved.value == "\n" and reserved.max_lines == 2


def test_a_book_s_card_names_its_author_then_the_year():
    _text, facts = _caption({"title": "Dune", "year": 1965, "authors": [{"name": "Frank Herbert"}]}, "book")
    assert facts.controls[0].value.endswith("1965")


@pytest.mark.parametrize(("name", "size"), [("Dune", 22), ("Fourteen chars", 22), (LONG, 16)])
def test_a_long_name_is_set_smaller_in_the_top_bar_on_two_lines(name, size):
    title = bar_title("Details")
    set_bar_title(title, name)
    assert (title.value, title.size, title.max_lines) == (name, size, 2)
