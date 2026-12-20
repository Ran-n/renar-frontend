#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:34:14.829212
Revised: 2026/12/20 02:43:03.669915


Typing a book's ISBN (TODO 67): an inline field with its check digit verified
before any request, a lookup through GET /catalog/isbn/{isbn}, and the outcomes
the item names: found (the book opens with that edition), not found (the
message and "Search by title"), a refused ISBN (the field's error), and any
other failure (the usual SnackBar). The scan button appears only where a
scanner exists (barcode_scanner.scanner_for_this_build).
"""

import logging
import threading
from collections.abc import Callable

import flet as ft

from api_client import ApiClient, ApiError
from barcode_scanner import (
    NoScanner,
    NotABookBarcode,
    PermissionDenied,
    ScannerUnavailable,
    ScanTexts,
    TypeIsbnInstead,
    scan_book_isbn,
    scanner_for_this_build,
)
from branding.text_colors import text_error
from i18n import get_lang, tr
from isbn_rules import isbn_problem, normalise_isbn
from views.ui import api_error_message, handle_401, make_notifier, navigate_safe

_log = logging.getLogger(__name__)

NOT_FOUND = 404
REFUSED = 422
ISBN_FIELD_WIDTH = 240


def is_android(page: ft.Page) -> bool:
    return page.platform == ft.PagePlatform.ANDROID


def scanner_available(page: ft.Page) -> bool:
    return not isinstance(scanner_for_this_build(is_android(page)), NoScanner)


def open_scanned_book(page: ft.Page, catalog: dict) -> None:
    """Open a book found by its ISBN, as a catalog card (the page adds it with that edition)."""
    page.session.store.set("title_ctx", {"catalog": catalog, "media_type": "book", "back": "/explore"})
    navigate_safe(page, "/title")  # runs on the lookup's worker thread: page.navigate needs the UI loop there


class IsbnEntry:
    """The inline ISBN field and its outcomes. ``on_found`` gets the catalog card of the book the
    ISBN names, with ``isbn`` (ISBN-13) and the edition's cover. ``on_search_title`` is offered
    only when given (Explore has a book search to send the reader to)."""

    def __init__(
        self,
        page: ft.Page,
        api: ApiClient,
        *,
        on_found: Callable[[dict], None],
        on_search_title: Callable[[], None] | None = None,
    ):
        self._page = page
        self._api = api
        self._on_found = on_found
        self._on_search_title = on_search_title
        self._ = tr(page)
        self._notify = make_notifier(page)
        self._lock = threading.Lock()  # the lookups run on workers: the newest one is the only one that acts
        self._latest = 0
        self.field = ft.TextField(
            hint_text=self._("Type the ISBN"),
            width=ISBN_FIELD_WIDTH,
            dense=True,
            keyboard_type=ft.KeyboardType.NUMBER,
            on_submit=lambda e: page.run_thread(self.lookup),
        )
        self._status = ft.Column(spacing=6, tight=True)
        self._scan = ft.IconButton(
            ft.Icons.QR_CODE_SCANNER,
            tooltip=self._("Scan barcode"),
            visible=scanner_available(page),
            on_click=lambda e: self.scan(),
        )
        self._close = ft.IconButton(ft.Icons.CLOSE, tooltip=self._("Close"), on_click=lambda e: self._show_panel(False))
        self._panel: ft.Container | None = None  # set by dock()
        self._lookup_button = ft.FilledTonalButton(
            self._("Look up"), icon=ft.Icons.SEARCH, on_click=lambda e: page.run_thread(self.lookup)
        )

    def control(self) -> ft.Column:
        return ft.Column(
            [
                ft.Row([self.field, self._lookup_button, self._scan], spacing=8, wrap=True),
                self._status,
            ],
            spacing=8,
            tight=True,
        )

    def dock(self, panel: ft.Container) -> None:
        """Live in ``panel``, hidden until there is something to read or type. The scan button is then the one that
        opens the camera from outside, and the field carries the panel's close button: in the row, it wrapped alone
        onto a second line on a phone."""
        self._panel = panel
        self._scan.visible = False
        self.field.suffix_icon = self._close

    def _show_panel(self, visible: bool) -> None:
        if not visible:
            self._status.controls = []
            self.field.error_text = None
        if self._panel is not None:
            self._panel.visible = visible
        self._page.update()

    def lookup(self) -> None:
        """Check the typed ISBN, then ask the backend for its book and edition. Only the newest lookup acts, and only
        while the page is still the one it started on: a reader who has left the screen is not sent to a book."""
        token, route = self._start_lookup()
        text = self.field.value or ""
        problem = isbn_problem(text)
        if problem is not None:
            self._refuse(self._(problem))
            return
        isbn13 = normalise_isbn(text)
        self.field.error_text = None
        self._status.controls = [ft.ProgressRing(width=18, height=18, stroke_width=2)]
        self._page.update()
        try:
            found = self._api.catalog_isbn(isbn13, language=get_lang(self._page))
        except Exception as err:
            self._failed(err, token, route)
            return
        if not self._is_current(token, route):
            return
        self._status.controls = []
        try:
            self._on_found(self._card(found, isbn13))
        except Exception as err:
            self._notify(api_error_message(err, self._), error=True)  # logs the failure once
            return
        self._page.update()

    def _start_lookup(self) -> tuple[int, str | None]:
        """Number this lookup as the newest, and note the route it starts on."""
        with self._lock:
            self._latest += 1
            return self._latest, self._page.route

    def _is_current(self, token: int, route: str | None) -> bool:
        with self._lock:
            return token == self._latest and self._page.route == route

    def _card(self, found: dict, isbn13: str) -> dict:
        book, edition = found["book"], found.get("edition") or {}
        return {**book, "isbn": isbn13, "poster_url": edition.get("poster_url") or book.get("poster_url")}

    def _failed(self, err: Exception, token: int, route: str | None) -> None:
        """A failed lookup. A 401 ends the session whatever screen is up; every other outcome is shown only while this
        lookup is still the newest on the page it started on."""
        if isinstance(err, ApiError) and handle_401(self._page, self._api, err):
            return
        if isinstance(err, ApiError) and err.status_code == NOT_FOUND:
            if self._is_current(token, route):
                self._not_found()
            return
        message = api_error_message(err, self._)  # logs the failure once, shown or not
        if not self._is_current(token, route):
            return
        if isinstance(err, ApiError) and err.status_code == REFUSED:
            self._refuse(message)
        else:
            self._status.controls = []
            self._notify(message, error=True)
            self._page.update()

    def _not_found(self) -> None:
        """The book isn't known: say so, and offer a title search when there is one."""
        rows: list[ft.Control] = [ft.Text(self._("No book with that ISBN"), color=text_error())]
        if self._on_search_title is not None:
            rows.append(ft.TextButton(self._("Search by title"), on_click=lambda e: self._on_search_title()))
        self._status.controls = rows
        self._page.update()

    def _refuse(self, message: str) -> None:
        """Show why the ISBN was refused, in the field, and put the cursor back there."""
        self._status.controls = []
        self.field.error_text = message
        self._page.update()
        self._page.run_task(self.field.focus)

    def scan(self) -> None:
        """Scan a book barcode into the field and look it up. No scanner: the field stays the way in."""
        self._page.run_task(self._scan_now)

    async def _scan_now(self) -> None:
        texts = ScanTexts(
            title=self._("Scan a book's barcode"),
            hint=self._("Point the camera at the barcode on the back of the book"),
            not_book=self._("That's not a book barcode"),
            close=self._("Close"),
            reason=self._("Allow the camera to read the ISBN barcode on a book"),
            type_isbn=self._("Type the ISBN"),
            light=self._("Light on or off"),
        )
        try:
            isbn = await scan_book_isbn(scanner_for_this_build(is_android(self._page)), texts)
        except ScannerUnavailable:
            self._scan.visible = False
            self._show_panel(True)
            return
        except TypeIsbnInstead:
            self._show_panel(True)
            await self.field.focus()
            return
        except NotABookBarcode:
            self._show_scan_problem(self._("That's not a book barcode"))
            return
        except PermissionDenied:
            self._show_scan_problem(
                self._("Camera access was refused. Allow it in the system settings, or type the ISBN.")
            )
            return
        except Exception:  # includes ScanFailed: logged here, once
            _log.warning("could not scan a book's barcode", exc_info=True)
            self._show_scan_problem(self._("Couldn't scan the barcode"))
            return
        if isbn is None:  # the reader closed the camera: the screen stays as it was
            return
        self.field.value = isbn
        self._show_panel(True)
        self._page.run_thread(self.lookup)

    def _show_scan_problem(self, message: str) -> None:
        self._status.controls = [ft.Text(message, color=text_error(), size=13)]
        self._show_panel(True)


def barcode_button(page: ft.Page, entry: IsbnEntry, panel: ft.Container) -> ft.IconButton:
    """Explore's Books button (item 67). Where the build has a camera it opens the camera, and the panel shows only
    when the scan has something to say (a code being looked up, a refusal, a failure) or the reader chose to type; where
    it has none, the button shows and hides the typed-ISBN panel."""
    _ = tr(page)
    camera = scanner_available(page)
    if camera:
        entry.dock(panel)

    def on_click(e: ft.ControlEvent) -> None:
        if camera:
            entry.scan()
        else:
            panel.visible = not panel.visible
            page.update()

    return ft.IconButton(
        ft.Icons.QR_CODE_SCANNER,
        tooltip=_("Scan barcode") if camera else _("Type the ISBN"),
        on_click=on_click,
    )
