#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:34:15.443207
Revised: 2026/12/14 03:38:51.787188


Typing and scanning a book's ISBN (barcode_scanner.py and
views/home/isbn_entry.py, TODO 67): the camera is released on every exit,
only book barcodes count, and the lookup's outcomes (found, 404, 422, other
failures) and the check digit before any request.
"""

import asyncio
import sys
import threading
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import httpx
import pytest

from api_client import ApiClient, ApiError
from barcode_scanner import (
    FletScanner,
    NoScanner,
    PermissionDenied,
    ScanFailed,
    ScannerUnavailable,
    ScanTexts,
    scan_book_isbn,
    scanner_for_this_build,
)
from branding.text_colors import text_error
from views.home import isbn_entry
from views.home.explore_books import book_add_payload
from views.home.isbn_entry import IsbnEntry, barcode_button, scanner_available

GOOD = "978-0-306-40615-7"
GOOD13 = "9780306406157"
TEXTS = ScanTexts(title="Scan a book's barcode", hint="Point at the barcode", not_book="Not a book", close="Close")


class FakeScanner:
    def __init__(self, code=None, error=None):
        self._code = code
        self._error = error
        self.stopped = 0

    async def scan(self, texts):
        if self._error is not None:
            raise self._error
        return self._code

    async def stop(self):
        self.stopped += 1


class FakeCamera:
    """The flet_barcode_scanner BarcodeCamera's answer strings, as the native side gives them."""

    def __init__(self, answer):
        self._answer = answer
        self.calls = []

    async def scan(self, texts, *, timeout):
        self.calls.append((texts, timeout))
        if isinstance(self._answer, BaseException):
            raise self._answer
        return self._answer


def _page() -> SimpleNamespace:
    return SimpleNamespace(
        _renar_lang="en",
        theme_mode=ft.ThemeMode.DARK,
        width=480,
        height=800,
        update=lambda: None,
        run_thread=lambda fn, *a, **k: fn(*a, **k),
        run_task=lambda fn, *a, **k: None,
        platform=ft.PagePlatform.WINDOWS,
        navigate=MagicMock(),
        route="/explore",
        session=SimpleNamespace(store=SimpleNamespace(set=lambda k, v: None, get=lambda k: None)),
    )


def _found() -> dict:
    return {
        "book": {"title_id": "OL45883W", "title": "Minotaur", "authors": [], "year": 2002},
        "edition": {"edition_id": "OL1M", "poster_url": "/images/covers/9?size=w342"},
    }


class TestScanner:
    def test_a_book_barcode_is_returned_and_the_camera_is_released(self):
        scanner = FakeScanner(code=GOOD13)
        assert asyncio.run(scan_book_isbn(scanner, TEXTS)) == GOOD13
        assert scanner.stopped == 1

    def test_a_product_barcode_is_not_a_book(self):
        scanner = FakeScanner(code="4006381333931")
        assert asyncio.run(scan_book_isbn(scanner, TEXTS)) is None
        assert scanner.stopped == 1

    def test_a_cancelled_scan_gives_nothing_and_releases_the_camera(self):
        scanner = FakeScanner(code=None)
        assert asyncio.run(scan_book_isbn(scanner, TEXTS)) is None
        assert scanner.stopped == 1

    @pytest.mark.parametrize("error", [PermissionDenied("camera refused"), RuntimeError("camera broke")])
    def test_an_error_still_releases_the_camera(self, error):
        scanner = FakeScanner(error=error)
        with pytest.raises(type(error)):
            asyncio.run(scan_book_isbn(scanner, TEXTS))
        assert scanner.stopped == 1

    def test_a_desktop_or_web_build_has_no_camera(self):
        assert isinstance(scanner_for_this_build(android=False), NoScanner)
        assert scanner_available(_page()) is False
        with pytest.raises(ScannerUnavailable):
            asyncio.run(NoScanner().scan(TEXTS))

    def test_an_android_build_without_the_extension_has_no_camera(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "flet_barcode_scanner", None)
        assert isinstance(scanner_for_this_build(android=True), NoScanner)

    def test_an_android_build_uses_the_camera_extension(self, monkeypatch):
        camera_module = SimpleNamespace(BarcodeCamera=lambda: FakeCamera(""))
        monkeypatch.setitem(sys.modules, "flet_barcode_scanner", camera_module)
        assert isinstance(scanner_for_this_build(android=True), FletScanner)


class TestFletCamera:
    def test_a_book_code_from_the_camera_is_returned(self):
        camera = FakeCamera(GOOD13)
        assert asyncio.run(FletScanner(camera).scan(TEXTS)) == GOOD13
        assert camera.calls[0][0] == {
            "title": TEXTS.title,
            "hint": TEXTS.hint,
            "not_book": TEXTS.not_book,
            "close": TEXTS.close,
        }
        assert camera.calls[0][1] > 0

    def test_a_closed_camera_gives_nothing(self):
        assert asyncio.run(FletScanner(FakeCamera("")).scan(TEXTS)) is None

    def test_refused_permission_is_refused(self):
        with pytest.raises(PermissionDenied):
            asyncio.run(FletScanner(FakeCamera("denied")).scan(TEXTS))

    def test_a_native_error_is_a_scan_failure(self):
        with pytest.raises(ScanFailed, match="no camera"):
            asyncio.run(FletScanner(FakeCamera("error:no camera")).scan(TEXTS))


