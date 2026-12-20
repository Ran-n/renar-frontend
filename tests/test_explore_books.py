#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:57:21.043351
Revised: 2026/12/20 21:42:17.819951


Tests for the Books tab of Explore (TODO 62): views/home/explore_books.py
and the book paths of views/home/explore_view.py. The Open Library calls are
the ApiClient's book methods, faked with a MagicMock(spec=ApiClient).
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest

from api_client import ApiClient, ApiError
from views.home import explore_books
from views.home.explore_books import (
    BOOK,
    BookFeed,
    author_line,
    book_add_payload,
    book_feed,
    book_key,
    books_for_all,
    fetch_ratings,
    rating_id,
)
from views.home.explore_view import explore_view


def _book(**overrides) -> dict:
    base = {
        "media_type": "book",
        "title_id": 3,
        "title": "Minotaur",
        "year": 2002,
        "authors": [{"name": "Ada Author"}],
        "page_count": 576,
        "poster_url": "/images/titles/3/poster?size=w342",
    }
    base.update(overrides)
    return base


def _film(**overrides) -> dict:
    base = {"media_type": "film", "title_id": 949, "title": "Heat", "year": 1995, "poster_url": None}
    base.update(overrides)
    return base


class TestBookFeed:
    def test_a_query_searches_in_the_app_language(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_search.return_value = [_book()]
        items = book_feed(api, BookFeed("minotaur", "trending", "es"))
        api.catalog_search.assert_called_once_with("minotaur", "book", "es")
        assert items[0]["media_type"] == BOOK

    def test_no_query_trending_calls_trending(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_trending.return_value = []
        book_feed(api, BookFeed("", "trending", "en"))
        api.catalog_trending.assert_called_once_with("book")

    def test_no_query_popular_calls_popular(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_popular.return_value = []
        book_feed(api, BookFeed("", "popular", "en"))
        api.catalog_popular.assert_called_once_with("book")

    def test_failure_is_reported_and_returns_no_books(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_trending.side_effect = ApiError(502, "The book catalog is unavailable")
        seen = []
        assert books_for_all(api, BookFeed("", "trending", "en"), seen.append) == []
        assert len(seen) == 1 and isinstance(seen[0], ApiError)


class TestBookIdentity:
    def test_a_book_is_keyed_by_its_title_id(self):
        assert book_key(_book()) == (BOOK, 3)

    def test_editions_of_one_work_share_a_key(self):
        assert book_key(_book(isbn_13="9780000000002")) == book_key(_book())

    def test_rating_id_is_the_title_id_of_a_book_or_a_film(self):
        assert rating_id(_book()) == 3
        assert rating_id(_film()) == 949

    def test_fetch_ratings_keys_books_and_films_by_their_int_title_id(self):
        api = MagicMock(spec=ApiClient)
        api.title_ratings_batch.return_value = {"3": {"average": 80, "count": 3}}
        assert fetch_ratings(api, BOOK, [3]) == {(BOOK, 3): {"average": 80, "count": 3}}
        api.title_ratings_batch.assert_called_once_with(BOOK, [3])
        api.title_ratings_batch.return_value = {"949": {"average": 70, "count": 2}}
        assert fetch_ratings(api, "film", [949]) == {("film", 949): {"average": 70, "count": 2}}


class TestBookCardAndAdd:
    def test_author_line_is_the_first_author(self):
        assert author_line(_book()) == "Ada Author"

    def test_no_authors_no_line(self):
        assert author_line(_book(authors=[])) is None

    def test_add_payload_is_a_book_want_to_read(self):
        payload = book_add_payload(_book(), "gl")
        assert payload == {
            "media_type": "book",
            "title": "Minotaur",
            "year": 2002,
            "poster_url": "/images/titles/3/poster?size=w342",
            "title_id": 3,
            "page_count": 576,
            "authors": [{"name": "Ada Author"}],
            "language": "gl",
            "status": "want_to_watch",
        }


def _screen(api: MagicMock, keys=()):
    """Explore built with its worker threads run inline and commits applied at once."""
    api.user_id = 1
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.list_media_keys.return_value = list(keys)
    api.title_ratings_batch.return_value = {}
    api.poster_src.return_value = None
    api.image_src.return_value = None
    page = SimpleNamespace(
        route="/explore",
        _renar_lang="en",
        theme_mode=ft.ThemeMode.DARK,
        platform=ft.PagePlatform.WINDOWS,
        width=480,
        height=800,
        update=lambda: None,
        run_thread=lambda fn, *a, **k: fn(*a, **k),
        run_task=lambda fn, *a, **k: None,
        show_dialog=lambda d: None,
        session=SimpleNamespace(
            store=SimpleNamespace(set=lambda k, v: None, get=lambda k: None),
        ),
        navigate=lambda route: None,
    )
    return page


def _pick(view, index: int) -> None:
    tabs = view.controls[1]
    tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=index)))


def _cards(view) -> list:
    return [c for c in view.controls[5].controls if isinstance(c.content, ft.Column)]


def _name(card) -> tuple[str, str]:
    """The name and the line of facts under it."""
    name, foot = card.content.controls[1].content.controls
    return name.controls[1].content.value, foot.controls[0].value


def _add_button(card) -> ft.IconButton:
    return card.content.controls[1].content.controls[1].controls[-1]


@pytest.fixture
def commit_now():
    with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
        yield


class TestBooksTab:
    def test_books_tab_index_selects_books_and_loads_trending(self, commit_now):
        api = MagicMock(spec=ApiClient)
        api.catalog_trending.return_value = [_book()]
        page = _screen(api)
        view = explore_view(page, api)
        _pick(view, 3)
        api.catalog_trending.assert_called()
        assert len(_cards(view)) == 1

    def test_books_tab_with_a_query_searches_books(self, commit_now):
        api = MagicMock(spec=ApiClient)
        api.catalog_search.return_value = []
        page = _screen(api)
        view = explore_view(page, api)
        view.controls[0].content.value = "Minotaur"
        _pick(view, 3)
        api.catalog_search.assert_called_with("Minotaur", "book", "en")
        api.catalog_trending.assert_not_called()

    def test_book_card_shows_its_first_author(self, commit_now):
        api = MagicMock(spec=ApiClient)
        api.catalog_trending.return_value = [_book()]
        view = explore_view(_screen(api), api)
        _pick(view, 3)
        assert _name(_cards(view)[0])[1].startswith("Ada Author")

    def test_book_in_library_shows_as_added(self, commit_now):
        api = MagicMock(spec=ApiClient)
        api.catalog_trending.return_value = [_book()]
        keys = [{"media_type": "book", "title_id": 3}]
        view = explore_view(_screen(api, keys=keys), api)
        _pick(view, 3)
        assert _add_button(_cards(view)[0]).disabled is True

    def test_add_sends_the_book_payload(self, commit_now):
        api = MagicMock(spec=ApiClient)
        api.catalog_trending.return_value = [_book()]
        view = explore_view(_screen(api), api)
        _pick(view, 3)
        _add_button(_cards(view)[0]).on_click(None)
        sent = api.create_media.call_args.args[0]
        assert sent["media_type"] == "book"
        assert sent["title_id"] == 3
        assert sent["status"] == "want_to_watch"
        api.catalog_details.assert_not_called()

    def test_book_ratings_come_from_the_book_batch(self, commit_now):
        api = MagicMock(spec=ApiClient)
        api.catalog_trending.return_value = [_book()]
        api.title_ratings_batch.return_value = {"3": {"average": 80, "count": 4}}
        view = explore_view(_screen(api), api)
        _pick(view, 3)
        api.title_ratings_batch.assert_called_with("book", [3])


def _films_then_a_book_error(media_type, language="en"):
    if media_type == "book":
        raise ApiError(502, "The book catalog is unavailable")
    return [_film()] if media_type == "film" else []


class TestAllTabWithBooks:
    def test_all_fetches_films_shows_and_books_and_lists_books_last(self, commit_now):
        api = MagicMock(spec=ApiClient)
        api.catalog_trending.side_effect = lambda media_type, language="en": {"film": [_film()], "book": [_book()]}.get(
            media_type, []
        )
        view = explore_view(_screen(api), api)
        _pick(view, 0)
        api.catalog_trending.assert_called()
        assert [_name(c) for c in _cards(view)] == [("Heat", "1995"), ("Minotaur", "Ada Author\n2002")]

    def test_a_book_failure_keeps_films_and_reports_the_error(self, commit_now):
        api = MagicMock(spec=ApiClient)
        api.catalog_trending.side_effect = _films_then_a_book_error
        with patch("views.home.explore_view.make_notifier") as make_notifier:
            notify = make_notifier.return_value
            view = explore_view(_screen(api), api)
            _pick(view, 0)
        assert [_name(c) for c in _cards(view)] == [("Heat", "1995")]
        assert notify.call_args.kwargs.get("error") is True


def test_fetch_failure_is_handed_to_the_caller_and_logged_once_there(caplog):
    api = MagicMock(spec=ApiClient)
    api.catalog_popular.side_effect = ConnectionError("down")
    errors: list[Exception] = []
    with caplog.at_level("WARNING", logger=explore_books.__name__):
        assert books_for_all(api, BookFeed("", "popular", "en"), errors.append) == []
    assert len(errors) == 1 and isinstance(errors[0], ConnectionError)
    assert not any("explore books fetch failed" in rec.getMessage() for rec in caplog.records)
