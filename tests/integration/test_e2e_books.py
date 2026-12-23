#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 15:23:07.125962
Revised: 2026/12/23 16:26:56.700056


Books in the real web app, in both looks (light: Gruvbox light through the premium theme dialog, dark: the default),
against `live_backend_fake_catalog`: the screens of _test_tmdb.py and the books of _test_upstreams.py, all fixed and
offline. Each test seeds its reader through the API, drives the page with pixel-coordinate clicks at the fixed
1280x800 viewport, and compares the settled screen with a reviewed PNG in visual_baselines/ (TODO 62-66):

  explore_books_{dark,light}        Explore > Books, Trending (62)
  explore_books_phone_{dark,light}  the same on a phone's width, with covers of other shapes shown whole (framed covers)
  library_books_{dark,light}        Library > Books, the book and not the film (63)
  book_page_{dark,light}            the book's page: status, page 50 of 480, edition, "On screen" (63, 65, 66)
  film_based_on_book_{dark,light}   the 2005 film's page with its "Based on the book" card (65)
  book_edition_picker_{dark,light}  the edition picker open under the book's edition line (66)
  stats_books_{dark,light}          Stats with one book being read: the three reading cards (64)
  home_book_{dark,light}            Home's hero card for the book being read, with "Also on screen" (63, 65)

Regenerate with UPDATE_SNAPSHOTS=1 on this file only, then look at every PNG it writes.
"""

import io

import httpx
import pytest
from PIL import Image, ImageDraw

from api_client import ApiClient

from .conftest import register_and_login
from .visual_baseline import compare_to_baseline, settled_png
from .visual_support import login_and_skip_tour, scroll_past_badges

pytestmark = [pytest.mark.ui, pytest.mark.visual]

_NAV_LIBRARY = (128, 745)
_NAV_EXPLORE = (384, 745)
_NAV_STATS = (896, 745)
_NAV_PROFILE = (1152, 745)
_LOGO_HOME = (27, 27)  # the app logo in the top bar: back to Home
_PROFILE_THEME_ROW = (640, 656)  # Profile's Theme row, after three wheel steps down (Appearance section)
_GRUVBOX_LIGHT_ROW = (526, 287)  # "Gruvbox light" in the Theme dialog, the first light theme of its list
_BOOKS_TAB = (263, 150)  # Explore's and Library's fourth tab (the filter tab in Library)
_FIRST_CARD = (224, 490)  # the top-left card of Library's grid
_EDITION_LINE = (200, 643)  # "Edition: ..." under the book's "On screen" row
_LOOKS = ("dark", "light")
_PHONE = {"width": 393, "height": 851}
_COVER_SHAPES = ((320, 500), (400, 500), (300, 500))  # real covers: the usual one, a squarish one, a narrow one


def _seed_reader(client: ApiClient, backend: str, look: str) -> str:
    """A reader with the fixed book (Pride and Prejudice, on page 50) and the fixed film of the same name. The light
    look needs a premium account (the theme dialog is premium-gated). Returns the username."""
    username = register_and_login(client, backend)
    if look == "light":
        httpx.post(f"{backend}/_itest/set_premium/{username}", timeout=5).raise_for_status()
    book = client.catalog_search("pride", "book")[0]
    made = client.create_media({
        "media_type": "book",
        "title_id": book["title_id"],
        "title": book["title"],
        "status": "want_to_watch",
    })
    client.update_media(made["id"], {"pages_read": 50})
    film = client.catalog_search("pride", "film")[0]
    client.create_media({"media_type": "film", "title_id": film["title_id"], "title": film["title"]})
    return username


def _show_in_look(page, live_web: str, reader: tuple[str, str]) -> None:
    """Logs in `reader` (look, username) and, for the light look, picks "Gruvbox light" in Profile > Theme (a premium
    theme, so the reader must be premium; see _seed_reader)."""
    look, username = reader
    login_and_skip_tour(page, live_web, username)
    if look != "light":
        return
    page.mouse.click(*_NAV_PROFILE)
    page.wait_for_timeout(1500)
    scroll_past_badges(page)
    page.mouse.move(640, 400)
    for _ in range(3):
        page.mouse.wheel(0, 150)
        page.wait_for_timeout(150)
    page.wait_for_timeout(500)
    page.mouse.click(*_PROFILE_THEME_ROW)
    page.wait_for_timeout(1200)
    page.mouse.click(*_GRUVBOX_LIGHT_ROW)
    page.wait_for_timeout(1500)


def _open_book(page) -> None:
    """Library > Books > the book's page."""
    page.mouse.click(*_NAV_LIBRARY)
    page.wait_for_timeout(2000)
    page.mouse.click(*_BOOKS_TAB)
    page.wait_for_timeout(2000)
    page.mouse.click(*_FIRST_CARD)
    page.wait_for_timeout(2500)


@pytest.fixture(params=_LOOKS)
def look(request) -> str:
    return request.param


@pytest.fixture
def seeded(live_backend_fake_catalog, look):
    """(look, backend, username) of a reader seeded for one test: each test gets its own account."""
    client = ApiClient(base_url=live_backend_fake_catalog)
    try:
        username = _seed_reader(client, live_backend_fake_catalog, look)
        yield look, live_backend_fake_catalog, username
    finally:
        client.logout()