class TestLookup:
    def _entry(self, api, **kwargs):
        return IsbnEntry(_page(), api, **kwargs)

    def test_a_valid_isbn_looks_up_the_book_and_hands_back_a_card(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_isbn.return_value = _found()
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
            entry = IsbnEntry(_page(), api, on_found=lambda c: None)
        entry.field.value = GOOD
        entry.lookup()
        notify = make.return_value
        notify.assert_called_once()
        assert notify.call_args.kwargs.get("error") is True

    def test_a_scan_fills_the_field_and_looks_the_book_up(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_isbn.return_value = _found()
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


REASON = "Allow the camera to read the ISBN barcode on a book"
REFUSED = "Camera access was refused. Allow it in the system settings, or type the ISBN."


class TestBarcodeButton:
    """Explore's Books button (item 67): the camera where the build has one, the typed-ISBN panel where it doesn't."""

    def _button(self, *, camera: bool):
        page = _page()
        entry = IsbnEntry(page, MagicMock(spec=ApiClient), on_found=lambda card: None)
        panel = ft.Container(content=entry.control(), visible=False)
        with patch.object(isbn_entry, "scanner_available", return_value=camera):
            button = barcode_button(page, entry, panel)
        return button, entry, panel

    def test_with_a_camera_the_button_says_scan_and_opens_the_camera(self):
        button, entry, panel = self._button(camera=True)
        entry.scan = MagicMock()
        assert button.tooltip == "Scan barcode"
        button.on_click(None)
        entry.scan.assert_called_once_with()
        assert panel.visible is True

    def test_without_a_camera_the_button_types_the_isbn_panel_open_and_shut(self):
        button, entry, panel = self._button(camera=False)
        entry.scan = MagicMock()
        assert button.tooltip == "Type the ISBN"
        button.on_click(None)
        assert panel.visible is True
        button.on_click(None)
        assert panel.visible is False
        entry.scan.assert_not_called()

    def test_the_reason_shows_before_the_camera_and_a_refusal_replaces_it_with_why(self):
        button, entry, panel = self._button(camera=True)
        seen = []

        async def refuse(scanner, texts):
            seen.append(entry._status.controls[0].value)
            raise PermissionDenied("denied")

        with patch.object(isbn_entry, "scan_book_isbn", new=AsyncMock(side_effect=refuse)):
            asyncio.run(entry._scan_now())
        assert seen == [REASON]
        assert entry._status.controls[0].value == REFUSED
        assert entry._status.controls[0].color == text_error()
        assert entry.field.value in (None, "")


class TestScanFailures:
    """Every way a scan can fail ends with a visible line, never with "Allow the camera" still on screen."""

    def _entry(self):
        api = MagicMock(spec=ApiClient)
        return IsbnEntry(_page(), api, on_found=lambda c: None), api

    def test_an_unexpected_scan_error_is_logged_and_says_couldnt_scan(self, caplog):
        entry, api = self._entry()
        with (
            patch.object(isbn_entry, "scan_book_isbn", new=AsyncMock(side_effect=RuntimeError("camera broke"))),
            caplog.at_level("WARNING", logger="views.home.isbn_entry"),
        ):
            asyncio.run(entry._scan_now())
        assert entry._status.controls[0].value == "Couldn't scan the barcode"
        assert any(r.name == "views.home.isbn_entry" and r.exc_info for r in caplog.records)
        api.catalog_isbn.assert_not_called()

    def test_a_failed_scan_is_logged_once(self, caplog):
        entry, api = self._entry()
        scanner = FakeScanner(error=ScanFailed("no camera"))
        with (
            patch.object(isbn_entry, "scanner_for_this_build", return_value=scanner),
            caplog.at_level("WARNING"),
        ):
            asyncio.run(entry._scan_now())
        assert [r.name for r in caplog.records if r.exc_info] == ["views.home.isbn_entry"]
        assert entry._status.controls[0].value == "Couldn't scan the barcode"
        api.catalog_isbn.assert_not_called()

    def test_a_refused_camera_is_not_left_on_the_allow_line(self):
        entry, _api = self._entry()
        with patch.object(isbn_entry, "scan_book_isbn", new=AsyncMock(side_effect=PermissionDenied("no"))):
            asyncio.run(entry._scan_now())
        assert entry._status.controls[0].value != REASON
        assert entry._status.controls[0].value == REFUSED

    def test_a_lookup_with_the_server_unreachable_is_shown_once(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_isbn.side_effect = httpx.ConnectError("refused")
        notifier = MagicMock()
        with patch.object(isbn_entry, "make_notifier", return_value=notifier):
            entry = IsbnEntry(_page(), api, on_found=lambda c: None)
        entry.field.value = GOOD
        entry.lookup()
        notifier.assert_called_once_with("Cannot reach server", error=True)


class TestFoundIsbnFromAWorkerThread:
    """A lookup runs on a worker thread (run_thread): the found book still opens, with no error shown."""

    def test_a_found_isbn_opens_its_book_and_shows_no_error(self):
        api = MagicMock(spec=ApiClient)
        api.token = None
        api.catalog_isbn.return_value = _found()
        page = _page()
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
        page = _page()
        api = MagicMock(spec=ApiClient)
        api.token = None
        found = []

        def answer(isbn13, language):
            page.route = "/home"  # the reader navigates away while the lookup is out
            return _found()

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
        entry = IsbnEntry(_page(), api, on_found=found.append)
        asked = []

        def answer(isbn13, language):
            asked.append(isbn13)
            if len(asked) == 1:
                entry.field.value = OTHER  # the second tap (Enter, then the button) lands while the first is out
                entry.lookup()
            return _found()

        api.catalog_isbn.side_effect = answer
        entry.field.value = GOOD
        entry.lookup()
        assert [card["isbn"] for card in found] == [OTHER13]

    def test_a_failure_of_a_lookup_the_reader_has_left_shows_nothing(self):
        page = _page()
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
