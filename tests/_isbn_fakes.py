#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/20 00:34:09.657978
Revised: 2026/12/20 00:34:09.657978

What the ISBN tests share: a page stand-in, the scanner and camera doubles, and the answer of an ISBN lookup.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft

from barcode_scanner import ScanTexts

GOOD = "978-0-306-40615-7"
GOOD13 = "9780306406157"
TEXTS = ScanTexts(
    title="Scan a book's barcode",
    hint="Point at the barcode",
    not_book="Not a book",
    close="Close",
    reason="Allow the camera",
    type_isbn="Type it",
    light="Light",
)


class FakeScanner:
    def __init__(self, code=None, error=None):
        self._code = code
        self._error = error
        self.stopped = 0

    async def scan(self, texts):
        if self._error is not None:
            raise self._error
        return self._code

    async def stop(self):
        self.stopped += 1


class FakeCamera:
    """The flet_barcode_scanner BarcodeCamera's answer strings, as the native side gives them."""

    def __init__(self, answer):
        self._answer = answer
        self.calls = []

    async def scan(self, texts, *, timeout):
        self.calls.append((texts, timeout))
        if isinstance(self._answer, BaseException):
            raise self._answer
        return self._answer


def isbn_page() -> SimpleNamespace:
    return SimpleNamespace(
        _renar_lang="en",
        theme_mode=ft.ThemeMode.DARK,
        width=480,
        height=800,
        update=lambda: None,
        run_thread=lambda fn, *a, **k: fn(*a, **k),
        run_task=lambda fn, *a, **k: None,
        platform=ft.PagePlatform.WINDOWS,
        navigate=MagicMock(),
        route="/explore",
        session=SimpleNamespace(store=SimpleNamespace(set=lambda k, v: None, get=lambda k: None)),
    )


def found_isbn() -> dict:
    return {
        "book": {"title_id": "OL45883W", "title": "Minotaur", "authors": [], "year": 2002},
        "edition": {"edition_id": "OL1M", "poster_url": "/images/covers/9?size=w342"},
    }
