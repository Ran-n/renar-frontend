#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:34:14.146886
Revised: 2026/12/14 19:12:10.207879


A book's edition (TODO 66): the line under the authors ("Edition: ... ▾")
and the inline list that opens under it. The list pages through the work's
editions (50 a page, the app's language first, then "Other languages").
Choosing one sends PATCH edition_id; the server's entry comes
back and the page redraws from it.
"""

import threading
from collections.abc import Callable

import flet as ft

from api_client import ApiClient, ApiError
from book_labels import edition_line, edition_tag, language_name, marc_language, pages_text
from i18n import get_lang, tr
from views.home.isbn_entry import IsbnEntry
from views.home.newest_save import NewestSave
from views.load_failure import failure_with_retry
from views.ui import api_error_message, handle_401, loading_row, make_notifier, poster_image

EDITIONS_PAGE = 50
THUMB_WIDTH = 40
THUMB_HEIGHT = 60


class EditionPicker:
    """The edition line and its inline list for one owned book.

    ``on_chosen`` gets the entry the server returned after a choice."""

    def __init__(self, page: ft.Page, api: ApiClient, entry: dict, *, on_chosen: Callable[[dict], None]):
        self._page = page
        self._api = api
        self._entry = entry
        self._on_chosen = on_chosen
        # the newest choice wins, as on the style pages: a second tap is sent once the first is answered, and only the
        # newest answer redraws the picker, so the screen never shows an edition the reader has moved off
        self._saves = NewestSave(page, api, lambda body: api.update_media(entry["id"], body), initial=None)
        self._held: object = None  # the last answer the server gave: the edition it holds
        self._shown: object = None  # the answer the picker was last redrawn from
        self._ = tr(page)
        self._offset = 0
        self._loaded: list[dict] = []
        self._busy = threading.Lock()  # one page at a time: a double tap must not load the same offset twice
        self._open = False
        self._rows = ft.Column(spacing=6, visible=False)
        self._more = ft.TextButton(self._("Show more"), visible=False, on_click=self._on_more)
        self._line = ft.Text(edition_line(entry, self._), size=14, expand=True)
        self._tag = ft.Container(
            content=ft.Text(self._tag_text(), size=11),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=6,
            padding=ft.Padding.symmetric(vertical=2, horizontal=8),
        )
        self._toggle = ft.Container(
            content=ft.Row([self._line, self._tag, ft.Icon(ft.Icons.EXPAND_MORE, size=18)], spacing=8),
            on_click=self._on_toggle,
            ink=True,
            border_radius=8,
            padding=ft.Padding.symmetric(vertical=6),
        )
        self._tag.visible = edition_tag(entry) is not None
        self._isbn = IsbnEntry(page, api, on_found=self._use_found)
        self._isbn_panel = ft.Container(content=self._isbn.control(), visible=False)
        self._isbn_toggle = ft.TextButton(self._("Type the ISBN"), on_click=self._on_isbn_toggle)

    def control(self) -> ft.Column:
        return ft.Column(
            [self._toggle, self._rows, self._more, self._isbn_toggle, self._isbn_panel], spacing=4, tight=True
        )

    def _on_isbn_toggle(self, e=None) -> None:
        self._isbn_panel.visible = not self._isbn_panel.visible
        self._page.update()

    def _use_found(self, catalog: dict) -> None:
        """An ISBN the reader typed names this book's edition: choose it (on the lookup's thread)."""
        self._save({"isbn": catalog["isbn"]})

    def _tag_text(self) -> str:
        tag = edition_tag(self._entry)
        return self._(tag) if tag else ""

    def _on_toggle(self, e=None) -> None:
        self._open = not self._open
        self._rows.visible = self._open
        if self._open and not self._loaded:
            self._page.run_thread(self._load_page)
        self._page.update()

    def _on_more(self, e=None) -> None:
        self._more.disabled = True
        self._page.update()
        self._page.run_thread(self._load_page)

    def _load_page(self) -> None:
        if not self._busy.acquire(blocking=False):
            return  # a page is already on its way
        try:
            self._fetch_page()
        finally:
            self._more.disabled = False
            self._busy.release()
            self._page.update()

    def _fetch_page(self) -> None:
        title_id = self._entry.get("title_id")
        if not title_id:
            return
        try:
            page_rows = self._api.catalog_editions(title_id, language=get_lang(self._page), offset=self._offset)
        except Exception as err:
            self._page_failed(err)
            return
        self._offset += len(page_rows)
        self._loaded.extend(page_rows)
        self._more.visible = len(page_rows) == EDITIONS_PAGE
        self._rows.controls = self._row_controls()
        self._page.update()

    def _page_failed(self, err: BaseException) -> None:
        """A failed page of editions. With none listed yet, the error replaces the (empty) list, with a "Try again";
        after that the list on screen stays and a notice says the next page did not load. A 401 sends the reader to
        log in instead."""
        if isinstance(err, ApiError) and handle_401(self._page, self._api, err):
            return
        message = api_error_message(err, self._)  # logs it once
        if self._loaded:
            make_notifier(self._page)(message, error=True)
            return
        self._rows.controls = [failure_with_retry(self._page, message, self._retry_first)]
        self._page.update()

    def _retry_first(self) -> None:
        self._rows.controls = [loading_row(self._page)]
        self._page.update()
        self._page.run_thread(self._load_page)

    def _row_controls(self) -> list[ft.Control]:
        """Every loaded edition, with an "Other languages" header before the first one not in the app's language."""
        if not self._loaded:
            return [ft.Text(self._("No editions listed"), size=13)]
        app_marc = marc_language(get_lang(self._page))
        controls: list[ft.Control] = []
        header_shown = False
        for edition in self._loaded:
            if edition.get("language") != app_marc and not header_shown:
                controls.append(ft.Text(self._("Other languages"), size=12, color=ft.Colors.ON_SURFACE_VARIANT))
                header_shown = True
            controls.append(self._row(edition))
        return controls

    def _row(self, edition: dict) -> ft.Control:
        chosen = edition["edition_id"]
        current = (self._entry.get("edition") or {}).get("edition_id") == chosen
        facts = [edition.get("publisher"), str(edition["publish_year"]) if edition.get("publish_year") else None]
        if edition.get("page_count"):
            facts.append(pages_text(edition["page_count"], self._))
        facts.append(language_name(edition.get("language")))
        thumb = poster_image(
            self._api, edition.get("poster_url"), ft.Icons.MENU_BOOK, width=THUMB_WIDTH, height=THUMB_HEIGHT, size=None
        )
        return ft.Container(
            content=ft.Row(
                [
                    thumb,
                    ft.Column([ft.Text(" · ".join(f for f in facts if f), size=13)], expand=True, spacing=2),
                    ft.Icon(ft.Icons.CHECK_CIRCLE if current else ft.Icons.CIRCLE_OUTLINED, size=18),
                ],
                spacing=10,
            ),
            on_click=None if current else (lambda e: self._save({"edition_id": chosen})),
            ink=True,
            padding=ft.Padding.symmetric(vertical=4),
        )

    def _save(self, body: dict) -> None:
        """Send a choice (a tap, or an ISBN the reader typed). Callable from any thread."""
        self._saves.choose(body, self._saved)

    def _saved(self, answer: object, error: str | None, newest: bool) -> None:
        """Every failure is shown; only the newest choice's answer redraws the picker. A success a newer tap overtook is
        kept: when the newest choice then fails, the picker goes back to the edition the server holds."""
        if error is None:
            self._held = answer
            if newest:
                self._show(answer)
            return
        make_notifier(self._page)(error, error=True)  # the failure is logged where it was caught
        if newest and self._held is not None and self._held is not self._shown:
            self._show(self._held)

    def _show(self, answer: object) -> None:
        self._shown = answer
        self._on_chosen(answer)
