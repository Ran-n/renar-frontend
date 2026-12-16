#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:34:15.221838
Revised: 2026/12/16 00:02:27.596390


Book <-> screen links (views/title/adaptations_row.py and the Home hint,
TODO 65): the order and labels of the cards, the Wikidata-down path (503:
absent, DEBUG, no SnackBar), other failures reported, and Home asking
once per book.
"""

import logging
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest

from api_client import ApiClient, ApiError
from views.home import book_home_card
from views.home.book_home_card import BookCard
from views.title import adaptations_row
from views.title.adaptations_row import (
    fetch_links,
    fill_based_on,
    fill_book_row,
    hint_text,
    link_slot,
    on_screen_controls,
)


def _link(**overrides) -> dict:
    base = {
        "media_type": "film",
        "title_id": 1342,
        "title": "Pride & Prejudice",
        "year": 2005,
        "poster_url": None,
        "match": "direct",
        "in_library": False,
    }
    base.update(overrides)
    return base


def _page() -> SimpleNamespace:
    store: dict = {}
    return SimpleNamespace(
        route="/library",
        _renar_lang="en",
        theme_mode=ft.ThemeMode.DARK,
        platform=ft.PagePlatform.WINDOWS,
        width=480,
        height=800,
        update=lambda: None,
        run_thread=lambda fn, *a, **k: fn(*a, **k),
        run_task=lambda fn, *a, **k: None,
        navigate=MagicMock(),
        session=SimpleNamespace(store=SimpleNamespace(set=store.__setitem__, get=store.get)),
    )


def _api() -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.poster_src.return_value = None
    return api


def _texts(control) -> list[str]:
    found = []
    if isinstance(control, ft.Text) and isinstance(control.value, str):
        found.append(control.value)
    for child in getattr(control, "controls", None) or []:
        found.extend(_texts(child))
    content = getattr(control, "content", None)
    if content is not None and not isinstance(content, str):
        found.extend(_texts(content))
    return found


def _translate(text: str) -> str:
    return text


class TestHintText:
    def test_films_only(self):
        assert hint_text([_link()], _translate) == "Also a film"

    def test_series_only(self):
        assert hint_text([_link(media_type="tv_show")], _translate) == "Also a series"

    def test_both_kinds(self):
        links = [_link(), _link(media_type="tv_show", title_id=2)]
        assert hint_text(links, _translate) == "Also on screen"

    def test_no_links_no_hint(self):
        assert hint_text([], _translate) is None


class TestWikidataDown:
    def test_a_503_gives_none_and_a_debug_log(self, caplog):
        api = _api()
        api.catalog_adaptations.side_effect = ApiError(503, "Adaptations are unavailable right now")
        with caplog.at_level(logging.DEBUG, logger=adaptations_row.__name__):
            assert fetch_links(api, 1) is None
        assert any(rec.levelno == logging.DEBUG for rec in caplog.records)

    def test_a_title_the_catalog_has_no_entry_for_has_no_links(self):
        api = _api()
        api.catalog_adaptations.side_effect = ApiError(404, "Not found")
        assert fetch_links(api, 1) == []

    def test_another_error_is_raised(self):
        api = _api()
        api.catalog_adaptations.side_effect = ApiError(500, "boom")
        with pytest.raises(ApiError):
            fetch_links(api, 1)

    def test_the_book_row_is_absent_and_silent_when_wikidata_is_down(self):
        api = _api()
        api.catalog_adaptations.side_effect = ApiError(503, "Adaptations are unavailable right now")
        slot = ft.Column()
        fill_book_row(_page(), api, 1, slot=slot)
        assert slot.controls == []

    def test_another_failure_is_logged_once_and_the_optional_row_stays_quiet(self):
        api = _api()
        api.catalog_adaptations.side_effect = ApiError(500, "boom")
        slot = ft.Column()
        with patch.object(adaptations_row, "log_api_failure") as logged:
            fill_based_on(_page(), api, 1342, slot=slot)
        logged.assert_called_once()
        assert slot.controls == []


class TestCards:
    def test_a_book_shows_its_films_and_series_in_year_order(self):
        api = _api()
        links = [
            _link(title="Later", year=2010, title_id=3),
            _link(title="Earlier", year=1995, title_id=4, in_library=True),
        ]
        controls = on_screen_controls(_page(), api, links)
        texts = _texts(controls[1])
        assert texts.index("Earlier") < texts.index("Later")
        assert "In your library" in texts
        assert controls[0].value == "On screen"

    def test_no_links_no_row(self):
        assert on_screen_controls(_page(), _api(), []) == []

    def test_partial_and_whole_work_labels(self):
        api = _api()
        links = [
            _link(media_type="book", title_id=2, title="Part", match="part"),
            _link(media_type="book", title_id=3, title="Whole", match="whole"),
        ]
        from views.title.adaptations_row import based_on_controls

        texts = _texts(based_on_controls(_page(), api, links)[1])
        assert "Based on part of this book" in texts
        assert "Based on the full work" in texts

    def test_a_link_to_a_title_not_in_the_library_opens_it_as_a_card(self):
        page = _page()
        ctx = {}
        page.session.store.set = lambda key, value: ctx.__setitem__(key, value)
        controls = on_screen_controls(page, _api(), [_link()])
        card = controls[1].controls[0]
        card.on_click(None)
        assert ctx["title_ctx"]["catalog"]["title_id"] == 1342
        assert ctx["title_ctx"]["media_type"] == "film"
        page.navigate.assert_called_with("/title")

    def test_a_title_from_a_title_pushes_its_own_screen_as_navigate_would_skip_it(self):
        # Flet reuses the view of the route already open: from a book's page, navigate("/title") shows nothing new
        page = _page()
        page.route = "/title"
        page.reopen_route = MagicMock()
        controls = on_screen_controls(page, _api(), [_link()])
        controls[1].controls[0].on_click(None)
        page.reopen_route.assert_called_once_with()
        page.navigate.assert_not_called()


class TestHomeHint:
    def _card(self, api, status="watching", work_id="OL1W") -> BookCard:
        item = {
            "id": 7,
            "media_type": "book",
            "title": "Minotaur",
            "status": status,
            "pages_read": 50,
            "pages_total": 500,
            "title_id": work_id,
            "authors": [],
        }
        return BookCard(_page(), api, item, on_changed=lambda: None)

    @pytest.fixture(autouse=True)
    def _fresh_cache(self, monkeypatch):
        monkeypatch.setattr(book_home_card, "_LINKS", {})

    def test_a_book_being_read_with_a_film_shows_also_a_film(self):
        api = _api()
        api.catalog_adaptations.return_value = [_link()]
        card = self._card(api)
        card.control()
        assert card._hint.visible is True
        assert card._hint.value == "Also a film"

    def test_home_asks_once_per_book_per_session(self):
        api = _api()
        api.catalog_adaptations.return_value = [_link()]
        self._card(api).control()
        self._card(api).control()
        assert api.catalog_adaptations.call_count == 1

    def test_a_book_not_being_read_asks_nothing(self):
        api = _api()
        card = self._card(api, status="want_to_watch")
        card.control()
        api.catalog_adaptations.assert_not_called()
        assert card._hint.visible is False

    def test_wikidata_down_hides_the_hint_and_asks_again_later(self):
        api = _api()
        api.catalog_adaptations.side_effect = ApiError(503, "Adaptations are unavailable right now")
        self._card(api).control()
        self._card(api).control()
        assert api.catalog_adaptations.call_count == 2


class TestLinkSlot:
    """A title page's links slot takes no room until links arrive: an empty slot would still get the page column's
    spacing, an 18 px gap above the comments of every film or show without a book."""

    def test_the_slot_starts_hidden(self):
        assert link_slot().visible is False

    def test_no_links_keep_it_hidden(self):
        api = _api()
        api.catalog_adaptations.return_value = []
        slot = link_slot()
        fill_based_on(_page(), api, 1342, slot=slot)
        assert slot.visible is False
        assert slot.controls == []

    def test_links_show_it(self):
        api = _api()
        api.catalog_adaptations.return_value = [_link(media_type="book", title="The novel")]
        slot = link_slot()
        fill_based_on(_page(), api, 1342, slot=slot)
        assert slot.visible is True
        assert "The novel" in _texts(slot)

    def test_a_failed_load_keeps_it_hidden(self):
        api = _api()
        api.catalog_adaptations.side_effect = ApiError(503, "Adaptations are unavailable right now")
        slot = link_slot()
        fill_book_row(_page(), api, 1, slot=slot)
        assert slot.visible is False
