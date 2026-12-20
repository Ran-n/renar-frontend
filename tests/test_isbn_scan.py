#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/20 00:34:09.821384
Revised: 2026/12/20 02:43:17.046825

Scanning a book's barcode (barcode_scanner.py and the scan half of views/home/isbn_entry.py, TODO 67): the camera
is released on every exit, only book barcodes count, closing the camera leaves the screen as it was, and every other
end of a scan is shown in the ISBN panel."""

import asyncio
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import httpx
import pytest
from _isbn_fakes import GOOD, GOOD13, TEXTS, FakeCamera, FakeScanner, isbn_page

from api_client import ApiClient
from barcode_scanner import (
    FletScanner,
    NoScanner,
    NotABookBarcode,
    PermissionDenied,
    ScanFailed,
    ScannerUnavailable,
    TypeIsbnInstead,
    scan_book_isbn,
    scanner_for_this_build,
)
from branding.text_colors import text_error
from views.home import isbn_entry
from views.home.isbn_entry import IsbnEntry, barcode_button, scanner_available


class TestScanner:
    def test_a_book_barcode_is_returned_and_the_camera_is_released(self):
        scanner = FakeScanner(code=GOOD13)
        assert asyncio.run(scan_book_isbn(scanner, TEXTS)) == GOOD13
        assert scanner.stopped == 1

    def test_a_product_barcode_is_not_a_book(self):
        scanner = FakeScanner(code="4006381333931")
        with pytest.raises(NotABookBarcode):
            asyncio.run(scan_book_isbn(scanner, TEXTS))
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
        assert scanner_available(isbn_page()) is False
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
            "reason": TEXTS.reason,
            "type_isbn": TEXTS.type_isbn,
            "light": TEXTS.light,
        }
        assert camera.calls[0][1] > 0

    def test_a_closed_camera_gives_nothing(self):
        assert asyncio.run(FletScanner(FakeCamera("")).scan(TEXTS)) is None

    def test_choosing_to_type_is_not_a_closed_camera(self):
        with pytest.raises(TypeIsbnInstead):
            asyncio.run(FletScanner(FakeCamera("type")).scan(TEXTS))

    def test_refused_permission_is_refused(self):
        with pytest.raises(PermissionDenied):
            asyncio.run(FletScanner(FakeCamera("denied")).scan(TEXTS))

    def test_a_native_error_is_a_scan_failure(self):
        with pytest.raises(ScanFailed, match="no camera"):
            asyncio.run(FletScanner(FakeCamera("error:no camera")).scan(TEXTS))


REFUSED = "Camera access was refused. Allow it in the system settings, or type the ISBN."


class TestBarcodeButton:
    """Explore's Books button (item 67): the camera where the build has one, the typed-ISBN panel where it doesn't."""

    def _button(self, *, camera: bool):
        page = isbn_page()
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
        assert panel.visible is False  # nothing to say yet: the screen keeps its place behind the camera

    def _scan(self, entry, **outcome):
        with patch.object(isbn_entry, "scan_book_isbn", new=AsyncMock(**outcome)):
            asyncio.run(entry._scan_now())

    def test_closing_the_camera_leaves_the_screen_as_it_was(self):
        _button, entry, panel = self._button(camera=True)
        self._scan(entry, return_value=None)
        assert panel.visible is False
        assert entry._status.controls == []

    def test_choosing_to_type_opens_the_field_with_the_cursor_in_it(self):
        _button, entry, panel = self._button(camera=True)
        entry.field.focus = AsyncMock()
        self._scan(entry, side_effect=TypeIsbnInstead("type"))
        assert panel.visible is True
        assert entry._status.controls == []
        entry.field.focus.assert_awaited_once_with()

    @pytest.mark.parametrize(
        ("error", "line"),
        [
            (NotABookBarcode("4006381333931"), "That's not a book barcode"),
            (
                PermissionDenied("denied"),
                "Camera access was refused. Allow it in the system settings, or type the ISBN.",
            ),
            (ScanFailed("no camera"), "Couldn't scan the barcode"),
        ],
    )
    def test_a_scan_that_went_wrong_opens_the_panel_with_why(self, error, line):
        _button, entry, panel = self._button(camera=True)
        self._scan(entry, side_effect=error)
        assert panel.visible is True
        assert [row.value for row in entry._status.controls] == [line]

    def test_a_scanned_book_shows_its_isbn_being_looked_up(self):
        _button, entry, panel = self._button(camera=True)
        entry.lookup = MagicMock()
        self._scan(entry, return_value=GOOD13)
        assert panel.visible is True
        assert entry.field.value == GOOD13
        entry.lookup.assert_called_once_with()

    def test_the_panel_has_one_way_to_close_and_no_second_scan_button(self):
        _button, entry, panel = self._button(camera=True)
        assert entry._scan.visible is False
        assert entry.field.suffix_icon is entry._close, "in the row it wrapped alone onto a second line on a phone"
        self._scan(entry, side_effect=ScanFailed("no camera"))
        entry.field.error_text = "old"
        entry._close.on_click(None)
        assert panel.visible is False
        assert entry._status.controls == []
        assert entry.field.error_text is None

    def test_outside_a_panel_the_entry_keeps_its_own_scan_button(self):
        entry = IsbnEntry(isbn_page(), MagicMock(spec=ApiClient), on_found=lambda card: None)
        assert entry.field.suffix_icon is None

    def test_without_a_camera_the_button_types_the_isbn_panel_open_and_shut(self):
        button, entry, panel = self._button(camera=False)
        entry.scan = MagicMock()
        assert button.tooltip == "Type the ISBN"
        button.on_click(None)
        assert panel.visible is True
        button.on_click(None)
        assert panel.visible is False
        entry.scan.assert_not_called()

    def test_the_camera_gets_the_reason_and_a_refusal_says_why_in_the_panel(self):
        button, entry, panel = self._button(camera=True)
        seen = []

        async def refuse(scanner, texts):
            seen.append((texts.reason, list(entry._status.controls)))
            raise PermissionDenied("denied")

        with patch.object(isbn_entry, "scan_book_isbn", new=AsyncMock(side_effect=refuse)):
            asyncio.run(entry._scan_now())
        assert seen == [("Allow the camera to read the ISBN barcode on a book", [])]
        assert entry._status.controls[0].value == REFUSED
        assert entry._status.controls[0].color == text_error()
        assert entry.field.value in (None, "")


class TestScanFailures:
    """Every way a scan can fail ends with a visible line that says why."""

    def _entry(self):
        api = MagicMock(spec=ApiClient)
        return IsbnEntry(isbn_page(), api, on_found=lambda c: None), api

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

    def test_a_refused_camera_says_how_to_allow_it(self):
        entry, _api = self._entry()
        with patch.object(isbn_entry, "scan_book_isbn", new=AsyncMock(side_effect=PermissionDenied("no"))):
            asyncio.run(entry._scan_now())
        assert entry._status.controls[0].value == REFUSED

    def test_a_lookup_with_the_server_unreachable_is_shown_once(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_isbn.side_effect = httpx.ConnectError("refused")
        notifier = MagicMock()
        with patch.object(isbn_entry, "make_notifier", return_value=notifier):
            entry = IsbnEntry(isbn_page(), api, on_found=lambda c: None)
        entry.field.value = GOOD
        entry.lookup()
        notifier.assert_called_once_with("Cannot reach server", error=True)
