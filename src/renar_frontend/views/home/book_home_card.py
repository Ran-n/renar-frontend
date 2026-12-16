#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:09:12.736491
Revised: 2026/12/14 18:43:18.681264


Home's card for a book being read (TODO 63): the cover, title and author,
"Page 50 of 500 · 10%", the inline page field and bar, and quick buttons
"+10" and "+25" (or "Mark as read" on the last page). A book never gets
"Mark as watched".
"""

import logging

import flet as ft

from api_client import ApiClient
from book_labels import page_line, progress_percent
from branding.text_colors import text_primary
from i18n import tr
from views.home.quick_pages import QuickPages
from views.library.library_view import shown_title
from views.single_action import SingleAction
from views.title.adaptations_row import fetch_links, hint_text, report_link_failure
from views.title.book_progress import PageProgress
from views.ui import make_notifier, poster_image

_log = logging.getLogger(__name__)

COVER_WIDTH = 64
COVER_HEIGHT = 96
QUICK_STEPS = (10, 25)

# each book's links to film and series, read once per session and per account (the links carry the account's
# own "in library" flags): Home asks for them at most once a book
_LINKS: dict[tuple[int | None, int], list[dict]] = {}


def _line(entry: dict, _) -> str:
    """ "Page 50 of 500 · 10%" when the total is known, "Page 50" when not."""
    pages = entry.get("pages_read") or 0
    total = entry.get("pages_total")
    percent = progress_percent(pages, total)
    if total and percent is not None:
        return _("Page {n} of {total} · {percent}%").format(n=pages, total=total, percent=percent)
    return page_line(entry, _) or ""


def _is_last_page(entry: dict) -> bool:
    total = entry.get("pages_total")
    return bool(total) and (entry.get("pages_read") or 0) >= total


def open_book(page: ft.Page, item: dict) -> None:
    """Open a book's page from Home, back to Home."""
    page.session.store.set("title_ctx", {"item_id": item["id"], "back": "/home", "media_type": "book"})
    page.navigate("/title")


class BookCard:
    """One book on Home. ``on_changed`` reloads Home after the server saved a change."""

    def __init__(self, page: ft.Page, api: ApiClient, item: dict, *, on_changed):
        self._page = page
        self._api = api
        self._item = item
        self._on_changed = on_changed
        self._ = tr(page)
        self._progress = PageProgress(page, api, item, on_saved=lambda _entry: on_changed())
        self._quick = QuickPages(page, api, item, on_answer=self._on_quick_answer)
        self._mark_once = SingleAction(page, api, lambda msg: make_notifier(page)(msg, error=True))
        self._line = ft.Text(_line(item, self._), size=13, color=ft.Colors.ON_SURFACE_VARIANT)
        self._hint = ft.Text(size=12, color=text_primary(), visible=False)
        self._buttons = ft.Row(spacing=8, wrap=True)
        self._refresh_buttons()

    def control(self) -> ft.Container:
        self._page.run_thread(self._load_hint)
        return ft.Container(
            content=ft.Row(
                [self._cover(), ft.Column(self._details(), spacing=6, expand=True)],
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.START,
            ),
            padding=12,
            border_radius=12,
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        )

    def _cover(self) -> ft.Container:
        return poster_image(
            self._api,
            (self._item.get("edition") or {}).get("poster_url") or self._item.get("poster_url"),
            ft.Icons.MENU_BOOK,
            width=COVER_WIDTH,
            height=COVER_HEIGHT,
            size=None,
            border_radius=6,
            icon_size=24,
        )

    def _details(self) -> list[ft.Control]:
        author = (self._item.get("authors") or [{}])[0].get("name")
        title = ft.Container(
            content=ft.Text(
                shown_title(self._page, self._item),
                size=15,
                weight=ft.FontWeight.W_700,
                max_lines=2,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
            on_click=lambda e: open_book(self._page, self._item),
            ink=True,
        )
        return [
            title,
            *([ft.Text(author, size=12, color=ft.Colors.ON_SURFACE_VARIANT)] if author else []),
            self._line,
            self._hint,
            self._progress.control(),
            self._buttons,
        ]

    def _load_hint(self) -> None:
        """Home hint under a book being read, from its links: Also a film, Also a series or Also on screen."""
        title_id = self._item.get("title_id")
        if not title_id or self._item.get("status") != "watching":
            return
        key = (self._api.user_id, title_id)
        if key not in _LINKS:
            try:
                links = fetch_links(self._api, title_id)
            except Exception as err:
                report_link_failure(self._page, self._api, err)
                return
            if links is None:
                return  # the links are unavailable: Home asks again on the next visit
            _LINKS[key] = links
        text = hint_text(_LINKS[key], self._)
        if text:
            self._hint.value = text
            self._hint.visible = True
            self._page.update()

    def _refresh_buttons(self) -> None:
        if _is_last_page(self._item):
            self._buttons.controls = [
                ft.FilledTonalButton(self._("Mark as read"), icon=ft.Icons.CHECK, on_click=self._on_mark_read)
            ]
            return
        self._buttons.controls = [ft.OutlinedButton(f"+{step}", on_click=self._quick_tap(step)) for step in QUICK_STEPS]

    def _quick_tap(self, step: int):
        def tap(e=None):
            self._paint(self._quick.tap(step))

        return tap

    def _paint(self, pages: int) -> None:
        """Show ``pages`` at once; the server's answer comes with the reload."""
        self._item = {**self._item, "pages_read": pages}
        self._progress.entry = self._item
        self._progress.field.value = str(pages)
        self._progress.refresh()
        self._line.value = _line(self._item, self._)
        self._refresh_buttons()
        self._page.update()

    def _on_quick_answer(self, entry: dict, saved: bool) -> None:
        """A quick-page save landed (Home reloads), or failed and the card shows the page it really has."""
        if saved:
            self._on_changed()
        else:
            self._paint(entry.get("pages_read") or 0)

    def _on_mark_read(self, e) -> None:
        # the button is disabled while the request is on its way: a second tap is refused on the click itself
        self._mark_once.run(
            lambda: self._api.update_media(self._item["id"], {"status": "completed"}),
            on_success=self._on_changed,
            busy_control=e.control,
        )
