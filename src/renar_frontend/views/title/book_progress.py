#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:03:50.261128
Revised: 2026/12/14 19:35:19.397266


A book's page progress (TODO 63): the inline "Page n of total" field and
its bar, shared by the book page and Home's hero card. Edited in place; the
value saves on Enter or when the field loses focus, and a value that didn't
change sends nothing. A save already on its way is not sent twice (Enter,
then blur, during one request).
"""

import logging
import threading
from collections.abc import Callable

import flet as ft

from api_client import ApiClient, ApiError
from book_labels import is_plain_digits, progress_percent
from i18n import tr
from views.ui import api_error_message, handle_401

_log = logging.getLogger(__name__)

MAX_PAGE_DIGITS = 6
BAR_WIDTH = 220


def parse_page(text: str | None) -> int | None:
    """A page the reader typed: a whole number from 0 up. None for anything
    else (a minus sign, a decimal, letters, an empty field)."""
    value = (text or "").strip()
    if not is_plain_digits(value) or len(value) > MAX_PAGE_DIGITS:
        return None
    return int(value)


class PageProgress:
    """The field and bar for one library entry. ``on_saved`` gets the entry
    the server returned after each save, so the caller can redraw whatever
    else shows the progress (a Home card, a page header)."""

    def __init__(self, page: ft.Page, api: ApiClient, entry: dict, *, on_saved: Callable[[dict], None]):
        self._page = page
        self._api = api
        self._on_saved = on_saved
        self.entry = entry
        self._ = tr(page)
        self._sending = False
        self._sending_lock = threading.Lock()
        self.field = ft.TextField(
            value=str(entry.get("pages_read") or 0),
            keyboard_type=ft.KeyboardType.NUMBER,
            width=170,
            dense=True,
            prefix=ft.Text(self._("Page") + " "),
            suffix=ft.Text(self._("of {total}").format(total=entry["pages_total"]) if entry.get("pages_total") else ""),
            on_submit=lambda e: page.run_thread(self.save, True),
            on_blur=lambda e: page.run_thread(self.save, False),
        )
        self.bar = ft.ProgressBar(value=0, width=BAR_WIDTH, visible=False)
        self.refresh()

    def control(self) -> ft.Column:
        return ft.Column([self.field, self.bar], spacing=6, tight=True)

    def refresh(self) -> None:
        """Redraw the bar from ``self.entry`` (the field keeps what the reader typed)."""
        percent = progress_percent(self.entry.get("pages_read") or 0, self.entry.get("pages_total"))
        self.bar.visible = percent is not None
        self.bar.value = (percent or 0) / 100

    def save(self, from_enter: bool = False) -> bool:
        """Validate the field and, when the page changed and no save is on its way, send it; True when it was saved.
        A refused value puts the cursor back in the field only after Enter."""
        pages = parse_page(self.field.value)
        if pages is None:
            self._refuse(self._("Enter a page number"), refocus=from_enter)
            return False
        self.field.error_text = None
        if pages == (self.entry.get("pages_read") or 0) or not self._begin():
            self._page.update()
            return False
        try:
            updated = self._api.update_media(self.entry["id"], {"pages_read": pages})
        except ApiError as err:
            if not handle_401(self._page, self._api, err):
                self._refuse(api_error_message(err, self._), refocus=from_enter)
            return False
        except Exception as err:
            self._refuse(api_error_message(err, self._), refocus=from_enter)  # logs the failure once
            return False
        finally:
            self._end()
        self._saved(updated, pages, from_enter)
        return True

    def _saved(self, updated: dict, sent: int, from_enter: bool) -> None:
        """Show the saved entry. A page typed while the save was on its way stays in the field and is sent next,
        rather than being overwritten by the page the server just confirmed; `on_saved` (which may rebuild the page
        around a new field) waits for that one, so no save is left running from a field no longer on screen."""
        self.entry = updated
        saved = updated.get("pages_read") or 0
        typed = parse_page(self.field.value)
        self.refresh()
        if typed is not None and typed not in (sent, saved) and self.save(from_enter):
            return  # the page typed meanwhile is saved too; its answer called on_saved
        if typed in (sent, saved):  # nothing typed on: show the page the server has
            self.field.value = str(saved)
        # else the field keeps what was typed meanwhile, with the refusal already under it (an unreadable page or a
        # failed second save); the save that did land is still reported, so the status and Home follow it
        self._on_saved(updated)
        self._page.update()

    def _begin(self) -> bool:
        with self._sending_lock:
            if self._sending:
                return False
            self._sending = True
            return True

    def _end(self) -> None:
        with self._sending_lock:
            self._sending = False

    def _refuse(self, message: str, *, refocus: bool) -> None:
        """Show why the value was not saved; with ``refocus``, put the cursor back in the field."""
        self.field.error_text = message
        self._page.update()
        if refocus:
            self._page.run_task(self.field.focus)
