#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/17 00:00:00.000000
Revised: 2026/11/25 09:21:16.290716

Pixel dimensions of an uploaded image as it is shown, read from its header
only (no full decode). Used to size the position-picker dialog's pan bounds;
cropping itself happens server-side.

A phone stores a portrait photo as landscape pixels plus an EXIF orientation
("turn this when showing it"). `image_size` answers the turned size, and
`upright` gives the photo with the turn applied to its pixels, which is the
only form every server version crops and stores the same way. Pillow is only
imported for that, when a photo needs it.
"""

import io
import logging
import struct

_log = logging.getLogger(__name__)

_JPEG_SOI = b"\xff\xd8"
_EXIF_HEADER = b"Exif\x00\x00"
_ORIENTATION_TAG = 0x0112
# The orientations that turn the photo by a quarter, swapping its sides.
_QUARTER_TURNS = frozenset({5, 6, 7, 8})
_UPRIGHT_QUALITY = 92


def image_size(raw: bytes) -> tuple[int, int] | None:
    """Width, height in pixels, or None if the format isn't recognized/valid
    (callers should fall back to uploading without the position picker)."""
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return _png_size(raw)
    if raw.startswith(_JPEG_SOI):
        size = _jpeg_size(raw)
        return size[::-1] if size and jpeg_orientation(raw) in _QUARTER_TURNS else size
    if raw[0:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return _webp_size(raw)
    return None


def _png_size(raw: bytes) -> tuple[int, int] | None:
    if len(raw) < 24 or raw[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", raw[16:24])
    return width, height


def _jpeg_segments(raw: bytes):
    """(marker, payload offset, payload length) of each JPEG header segment."""
    i, n = 2, len(raw)
    while i + 4 <= n:
        if raw[i] != 0xFF:
            i += 1
            continue
        marker = raw[i + 1]
        if marker in (0xD8, 0x01, 0xFF) or 0xD0 <= marker <= 0xD7:
            i += 1 if marker == 0xFF else 2
            continue
        if marker == 0xD9:  # EOI
            return
        length = struct.unpack(">H", raw[i + 2 : i + 4])[0]
        yield marker, i + 4, length - 2
        i += 2 + length


# SOFn markers (not the DHT/DAC variants C4/C8/CC) carry the dimensions
_SOF_MARKERS = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}


def _jpeg_size(raw: bytes) -> tuple[int, int] | None:
    for marker, at, _length in _jpeg_segments(raw):
        if marker in _SOF_MARKERS:
            if at + 5 > len(raw):
                return None
            height, width = struct.unpack(">HH", raw[at + 1 : at + 5])
            return width, height
    return None


def jpeg_orientation(raw: bytes) -> int:
    """The EXIF orientation (1-8) of a JPEG; 1, "as stored", without one."""
    if not raw.startswith(_JPEG_SOI):
        return 1
    for marker, at, length in _jpeg_segments(raw):
        if marker == 0xE1 and raw.startswith(_EXIF_HEADER, at):
            return _tiff_orientation(raw[at + len(_EXIF_HEADER) : at + length])
        if marker in _SOF_MARKERS:
            break  # EXIF always comes first
    return 1


def _tiff_orientation(tiff: bytes) -> int:
    order = {b"II": "<", b"MM": ">"}.get(tiff[:2])
    if order is None or len(tiff) < 10:
        return 1
    ifd = struct.unpack(order + "I", tiff[4:8])[0]
    if ifd + 2 > len(tiff):
        return 1
    count = struct.unpack(order + "H", tiff[ifd : ifd + 2])[0]
    for entry in range(ifd + 2, min(ifd + 2 + 12 * count, len(tiff) - 11), 12):
        tag, _type, _n, value = struct.unpack(order + "HHIH", tiff[entry : entry + 10])
        if tag == _ORIENTATION_TAG:
            return value if 1 <= value <= 8 else 1
    return 1


def upright(raw: bytes) -> bytes:
    """`raw` with its EXIF orientation applied to the pixels. Decodes the
    photo, so call it off the UI loop, and only when `jpeg_orientation` isn't
    1. A photo that can't be decoded comes back as it is (logged): the server
    still decides whether it takes it."""
    try:
        from PIL import Image, ImageOps

        with Image.open(io.BytesIO(raw)) as photo:
            turned = ImageOps.exif_transpose(photo).convert("RGB")
        out = io.BytesIO()
        turned.save(out, format="JPEG", quality=_UPRIGHT_QUALITY)
    except Exception:
        _log.warning("could not turn a photo upright; uploading it as it is", exc_info=True)
        return raw
    return out.getvalue()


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
