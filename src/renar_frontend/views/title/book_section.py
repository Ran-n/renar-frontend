#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:03:49.891579
Revised: 2026/12/16 00:02:27.566653


A book's page body (TODO 63): cover, title, kind, authors and pages, the
description and genres from the catalog, the reader's status, page
progress and their own edition's page count. A book has no film or series parts, so
none of the film or show sections are built for one.
"""

import threading
from collections.abc import Callable

import flet as ft

from api_client import ApiClient, ApiError
from book_labels import is_plain_digits, kind_label, pages_text
from branding.text_colors import text_primary
from i18n import get_lang, tr
from media_labels import status_options
from views.home.explore_books import book_add_payload
from views.single_action import SingleAction
from views.title.adaptations_row import fill_book_row, link_slot
from views.title.book_progress import PageProgress, parse_page
from views.title.edition_picker import EditionPicker
from views.ui import api_error_message, handle_401, make_notifier, poster_image, tag_pill

COVER_WIDTH = 120
MAX_RATING = 100
# renar-backend's LIBRARY_NOTES_MAX: longer notes are refused with a 422
NOTES_MAX = 10_000
COVER_HEIGHT = 180


class BookSection:
    """Builds a book's page controls. ``reload`` re-reads the page after
    the reader changes something, so every part shows the server's answer."""

    def __init__(self, page: ft.Page, api: ApiClient, reload: Callable[[], None]):
        self._page = page
        self._api = api
        self._reload = reload
        self._ = tr(page)
        self._notify = make_notifier(page)
        # one of the page's one-shot buttons (read again, use this edition, add) at a time: a second tap is refused
        self._once = SingleAction(page, api, lambda msg: self._notify(msg, error=True))
        self._sending: set[tuple] = set()  # the field saves on their way, by field: Enter and blur send one request
        self._sending_lock = threading.Lock()
        self._notes_field: ft.TextField | None = None  # the Notes field last built: a rebuild carries its unsaved text

    def controls(self, entry: dict | None, catalog: dict, details: dict) -> list[ft.Control]:
        """The page's controls for a library ``entry`` (None when the book
        isn't in the library yet, then ``catalog`` is the Explore card)."""
        source = entry or catalog
        self._catalog = catalog
        self._links = link_slot()
        controls: list[ft.Control] = [self._header(source, entry, details)]
        title_id = source.get("title_id")
        if title_id:
            self._page.run_thread(lambda: fill_book_row(self._page, self._api, title_id, slot=self._links))
        if details.get("overview"):
            controls.append(ft.Text(details["overview"], size=14))
        if details.get("genres"):
            controls.append(ft.Row([tag_pill(genre, size=12) for genre in details["genres"][:6]], wrap=True, spacing=6))
        controls.append(self._links)
        if entry is None:
            add = ft.FilledButton(
                self._("Add to library"),
                icon=ft.Icons.ADD,
                on_click=lambda e: self._once_then_reload(
                    e.control, lambda: self._api.create_media(book_add_payload(catalog, get_lang(self._page)))
                ),
            )
            controls.append(add)
            return controls
        controls.extend(self._owned(entry))
        return controls

    def _header(self, source: dict, entry: dict | None, details: dict) -> ft.Row:
        authors = ", ".join(a["name"] for a in source.get("authors") or [])
        pages = source.get("page_count") or (entry or {}).get("page_count")
        facts = [ft.Text(self._(kind_label("book")), size=13, color=text_primary())]
        if source.get("year"):
            facts.append(ft.Text(str(source["year"]), size=13))
        if authors:
            facts.append(ft.Text(authors, size=14, weight=ft.FontWeight.W_500))
        if pages:
            facts.append(ft.Text(pages_text(pages, self._), size=13))
        title = ft.Column(
            [ft.Text(source.get("title", "?"), size=22, weight=ft.FontWeight.W_700), *facts],
            spacing=4,
            expand=True,
        )
        cover = poster_image(
            self._api,
            ((entry or {}).get("edition") or {}).get("poster_url") or source.get("poster_url"),
            ft.Icons.MENU_BOOK,
            width=COVER_WIDTH,
            height=COVER_HEIGHT,
            size=None,
            border_radius=8,
            icon_size=40,
        )
        return ft.Row([cover, title], spacing=16, vertical_alignment=ft.CrossAxisAlignment.START)

    def _owned(self, entry: dict) -> list[ft.Control]:
        status = ft.Dropdown(
            label=self._("Status"),
            value=entry["status"],
            width=200,
            dense=True,
            options=[ft.dropdown.Option(v, self._(lbl)) for v, lbl in status_options("book")],
            on_select=lambda e: self._page.run_thread(self._set_status, entry["id"], e.control.value),
        )
        progress = PageProgress(self._page, self._api, entry, on_saved=lambda _entry: self._reload())
        picker = EditionPicker(self._page, self._api, entry, on_chosen=lambda _entry: self._reload())
        return [
            *self._scanned_edition(entry),
            picker.control(),
            status,
            progress.control(),
            self._edition_pages(entry),
            *self._rating_and_notes(entry),
            *self._read_again(entry),
        ]

    def _read_again(self, entry: dict) -> list[ft.Control]:
        """A finished book offers a new read-through (the rewatch record, as for a film), labelled "Read again"."""
        if entry.get("status") != "completed":
            return []
        again = ft.TextButton(
            self._("Read again"),
            icon=ft.Icons.REPLAY,
            on_click=lambda e: self._once_then_reload(e.control, lambda: self._api.rewatch(entry["id"])),
        )
        return [again]

    def _once_then_reload(self, control: ft.Control, send: Callable[[], object]) -> None:
        """One of the page's one-shot requests, sent from the click: a second tap while it is on its way is refused.
        On success the control stays disabled until the reload replaces it, so a tap in between is refused too."""

        def settled() -> None:
            control.disabled = True
            self._reload()

        self._once.run(send, on_success=settled, busy_control=control)

    def _scanned_edition(self, entry: dict) -> list[ft.Control]:
        """Use this edition: offered for a book scanned or typed whose edition differs from the reader's."""
        isbn = self._catalog.get("isbn")
        if not isbn or (entry.get("edition") or {}).get("isbn_13") == isbn:
            return []
        use = ft.FilledTonalButton(
            self._("Use this edition"),
            icon=ft.Icons.CHECK,
            on_click=lambda e: self._once_then_reload(
                e.control, lambda: self._api.update_media(entry["id"], {"isbn": isbn})
            ),
        )
        return [use]

    def _edition_pages(self, entry: dict) -> ft.Control:
        """ "My edition", edited in place. Empty clears it, so the work's count is used again."""
        mine = entry.get("edition_pages")
        field = ft.TextField(
            label=self._("My edition"),
            value=str(mine) if mine else "",
            keyboard_type=ft.KeyboardType.NUMBER,
            width=200,
            dense=True,
            suffix=ft.Text(self._("pages")),
        )
        field.on_submit = lambda e: self._page.run_thread(
            self._send_once, ("edition_pages", entry["id"]), lambda: self._save_edition_pages(entry, field, True)
        )
        field.on_blur = lambda e: self._page.run_thread(
            self._send_once, ("edition_pages", entry["id"]), lambda: self._save_edition_pages(entry, field, False)
        )
        return field

    def _send_once(self, key: tuple, save: Callable[[], None]) -> None:
        """Runs one field's save unless a save of the same field is on its way: Enter and then the blur of one edit
        send one request (as PageProgress's save does)."""
        with self._sending_lock:
            if key in self._sending:
                return
            self._sending.add(key)
        try:
            save()
        finally:
            with self._sending_lock:
                self._sending.discard(key)

    def _save_edition_pages(self, entry: dict, field: ft.TextField, from_enter: bool) -> None:
        raw = (field.value or "").strip()
        pages = parse_page(raw) if raw else None
        if raw and (pages is None or pages < 1):
            self._refuse_field(field, self._("Enter a page number"), from_enter)
            return
        if pages == (entry.get("edition_pages") or None):
            return
        try:
            self._api.update_media(entry["id"], {"edition_pages": pages})
        except Exception as err:
            self._refuse_with(field, err, from_enter)
            return
        entry["edition_pages"] = pages  # the saved value: a later blur of this edit finds nothing to send
        field.error_text = None
        self._reload()

    def _refuse_with(self, field: ft.TextField, err: Exception, from_enter: bool) -> None:
        """A failed save shows its line in the field; a 401 has already sent the reader to log in."""
        message = self._error_line(err)
        if message is not None:
            self._refuse_field(field, message, from_enter)

    def _refuse_field(self, field: ft.TextField, message: str, from_enter: bool) -> None:
        """Show why a value was refused; the cursor goes back to the field only after Enter."""
        field.error_text = message
        self._page.update()
        if from_enter:
            self._page.run_task(field.focus)

    def _rating_and_notes(self, entry: dict) -> list[ft.Control]:
        """The reader's own rating (1 to 100; empty clears it) and notes, edited in place."""
        rating = ft.TextField(
            label=self._("Rating"),
            value=str(entry["rating"]) if entry.get("rating") else "",
            keyboard_type=ft.KeyboardType.NUMBER,
            width=140,
            dense=True,
            suffix=ft.Text("/100"),
        )
        notes = ft.TextField(
            label=self._("Notes"),
            value=self._notes_to_show(entry),
            multiline=True,
            min_lines=1,
            max_lines=4,
            dense=True,
            max_length=NOTES_MAX,
            counter="",  # no "0/10000" under every note: the cap is far past a usual one
        )
        rating.on_submit = lambda e: self._page.run_thread(
            self._send_once, ("rating", entry["id"]), lambda: self._save_rating(entry, rating, True)
        )
        rating.on_blur = lambda e: self._page.run_thread(
            self._send_once, ("rating", entry["id"]), lambda: self._save_rating(entry, rating, False)
        )
        notes.on_blur = lambda e: self._page.run_thread(self._save_notes, entry, notes)
        self._notes_field = notes
        return [rating, notes]

    def _notes_to_show(self, entry: dict) -> str:
        """The Notes for a new field: the text typed on the field it replaces when that text is not saved yet (a
        failed save, or a rating saved meanwhile), so its next blur saves it. Else the saved notes."""
        saved = entry.get("notes") or ""
        if self._notes_field is None:
            return saved
        typed = self._notes_field.value or ""
        return typed if typed != saved else saved

    def _save_rating(self, entry: dict, field: ft.TextField, from_enter: bool) -> None:
        raw = (field.value or "").strip()
        if raw and (not is_plain_digits(raw) or not 1 <= int(raw) <= MAX_RATING):
            self._refuse_field(field, self._("Enter a rating from 1 to 100"), from_enter)
            return
        value = int(raw) if raw else None
        if value == (entry.get("rating") or None):
            return
        try:
            self._api.update_media(entry["id"], {"rating": value})
        except Exception as err:
            self._refuse_with(field, err, from_enter)
            return
        entry["rating"] = value  # the saved value: a later blur of this edit finds nothing to send
        field.error_text = None
        self._reload()

    def _save_notes(self, entry: dict, field: ft.TextField) -> None:
        text = field.value or ""
        if text == (entry.get("notes") or ""):
            return
        try:
            self._api.update_media(entry["id"], {"notes": text or None})
        except Exception as err:
            self._show_error(err)  # the text stays in the field, unsaved: its next blur sends it again
            return
        entry["notes"] = text or None  # the saved value: the reload carries nothing over
        self._reload()

    def _set_status(self, item_id: int, status: str) -> None:
        try:
            self._api.update_media(item_id, {"status": status})
        except Exception as err:
            self._show_error(err)
            return
        self._reload()

    def _show_error(self, err: BaseException) -> None:
        message = self._error_line(err)
        if message is not None:
            self._notify(message, error=True)

    def _error_line(self, err: BaseException) -> str | None:
        """The line for a failed call, logged once by api_error_message; None when a 401 sent the reader to log in."""
        if isinstance(err, ApiError) and handle_401(self._page, self._api, err):
            return None
        return api_error_message(err, self._)
