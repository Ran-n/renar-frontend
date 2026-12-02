#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:14:53.033061
Revised: 2026/11/30 22:14:53.033061

OffsetPages: the pages after a first one, asked for by offset; a short page
ends the list, a failure is raised for the lazy list's retry tile (or handled
by on_failure, which ends the list), and a deleted entry moves the next page
back by one.
"""

import threading

import httpx
import pytest

from views.offset_pages import OffsetPages


class FakeServer:
    """A list of `total` entries served in pages of `size` by offset."""

    def __init__(self, total: int, size: int):
        self.entries = [{"id": i} for i in range(total)]
        self.size = size
        self.offsets: list[int] = []

    def fetch(self, offset: int) -> list[dict]:
        self.offsets.append(offset)
        return self.entries[offset : offset + self.size]


def test_a_full_first_page_means_more_and_paging_reaches_every_entry():
    server = FakeServer(total=25, size=10)
    loaded = server.fetch(0)
    pages = OffsetPages(server.fetch, 10, len(loaded))
    assert pages.load_more is not None
    while more := pages.fetch_more():
        loaded += more
    assert [e["id"] for e in loaded] == list(range(25))
    assert server.offsets == [0, 10, 20]
    assert pages.load_more is None


def test_a_short_first_page_asks_for_nothing_more():
    server = FakeServer(total=7, size=10)
    pages = OffsetPages(server.fetch, 10, len(server.fetch(0)))
    assert pages.load_more is None
    assert pages.fetch_more() == []
    assert server.offsets == [0]


def test_a_failed_page_is_raised_and_the_next_try_asks_for_the_same_page():
    server = FakeServer(total=30, size=10)
    calls = {"n": 0}

    def flaky(offset):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectError("down")
        return server.fetch(offset)

    pages = OffsetPages(flaky, 10, 10)
    with pytest.raises(httpx.ConnectError):
        pages.fetch_more()
    assert [e["id"] for e in pages.fetch_more()] == list(range(10, 20))


def test_a_handled_failure_ends_the_list():
    def expired(_offset):
        raise RuntimeError("session ended")

    pages = OffsetPages(expired, 10, 10, on_failure=lambda err: True)
    assert pages.fetch_more() == []
    assert pages.load_more is None


def test_a_deleted_entry_moves_the_next_page_back():
    server = FakeServer(total=30, size=10)
    pages = OffsetPages(server.fetch, 10, 10)
    del server.entries[3]  # deleted on the server, from the loaded first page
    pages.removed()
    assert [e["id"] for e in pages.fetch_more()] == list(range(10, 20))  # 10 moved to offset 9 and is not skipped
    assert server.offsets == [9]


def test_removed_never_goes_below_zero():
    server = FakeServer(total=30, size=10)
    pages = OffsetPages(server.fetch, 10, 10)
    pages.removed(50)
    pages.fetch_more()
    assert server.offsets == [0]


def test_overlapping_calls_never_fetch_a_page_twice():
    server = FakeServer(total=100, size=10)
    pages = OffsetPages(server.fetch, 10, 10)
    start = threading.Barrier(5)

    def scroll():
        start.wait()
        pages.fetch_more()

    threads = [threading.Thread(target=scroll) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(server.offsets) == [10, 20, 30, 40, 50]
