#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 18:10:00.000000
Revised: 2026/12/20 14:41:47.885118

Helpers for the fixed catalog of renar-backend's fake TMDB (_test_tmdb.py, _test_tmdb_series.py), which the rendered
and end-to-end tests use through `live_backend_fake_catalog`. Nothing here reads a real key or calls a third party.
"""

import struct
import zlib
from pathlib import Path
from urllib.parse import urlparse

from api_client import ApiClient

# The fixed series of the fake catalog: the text Explore finds it by, and its full title.
FAKE_SERIES_QUERY = "Larkhollow"
FAKE_SERIES_TITLE = "Larkhollow (fixture series)"

# The add (+) button of the first card in Explore, at the 1280x800 viewport: it moves with the grid's cell ratio
# (explore_view.py), so every test that adds from Explore clicks this one.
FIRST_RESULT_ADD = (138, 545)


def catalog_title_id(client: ApiClient, query: str, kind: str) -> int:
    """The Renar title id of the first catalog result for `query` ("film" or "series"), as the search answers it."""
    return client._request("GET", "/catalog/search", params={"q": query, "type": kind})[0]["id"]


# Vivid service-logo colours, so a chip showing a logo reads as a logo, not the grey fallback.
_LOGO_COLOURS = [(230, 60, 40), (40, 140, 230), (60, 200, 90)]


def _png(width: int, height: int, colour: tuple[int, int, int]) -> bytes:
    """A solid PNG of one colour: the same kind of picture renar-backend's fake answers with."""
    raw = b"".join(b"\x00" + bytes(colour) * width for _ in range(height))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def _fulfil_picture(route) -> None:
    """A picture from the image host: never fetched, answered with a fixed solid PNG chosen by its path."""
    colour = _LOGO_COLOURS[sum(map(ord, urlparse(route.request.url).path)) % len(_LOGO_COLOURS)]
    route.fulfill(status=200, content_type="image/png", body=_png(60, 90, colour))


_FLET_WEB = Path(__file__).resolve().parents[2] / ".venv" / "Lib" / "site-packages" / "flet_web" / "web"
_CONTENT_TYPES = {
    ".js": "application/javascript",
    ".wasm": "application/wasm",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
}


def _fulfil_renderer_asset(route, local: Path | None) -> None:
    """The renderer's own CanvasKit and Roboto files, from the copies flet ships, instead of Google's servers."""
    if local is None or not local.is_file():
        route.abort()
        return
    route.fulfill(
        status=200, content_type=_CONTENT_TYPES.get(local.suffix, "application/octet-stream"), body=local.read_bytes()
    )


# The renderer's fallback fonts (Noto, for glyphs Roboto lacks, such as the box-drawing rules of the licence text) come
# from Google too. They are answered with one local font that has those glyphs, so text draws as it did online.
_FALLBACK_FONT = Path("C:/Windows/Fonts/DejaVuSans.ttf")


def _renderer_asset_path(url) -> Path | None:
    if url.hostname == "www.gstatic.com" and url.path.startswith("/flutter-canvaskit/"):
        return _FLET_WEB / "canvaskit" / url.path.split("/", 3)[3]
    if url.hostname == "fonts.gstatic.com" and "roboto" in url.path:
        return _FLET_WEB / "assets" / "fonts" / "roboto.woff2"
    if url.hostname == "fonts.gstatic.com":
        return _FALLBACK_FONT
    return None


def keep_browser_offline(route) -> None:
    """Route for every browser request of a test: this app's own server runs, and nothing else leaves the machine.
    The app loads service logos from the image host (watch_providers' logo_url) and the renderer's CanvasKit and
    Roboto from Google; those are answered locally with fixed pictures and the copies flet ships. Any other
    outside address is refused."""
    url = urlparse(route.request.url)
    if url.hostname in ("127.0.0.1", "localhost"):
        route.continue_()
    elif url.hostname == "image.tmdb.org":
        _fulfil_picture(route)
    elif _renderer_asset_path(url) is not None or url.hostname in ("www.gstatic.com", "fonts.gstatic.com"):
        _fulfil_renderer_asset(route, _renderer_asset_path(url))
    else:
        route.abort()
