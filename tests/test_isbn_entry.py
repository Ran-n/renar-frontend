#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:34:15.443207
Revised: 2026/12/20 00:34:12.492583


Typing a book's ISBN (views/home/isbn_entry.py, TODO 67): the check digit
before any request, and the lookup's outcomes (found, 404, 422, other
failures). Scanning one is in test_isbn_scan.py.
"""

import asyncio
import threading
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
from _isbn_fakes import GOOD, GOOD13, found_isbn, isbn_page

from api_client import ApiClient, ApiError
from barcode_scanner import ScanFailed
from views.home import isbn_entry
from views.home.explore_books import book_add_payload
from views.home.isbn_entry import IsbnEntry


class TestLookup:
    def _entry(self, api, **kwargs):
        return IsbnEntry(isbn_page(), api, **kwargs)

    def test_a_valid_isbn_looks_up_the_book_and_hands_back_a_card(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_isbn.return_value = found_isbn()
        found = []
        entry = self._entry(api, on_found=found.append)
        entry.field.value = GOOD
        entry.lookup()
        api.catalog_isbn.assert_called_once_with(GOOD13, language="en")
        assert found[0]["isbn"] == GOOD13
        assert found[0]["poster_url"] == "/images/covers/9?size=w342"
        assert found[0]["title"] == "Minotaur"

    def test_a_typo_is_refused_without_a_request(self):
        api = MagicMock(spec=ApiClient)
        entry = self._entry(api, on_found=lambda c: None)
        entry.field.value = "9780306406158"
        entry.lookup()
        api.catalog_isbn.assert_not_called()
        assert entry.field.error_text == "Not a valid ISBN"

    def test_an_unknown_isbn_says_so_and_offers_a_title_search(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_isbn.side_effect = ApiError(404, "No book with that ISBN")
        searched = []
        entry = self._entry(api, on_found=lambda c: None, on_search_title=lambda: searched.append(True))
        entry.field.value = GOOD
        entry.lookup()
        texts = [c.value for c in entry._status.controls if isinstance(c, ft.Text)]
        assert "No book with that ISBN" in texts
        button = [c for c in entry._status.controls if isinstance(c, ft.TextButton)]
        assert len(button) == 1
        button[0].on_click(None)
        assert searched == [True]

    def test_an_unknown_isbn_without_a_search_offers_no_button(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_isbn.side_effect = ApiError(404, "No book with that ISBN")
        entry = self._entry(api, on_found=lambda c: None)
        entry.field.value = GOOD
        entry.lookup()
        assert not [c for c in entry._status.controls if isinstance(c, ft.TextButton)]

    def test_a_refused_isbn_from_the_server_shows_in_the_field(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_isbn.side_effect = ApiError(422, "Not a valid ISBN")
        entry = self._entry(api, on_found=lambda c: None)
        entry.field.value = GOOD
        entry.lookup()
        assert entry.field.error_text == "Not a valid ISBN"

    def test_an_open_library_failure_reports_a_snackbar(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_isbn.side_effect = ApiError(502, "Open Library is unavailable")
        with patch.object(isbn_entry, "make_notifier") as make:
            entry = IsbnEntry(isbn_page(), api, on_found=lambda c: None)
        entry.field.value = GOOD
        entry.lookup()
        notify = make.return_value
        notify.assert_called_once()
        assert notify.call_args.kwargs.get("error") is True

    def test_a_scan_fills_the_field_and_looks_the_book_up(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_isbn.return_value = found_isbn()
        found = []
        entry = self._entry(api, on_found=found.append)
        with patch.object(isbn_entry, "scan_book_isbn", new=AsyncMock(return_value=GOOD13)):
            asyncio.run(entry._scan_now())
        assert entry.field.value == GOOD13
        assert found

    def test_a_native_scan_failure_says_so_in_the_panel(self):
        api = MagicMock(spec=ApiClient)
        entry = self._entry(api, on_found=lambda c: None)
        with patch.object(isbn_entry, "scan_book_isbn", new=AsyncMock(side_effect=ScanFailed("no camera"))):
            asyncio.run(entry._scan_now())
        assert entry._status.controls[0].value == "Couldn't scan the barcode"
        api.catalog_isbn.assert_not_called()


class TestAddingByIsbn:
    def test_a_book_found_by_isbn_is_added_with_that_isbn_and_no_edition_id(self):
        card = {"title_id": "OL1W", "title": "Minotaur", "authors": [], "isbn": GOOD13}
        payload = book_add_payload(card, "en")
        assert payload["isbn"] == GOOD13
        assert "edition_id" not in payload
        assert payload["title_id"] == "OL1W"


class TestFoundIsbnFromAWorkerThread:
    """A lookup runs on a worker thread (run_thread): the found book still opens, with no error shown."""

    def test_a_found_isbn_opens_its_book_and_shows_no_error(self):
        api = MagicMock(spec=ApiClient)
        api.token = None
        api.catalog_isbn.return_value = found_isbn()
        page = isbn_page()
        pushed: list[str] = []

        async def push_route(route):
            pushed.append(route)

        page.push_route = push_route
        page.run_task = lambda fn, *a, **k: asyncio.run(fn(*a, **k))
        page.navigate = MagicMock(side_effect=RuntimeError("no running event loop"))
        notifier = MagicMock()
        with patch.object(isbn_entry, "make_notifier", return_value=notifier):
            entry = IsbnEntry(page, api, on_found=lambda card: isbn_entry.open_scanned_book(page, card))
        entry.field.value = GOOD
        worker = threading.Thread(target=entry.lookup)
        worker.start()
        worker.join()
        assert pushed == ["/title"]
        page.navigate.assert_not_called()
        notifier.assert_not_called()


OTHER = "978-0-14-044913-6"
OTHER13 = "9780140449136"


class TestOnlyTheNewestLookupActs:
    """A lookup answers on a worker thread. One that answers after the reader has left the screen it started on, or
    after a newer lookup was made, must open nothing, send nothing and show nothing."""

    def test_an_answer_after_the_reader_left_the_screen_opens_no_book(self):
        page = isbn_page()
        api = MagicMock(spec=ApiClient)
        api.token = None
        found = []

        def answer(isbn13, language):
            page.route = "/home"  # the reader navigates away while the lookup is out
            return found_isbn()

        api.catalog_isbn.side_effect = answer
        entry = IsbnEntry(page, api, on_found=found.append)
        entry.field.value = GOOD
        entry.lookup()
        assert found == []
        page.navigate.assert_not_called()

    def test_an_older_lookup_that_answers_late_is_dropped_for_the_newer_one(self):
        api = MagicMock(spec=ApiClient)
        api.token = None
        found = []
        entry = IsbnEntry(isbn_page(), api, on_found=found.append)
        asked = []

        def answer(isbn13, language):
            asked.append(isbn13)
            if len(asked) == 1:
                entry.field.value = OTHER  # the second tap (Enter, then the button) lands while the first is out
                entry.lookup()
            return found_isbn()

        api.catalog_isbn.side_effect = answer
        entry.field.value = GOOD
        entry.lookup()
        assert [card["isbn"] for card in found] == [OTHER13]

    def test_a_failure_of_a_lookup_the_reader_has_left_shows_nothing(self):
        page = isbn_page()
        api = MagicMock(spec=ApiClient)
        api.token = None
        notifier = MagicMock()

        def fail(isbn13, language):
            page.route = "/home"
            raise ApiError(500, "boom")

        api.catalog_isbn.side_effect = fail
        with patch.object(isbn_entry, "make_notifier", return_value=notifier):
            entry = IsbnEntry(page, api, on_found=MagicMock())
        entry.field.value = GOOD
        entry.lookup()
        notifier.assert_not_called()