def test_explore_books_matches_baseline(page, live_web_fake_catalog, seeded):
    look, _backend, username = seeded
    _show_in_look(page, live_web_fake_catalog, (look, username))
    page.mouse.click(*_NAV_EXPLORE)
    page.wait_for_timeout(2000)
    page.mouse.click(*_BOOKS_TAB)
    page.wait_for_timeout(2500)
    compare_to_baseline(f"explore_books_{look}", settled_png(page))


def _framed_cover(size: tuple[int, int]) -> bytes:
    """A cover with a frame at its very edge and lines inside: a cropped side loses its frame, a blown-up one blurs."""
    width, height = size
    cover = Image.new("RGB", size, "#264653")
    draw = ImageDraw.Draw(cover)
    draw.rectangle((0, 0, width - 1, height - 1), outline="#e9c46a", width=12)
    for y in range(60, height - 60, 24):
        draw.line((50, y, width - 50, y), fill="#f4f1de", width=3)
    out = io.BytesIO()
    cover.save(out, "PNG")
    return out.getvalue()


def _serve_framed_covers(page) -> list[str]:
    """Every title poster becomes a framed cover, one shape after the other. Returns the addresses asked for."""
    asked: list[str] = []

    def answer(route) -> None:
        if route.request.url not in asked:
            asked.append(route.request.url)
        shape = _COVER_SHAPES[asked.index(route.request.url) % len(_COVER_SHAPES)]
        route.fulfill(body=_framed_cover(shape), content_type="image/png", headers={"Access-Control-Allow-Origin": "*"})

    page.route("**/images/titles/*/poster*", answer)
    return asked


def test_explore_books_on_a_phone_matches_baseline(page, live_web_fake_catalog, seeded):
    look, _backend, username = seeded
    _show_in_look(page, live_web_fake_catalog, (look, username))
    asked = _serve_framed_covers(page)
    page.mouse.click(*_NAV_EXPLORE)
    page.wait_for_timeout(2000)
    page.mouse.click(*_BOOKS_TAB)
    page.wait_for_timeout(1500)
    page.set_viewport_size(_PHONE)
    page.wait_for_timeout(2500)
    assert any("size=w500" in url for url in asked)  # the large cover, not Open Library's tiny one
    compare_to_baseline(f"explore_books_phone_{look}", settled_png(page))


def test_library_books_matches_baseline(page, live_web_fake_catalog, seeded):
    look, _backend, username = seeded
    _show_in_look(page, live_web_fake_catalog, (look, username))
    page.mouse.click(*_NAV_LIBRARY)
    page.wait_for_timeout(2000)
    page.mouse.click(*_BOOKS_TAB)
    page.wait_for_timeout(2500)
    compare_to_baseline(f"library_books_{look}", settled_png(page))


def test_book_page_matches_baseline(page, live_web_fake_catalog, seeded):
    look, _backend, username = seeded
    _show_in_look(page, live_web_fake_catalog, (look, username))
    _open_book(page)
    compare_to_baseline(f"book_page_{look}", settled_png(page))


def test_film_based_on_book_matches_baseline(page, live_web_fake_catalog, seeded):
    look, _backend, username = seeded
    _show_in_look(page, live_web_fake_catalog, (look, username))
    page.mouse.click(*_NAV_LIBRARY)
    page.wait_for_timeout(2500)
    page.mouse.click(*_FIRST_CARD)  # the film is the first card of Library's All tab
    page.wait_for_timeout(2500)
    page.mouse.move(640, 400)  # the "Based on the book" card sits below the fold: show its title too
    page.mouse.wheel(0, 200)
    page.wait_for_timeout(1000)
    compare_to_baseline(f"film_based_on_book_{look}", settled_png(page))


def test_edition_picker_matches_baseline(page, live_web_fake_catalog, seeded):
    look, _backend, username = seeded
    _show_in_look(page, live_web_fake_catalog, (look, username))
    _open_book(page)
    page.mouse.click(*_EDITION_LINE)
    page.wait_for_timeout(2500)
    compare_to_baseline(f"book_edition_picker_{look}", settled_png(page))


def test_stats_books_matches_baseline(page, live_web_fake_catalog, seeded):
    look, _backend, username = seeded
    _show_in_look(page, live_web_fake_catalog, (look, username))
    page.mouse.click(*_NAV_STATS)
    page.wait_for_timeout(2500)
    page.mouse.move(640, 400)
    page.mouse.wheel(0, 300)
    page.wait_for_timeout(1000)
    compare_to_baseline(f"stats_books_{look}", settled_png(page))


def test_home_book_matches_baseline(page, live_web_fake_catalog, seeded):
    look, _backend, username = seeded
    _show_in_look(page, live_web_fake_catalog, (look, username))
    page.mouse.click(*_LOGO_HOME)  # the light look leaves the Profile open; the logo goes back to Home
    page.mouse.move(640, 600)  # off the logo, so its "Home" tooltip isn't in the picture
    page.wait_for_timeout(2000)
    compare_to_baseline(f"home_book_{look}", settled_png(page))
