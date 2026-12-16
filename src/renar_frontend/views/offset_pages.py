#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:14:53.061660
Revised: 2026/12/14 00:12:38.568671

Pages a server list by offset for the lazy list (views/lazy_list.py): hand
``pages.load_more`` to ``fill_chunked`` with the first page, and each scroll to
the end asks for the next page from where the last one ended.

A page shorter than the server's page size is the last: nothing more is
asked. A page that fails is raised, so the lazy list shows its retry tile and
keeps what it has; ``on_failure`` may handle the error instead (an expired
session sends the user to sign in) and then the list ends.
"""

import logging
import threading
from collections.abc import Callable

from api_client import log_api_failure

_log = logging.getLogger(__name__)


class OffsetPages:
    """The pages after a first one of ``first_count`` entries."""

    # Size reason: over the limits until BACKLOG B67 splits it.
    def __init__(
        self,
        fetch: Callable[[int], list[dict]],
        page_size: int,
        first_count: int,
        on_failure: Callable[[Exception], bool] | None = None,
    ):
        self._fetch = fetch
        self._page_size = page_size
        self._offset = first_count
        self._has_more = first_count >= page_size
        self._on_failure = on_failure or (lambda _err: False)
        # overlapping scroll callbacks from fill_chunked must not fetch a page twice
        self._lock = threading.Lock()

    @property
    def load_more(self) -> Callable[[], list[dict]] | None:
        """What ``fill_chunked`` takes as ``load_more``: None when the first page was the last."""
        return self.fetch_more if self._has_more else None

    def removed(self, count: int = 1) -> None:
        """``count`` loaded entries were deleted on the server: the next page
        starts that much earlier, or its first entries would be skipped."""
        with self._lock:
            self._offset = max(0, self._offset - count)

    def fetch_more(self) -> list[dict]:
        """The next page; [] once there is nothing more."""
        with self._lock:
            if not self._has_more:
                return []
            try:
                more = self._fetch(self._offset)
            except Exception as err:
                if self._on_failure(err):
                    log_api_failure(_log, "the page at offset %d ended by the failure handler", self._offset)
                    self._has_more = False
                    return []
                raise  # the lazy list logs it and shows a retry tile; the next try asks for the same page
            self._offset += len(more)
            self._has_more = len(more) >= self._page_size
            return more
