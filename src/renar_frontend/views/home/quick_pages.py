#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:09:08.973348
Revised: 2026/12/14 01:22:58.068220


Quick page taps on Home's book cards (TODO 63): "+10" and "+25" move the
shown page at once, and one request carries the total once the taps stop
for 600 ms. A tap never sends a page past the book's known length.
"""

import threading
from collections.abc import Callable

import flet as ft

from api_client import ApiClient, ApiError
from i18n import tr
from views.ui import api_error_message, handle_401, make_notifier

IDLE_SECONDS = 0.6


class QuickPages:
    """The batch behind one book card's quick buttons."""

    def __init__(
        self,
        page: ft.Page,
        api: ApiClient,
        entry: dict,
        *,
        on_answer: Callable[[dict, bool], None],
    ):
        self._page = page
        self._api = api
        self._entry = entry
        self._on_answer = (
            on_answer  # (entry, True) when a save lands; (entry, False) when a failed save reverts the shown page
        )
        self._translate = tr(page)
        self._shown = entry.get("pages_read") or 0
        self._taps = 0  # every tap so far; a save that finished before a newer tap must not undo it
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()  # guards the fields above
        self._send_lock = threading.Lock()  # one save on the wire at a time, so the server keeps their order

    @property
    def shown(self) -> int:
        """The page the card shows: the last tap's total, saved or not."""
        with self._lock:
            return self._shown

    def tap(self, pages: int) -> int:
        """Move the shown page by ``pages`` (capped at the known length) and
        start the idle wait. Returns the page now shown."""
        with self._lock:
            total = self._entry.get("pages_total")
            target = self._shown + pages
            self._shown = min(target, total) if total else target
            self._taps += 1
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(IDLE_SECONDS, lambda: self._page.run_thread(self.flush))
            self._timer.daemon = True  # a pending save must never hold the app open on quit
            self._timer.start()
            return self._shown

    def flush(self) -> None:
        """Send the shown page now, unless it's already what the server has."""
        with self._send_lock:
            with self._lock:
                self._timer = None
                pages, taps = self._shown, self._taps
                if pages == (self._entry.get("pages_read") or 0):
                    return
                entry_id = self._entry["id"]
            self._save(entry_id, pages, taps)

    def _save(self, entry_id: int, pages: int, taps: int) -> None:
        try:
            updated = self._api.update_media(entry_id, {"pages_read": pages})
        except ApiError as err:
            if not handle_401(self._page, self._api, err):
                self._fail(err, taps)
            return
        except Exception as err:
            self._fail(err, taps)
            return
        with self._lock:
            self._entry = updated
            settled = self._taps == taps  # no tap since the send: the server's answer is what to show
            if settled:
                self._shown = updated.get("pages_read") or 0
        if settled:
            self._on_answer(updated, True)  # a newer tap's own save reports for itself otherwise

    def _fail(self, err: BaseException, taps: int) -> None:
        with self._lock:
            reverted = self._taps == taps  # a newer tap has its own save, and shows its own page
            if reverted:
                self._shown = self._entry.get("pages_read") or 0
            shown_entry = dict(self._entry)
        make_notifier(self._page)(api_error_message(err, self._translate), error=True)  # logs the failure once
        if reverted:
            self._on_answer(shown_entry, False)  # the card repaints the page it really has
