#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:34:14.354404
Revised: 2026/12/20 00:34:11.149092


The barcode scanner the app talks to (TODO 67). A scan opens the camera, takes
the first EAN-13 book barcode, and always releases the camera on the way out
(a result, a cancel, an error, the app being paused). The camera is the
flet_barcode_scanner extension (mobile_scanner on Android). Every other build,
desktop and web, has no camera: those screens fall back to typing the ISBN.
"""

import logging
from dataclasses import asdict, dataclass
from typing import Protocol

from isbn_rules import is_bookland

_log = logging.getLogger(__name__)

# How long the camera may stay open: the reader closes it with the close button well before this.
SCAN_TIMEOUT_SECONDS = 600


class ScannerUnavailable(Exception):
    """No camera scanner on this device or build: type the ISBN instead."""


class PermissionDenied(Exception):
    """The reader refused the camera: the app shows the reason and the ISBN field."""


class ScanFailed(Exception):
    """The camera could not be used for a reason other than the reader's refusal (the message is for the log)."""


class NotABookBarcode(Exception):
    """A barcode was read, and it isn't a book's."""


class TypeIsbnInstead(Exception):
    """The reader chose "Type the ISBN" on the camera screen."""


@dataclass(frozen=True)
class ScanTexts:
    """The words the camera screen shows, translated by the app (the native side has no translations)."""

    title: str
    hint: str
    not_book: str
    close: str
    reason: str
    type_isbn: str
    light: str


class Scanner(Protocol):
    async def scan(self, texts: ScanTexts) -> str | None:
        """The next book barcode's ISBN-13, or None when the reader closed the camera."""

    async def stop(self) -> None:
        """Release the camera. Called on every exit path."""


class NoScanner:
    """The scanner of a build without the camera extension (desktop, web, or an iOS build)."""

    async def scan(self, texts: ScanTexts) -> str | None:
        raise ScannerUnavailable("no barcode scanner in this build")

    async def stop(self) -> None:
        return None


class FletScanner:
    """The camera of the flet_barcode_scanner extension. The native side releases the camera as soon as
    ``scan`` returns, so ``stop`` has nothing left to do."""

    def __init__(self, camera) -> None:
        self._camera = camera

    async def scan(self, texts: ScanTexts) -> str | None:
        raw = await self._camera.scan(
            asdict(texts),
            timeout=SCAN_TIMEOUT_SECONDS,
        )
        if raw == "":
            return None
        if raw == "type":
            raise TypeIsbnInstead(raw)
        if raw == "denied":
            raise PermissionDenied(raw)
        if raw.startswith("error:"):
            raise ScanFailed(raw.removeprefix("error:"))
        return raw

    async def stop(self) -> None:
        return None


def scanner_for_this_build(android: bool) -> Scanner:
    """The scanner an Android build offers; NoScanner everywhere else, and when the camera extension is missing."""
    if not android:
        return NoScanner()
    try:
        from flet_barcode_scanner import BarcodeCamera
    except ImportError:
        _log.warning("the barcode camera extension is missing; this build types ISBNs only")
        return NoScanner()
    return FletScanner(BarcodeCamera())


async def scan_book_isbn(scanner: Scanner, texts: ScanTexts) -> str | None:
    """One scan with the camera released whatever happens. The ISBN-13 of a book barcode, or None when the reader
    closed the camera. Any other end raises (NotABookBarcode, TypeIsbnInstead, or a failure the caller logs, once)."""
    try:
        code = await scanner.scan(texts)
    finally:
        await scanner.stop()
    if code is not None and not is_bookland(code):
        raise NotABookBarcode(code)
    return code
