#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/17 00:00:00.000000
Revised: 2026/07/17 10:03:29.588418

Pixel dimensions of an uploaded image, read from its header only (no full
decode, no Pillow dependency — the frontend ships to mobile via flet build,
which does not guarantee wheels for C-extension packages). Used to size the
position-picker dialog's pan bounds; cropping itself happens server-side,
where Pillow is already a dependency.
"""

import struct


def image_size(raw: bytes) -> tuple[int, int] | None:
    """Width, height in pixels, or None if the format isn't recognized/valid
    (callers should fall back to uploading without the position picker)."""
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return _png_size(raw)
    if raw.startswith(b"\xff\xd8"):
        return _jpeg_size(raw)
    if raw[0:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return _webp_size(raw)
    return None


def _png_size(raw: bytes) -> tuple[int, int] | None:
    if len(raw) < 24 or raw[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", raw[16:24])
    return width, height


def _jpeg_size(raw: bytes) -> tuple[int, int] | None:
    i = 2
    n = len(raw)
    while i + 9 <= n:
        if raw[i] != 0xFF:
            i += 1
            continue
        marker = raw[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        if marker == 0xD9:  # EOI
            return None
        seg_len = struct.unpack(">H", raw[i + 2 : i + 4])[0]
        # SOFn markers (not the DHT/DAC variants C4/C8/CC) carry the dimensions
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            height, width = struct.unpack(">HH", raw[i + 5 : i + 9])
            return width, height
        i += 2 + seg_len
    return None


def _webp_size(raw: bytes) -> tuple[int, int] | None:
    if len(raw) < 30:
        return None
    fourcc = raw[12:16]
    if fourcc == b"VP8X":
        width = 1 + (raw[24] | (raw[25] << 8) | (raw[26] << 16))
        height = 1 + (raw[27] | (raw[28] << 8) | (raw[29] << 16))
        return width, height
    if fourcc == b"VP8L" and raw[20] == 0x2F:
        bits = int.from_bytes(raw[21:25], "little")
        width = (bits & 0x3FFF) + 1
        height = ((bits >> 14) & 0x3FFF) + 1
        return width, height
    if fourcc == b"VP8 " and raw[23:26] == b"\x9d\x01\x2a":
        width, height = struct.unpack("<HH", raw[26:30])
        return width & 0x3FFF, height & 0x3FFF
    return None
