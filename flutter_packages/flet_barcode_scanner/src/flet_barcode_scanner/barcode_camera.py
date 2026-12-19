#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 14:40:00.000000
Revised: 2026/12/20 00:34:11.110595
"""

from flet.controls.base_control import control
from flet.controls.services.service import Service

# The reader may take a while over the book; the native side answers when they close the camera or read a code.
_SCAN_TIMEOUT_SECONDS = 600


@control("BarcodeCamera")
class BarcodeCamera(Service):
    """Opens the camera on a full-screen scanner and reads one book barcode (Android only)."""

    async def scan(self, texts: dict, *, timeout: float = _SCAN_TIMEOUT_SECONDS) -> str:
        """Show the camera with the translated ``texts`` and wait for one code. Their keys are the fields of the
        app's ``barcode_scanner.ScanTexts``; a missing one shows as no words.

        Returns the ISBN-13 of the first EAN-13 book barcode (978 or 979 prefix), ``""`` when the reader closed the
        camera, ``"type"`` when they chose to type the ISBN instead, ``"denied"`` when camera permission was refused,
        or ``"error:<message>"``.
        """
        return await self._invoke_method("scan", {"texts": texts}, timeout=timeout)
