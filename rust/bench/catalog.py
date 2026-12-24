#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/24 09:41:10.328988
Revised: 2026/12/24 23:00:17.177133

An invented library for the start and screen timings, answered in TMDB's place by the backend's test server.

Extends renar-backend's test-only fake (`renar_backend._test_tmdb`) with enough films and series to fill a Library
page (60 rows), with pictures of a real poster's size and weight. Nothing here is a real title, person or picture, and
nothing is fetched from anywhere.
"""

import io
import os
import random
from functools import cache

import httpx
from PIL import Image, ImageDraw, ImageFilter
from renar_backend import _test_tmdb as fake
from renar_backend import _test_tmdb_series as series

FILMS = int(os.environ.get("RENAR_BENCH_FILMS", "50"))  # the timings use 50; thousands try a long Library
SHOWS = 24
FIRST_FILM = 910000
FIRST_SHOW = 920000
_WORDS_A = ("Silent", "Copper", "Winter", "Hollow", "Distant", "Paper", "Salt", "Amber", "Broken", "Northern")
_WORDS_B = ("Harbour", "Lantern", "Orchard", "Meridian", "Signal", "Garden", "Tide", "Archive", "Mountain", "Mirror")
_WIDTHS = {"w185": 185, "w342": 342, "w500": 500, "w780": 780, "w1280": 1280, "original": 1280, "h632": 421}
_CAST_SIZE = 12


def name_of(index: int) -> str:
    """The invented title of entry `index`."""
    name = f"{_WORDS_A[index % 10]} {_WORDS_B[(index * 3 + index // 10) % 10]}"
    return name if index < len(_WORDS_A) * len(_WORDS_B) else f"{name} {index}"


def _cast() -> list[dict]:
    return [
        {
            "id": 930000 + i,
            "name": f"Fixture Actor {i + 1}",
            "character": f"Role {i + 1}",
            "order": i,
            "profile_path": f"/bench-person-{i}.jpg",
        }
        for i in range(_CAST_SIZE)
    ]


def _film(index: int) -> dict:
    title = name_of(index)
    return {
        **fake.MOVIES[900101],
        "title": title,
        "original_title": title,
        "release_date": f"{1970 + index % 50}-05-12",
        "overview": f"{title} is an invented film. " * 6,
        "poster_path": f"/bench-poster-{index}.jpg",
        "backdrop_path": f"/bench-backdrop-{index}.jpg",
        "wikidata_id": f"Q{FIRST_FILM + index}",
        "imdb_id": f"tt{FIRST_FILM + index}",
        "cast": _cast(),
        "images": {"posters": [], "backdrops": [], "logos": []},
    }


def _show(index: int) -> dict:
    title = name_of(FILMS + index)
    return {
        **series.RECORD,
        "title": title,
        "original_title": title,
        "overview": f"{title} is an invented series. " * 6,
        "poster_path": f"/bench-poster-{FILMS + index}.jpg",
        "backdrop_path": f"/bench-backdrop-{FILMS + index}.jpg",
        "wikidata_id": f"Q{FIRST_SHOW + index}",
        "imdb_id": f"tt{FIRST_SHOW + index}",
        "cast": _cast(),
        "images": {"posters": [], "backdrops": [], "logos": []},
    }


@cache
def picture(path: str, width: int, wide: bool) -> bytes:
    """A JPEG with a photograph's weight (soft shapes under fine grain), the same for the same path."""
    rng = random.Random(path)
    height = width * 9 // 16 if wide else width * 3 // 2
    image = Image.new("RGB", (width, height), tuple(rng.randrange(20, 120) for _ in range(3)))
    draw = ImageDraw.Draw(image)
    for _ in range(24):
        x, y, r = rng.randrange(width), rng.randrange(height), rng.randrange(width // 12, width // 3)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=tuple(rng.randrange(30, 235) for _ in range(3)))
    image = image.filter(ImageFilter.GaussianBlur(width / 60))
    grain = Image.effect_noise((width, height), 28).convert("RGB")
    out = io.BytesIO()
    Image.blend(image, grain, 0.12).save(out, "JPEG", quality=85)
    return out.getvalue()


def _image(request: httpx.Request) -> httpx.Response:
    size, _, rel = request.url.path.removeprefix("/t/p/").partition("/")
    wide = "backdrop" in rel or "-s" in rel
    body = picture(rel, _WIDTHS.get(size, 500), wide)
    return httpx.Response(200, content=body, headers={"content-type": "image/jpeg"})


def install() -> None:
    """Adds the invented screens to the fake; call before the test server starts."""
    fake.MOVIES.update({FIRST_FILM + i: _film(i) for i in range(FILMS)})
    fake.SERIES.update({FIRST_SHOW + i: _show(i) for i in range(SHOWS)})
    fake._image = _image
