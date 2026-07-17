#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/17 00:00:00.000000
Revised: 2026/07/17 10:03:29.728795

Tests for image_meta.image_size — pure header-only dimension parsing for PNG,
JPEG, and WebP. No Pillow, no file I/O: all fixtures are minimal valid headers
constructed from scratch.
"""

import struct

from image_meta import image_size

# ---------------------------------------------------------------------------
# Helpers to build minimal valid image headers
# ---------------------------------------------------------------------------


def _make_png(width: int, height: int) -> bytes:
    """Minimal 24-byte PNG header: sig (8) + chunk-length (4) + IHDR (4) + width/height (8).
    The _png_size parser reads IHDR at raw[12:16] and dimensions at raw[16:24]."""
    sig = b"\x89PNG\r\n\x1a\n"
    chunk_len = b"\x00\x00\x00\x0d"  # standard IHDR chunk data length = 13
    ihdr = b"IHDR"
    dims = struct.pack(">II", width, height)
    return sig + chunk_len + ihdr + dims


def _make_jpeg_sof(width: int, height: int, marker: int = 0xC0) -> bytes:
    """JPEG stream with a single SOF0 segment carrying the given dimensions."""
    # SOI
    soi = b"\xff\xd8"
    # SOF segment: ff <marker> <len 2B big-endian> <precision 1B> <height 2B> <width 2B> ...
    # len includes the 2-byte length field itself; minimal payload is 8 bytes total
    dims = struct.pack(">HH", height, width)  # JPEG stores height then width
    seg_len = struct.pack(">H", 8)  # 2 (len) + 1 (precision) + 4 (dims) + 1 pad
    segment = b"\xff" + bytes([marker]) + seg_len + b"\x00" + dims + b"\x00"
    return soi + segment


def _make_webp_vp8x(width: int, height: int) -> bytes:
    """VP8X WebP: RIFF header + WEBP fourcc + VP8X chunk with canvas size."""
    # VP8X stores (width-1) and (height-1) as 24-bit little-endian
    w = width - 1
    h = height - 1
    canvas = bytes([w & 0xFF, (w >> 8) & 0xFF, (w >> 16) & 0xFF, h & 0xFF, (h >> 8) & 0xFF, (h >> 16) & 0xFF])
    # pad to match struct offsets expected by _webp_size: bytes 12..16 = fourcc
    chunk_header = b"VP8X" + struct.pack("<I", 10) + b"\x00" * 4 + canvas
    riff_size = struct.pack("<I", 4 + len(chunk_header))
    return b"RIFF" + riff_size + b"WEBP" + chunk_header


def _make_webp_vp8l(width: int, height: int) -> bytes:
    """VP8L lossless WebP: RIFF + WEBP + VP8L chunk with size bits."""
    w = width - 1
    h = height - 1
    # bits[0:14] = width-1, bits[14:28] = height-1
    bits = (w & 0x3FFF) | ((h & 0x3FFF) << 14)
    payload = b"\x2f" + struct.pack("<I", bits)[:4] + b"\x00" * 5
    chunk_header = b"VP8L" + struct.pack("<I", len(payload)) + payload
    # pad 4 bytes before fourcc (bytes 8–11 = chunk size in RIFF convention, irrelevant here)
    riff_size = struct.pack("<I", 4 + len(chunk_header))
    return b"RIFF" + riff_size + b"WEBP" + chunk_header


def _make_webp_vp8(width: int, height: int) -> bytes:
    """VP8 lossy WebP: RIFF + WEBP + VP8 chunk with frame tag at bytes 26-30."""
    # bytes 23-25 in the full stream must be 0x9d 0x01 0x2a (frame sync), then width/height
    w_field = width & 0x3FFF
    h_field = height & 0x3FFF
    dims = struct.pack("<HH", w_field, h_field)
    # 11 bytes of payload before sync code (to land sync at offset 23 within RIFF stream):
    # RIFF(4) + riff_size(4) + WEBP(4) + VP8 (4) + chunk_size(4) + payload = offset 20
    # offset 20 + 3 (sync) = 23 — but offset 23 in the VP8 chunk data (not RIFF stream).
    # _webp_size checks raw[23:26] == sync, where raw is the whole file.
    # RIFF header = 12 bytes, VP8 chunk = b"VP8 "(4) + size(4) = 8 bytes, then chunk data at offset 20.
    # So we need raw[23] == 0x9d: that is chunk_data[3].
    padding = b"\x00\x00\x00"  # 3 bytes before sync within chunk data
    sync = b"\x9d\x01\x2a"
    chunk_data = padding + sync + dims
    chunk_header = b"VP8 " + struct.pack("<I", len(chunk_data)) + chunk_data
    riff_size = struct.pack("<I", 4 + len(chunk_header))
    return b"RIFF" + riff_size + b"WEBP" + chunk_header


# ---------------------------------------------------------------------------
# PNG
# ---------------------------------------------------------------------------


def test_png_happy_path():
    assert image_size(_make_png(1920, 1080)) == (1920, 1080)


def test_png_1x1():
    assert image_size(_make_png(1, 1)) == (1, 1)


def test_png_large():
    assert image_size(_make_png(7680, 4320)) == (7680, 4320)


def test_png_truncated_returns_none():
    assert image_size(b"\x89PNG\r\n\x1a\n" + b"\x00" * 5) is None


def test_png_missing_ihdr_returns_none():
    sig = b"\x89PNG\r\n\x1a\n"
    bad_chunk = b"JUNK" + b"\x00" * 8
    assert image_size(sig + bad_chunk) is None


# ---------------------------------------------------------------------------
# JPEG
# ---------------------------------------------------------------------------


def test_jpeg_sof0_happy_path():
    assert image_size(_make_jpeg_sof(1280, 720)) == (1280, 720)


def test_jpeg_sof2_progressive():
    assert image_size(_make_jpeg_sof(640, 480, marker=0xC2)) == (640, 480)


def test_jpeg_truncated_returns_none():
    assert image_size(b"\xff\xd8\xff") is None


def test_jpeg_eoi_before_sof_returns_none():
    # SOI + EOI with no SOF in between
    assert image_size(b"\xff\xd8\xff\xd9") is None


# ---------------------------------------------------------------------------
# WebP
# ---------------------------------------------------------------------------


def test_webp_vp8x_happy_path():
    assert image_size(_make_webp_vp8x(800, 600)) == (800, 600)


def test_webp_vp8l_happy_path():
    assert image_size(_make_webp_vp8l(400, 300)) == (400, 300)


def test_webp_vp8_happy_path():
    assert image_size(_make_webp_vp8(320, 240)) == (320, 240)


def test_webp_too_short_returns_none():
    assert image_size(b"RIFF" + b"\x00" * 4 + b"WEBP" + b"\x00" * 10) is None


def test_webp_unknown_fourcc_returns_none():
    raw = b"RIFF" + b"\x00" * 4 + b"WEBP" + b"UNKN" + b"\x00" * 20
    assert image_size(raw) is None


# ---------------------------------------------------------------------------
# Format dispatch (image_size)
# ---------------------------------------------------------------------------


def test_unrecognized_format_returns_none():
    assert image_size(b"GIF89a" + b"\x00" * 20) is None


def test_empty_bytes_returns_none():
    assert image_size(b"") is None


def test_jpeg_sig_dispatches_correctly():
    raw = _make_jpeg_sof(100, 200)
    assert raw[:2] == b"\xff\xd8"
    assert image_size(raw) == (100, 200)


def test_webp_sig_dispatches_correctly():
    raw = _make_webp_vp8x(50, 50)
    assert raw[:4] == b"RIFF"
    assert raw[8:12] == b"WEBP"
    assert image_size(raw) == (50, 50)
