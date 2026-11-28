#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:39:40.548546
Revised: 2026/11/25 09:42:53.780264

Which past releases the Upcoming screen has already fetched, and where the
next page starts.

The server pages by day (`before`, exclusive). A server older than the page
that always ends on a whole day can cut one in the middle, so the next page
asks for the oldest day again and drops the rows it already has.
"""

from collections.abc import Callable
from datetime import date, timedelta


def _row_key(entry: dict) -> tuple:
    return entry["item_id"], entry["date"], entry.get("season"), entry.get("episode")


class HistoryPages:
    def __init__(self):
        self._seen: set[tuple] = set()
        self._oldest: str | None = None

    def take(self, entries: list[dict]) -> list[dict]:
        """The rows of a page (newest first) not seen before."""
        fresh = []
        for entry in entries:
            key = _row_key(entry)
            if key not in self._seen:
                self._seen.add(key)
                fresh.append(entry)
        if entries:
            self._oldest = entries[-1]["date"]
        return fresh

    def older(self, fetch: Callable[[str | None], list[dict]]) -> list[dict]:
        """The next page into the past, from `fetch(before)`; empty at the end."""
        if self._oldest is None:
            return self.take(fetch(None))
        day = self._oldest
        day_after = date.fromisoformat(day) + timedelta(days=1)
        # a day longer than a page brings nothing new: step over it
        return self.take(fetch(day_after.isoformat())) or self.take(fetch(day))
