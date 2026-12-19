#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:34:14.094043
Revised: 2026/12/20 00:38:32.738062


Book <-> screen links (TODO 65): "On screen" on a book's page (the films and
series made from it) and "Based on the book" on a film's or series' page
(the books it comes from). Links come from the backend's catalog
(GET /catalog/{title_id}/adaptations); a 503 "Adaptations are unavailable
right now" means "try later", so the row is simply absent that time (a DEBUG
log, no SnackBar), while any other failure is reported.
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from branding.text_colors import text_primary
from i18n import tr
from views.ui import handle_401, poster_image

_log = logging.getLogger(__name__)

LINKS_DOWN = 503  # the backend answers 503 when the links source is down this time
NO_CATALOG_ENTRY = 404  # ... and 404 for a title the catalog has no entry for
SCREEN_TYPES = ("film", "tv_show")
_MATCH_LABELS = {
    "part": "Based on part of this book",
    "whole": "Based on the full work",
}


def fetch_links(api: ApiClient, title_id: int) -> list[dict] | None:
    """The titles linked to a book or a screen title (films and series a book became, books a
    screen is based on); None when the links are unavailable this time. A title the catalog has no
    entry for (one typed by hand) has no links: that is an empty answer, not an error."""
    try:
        return api.catalog_adaptations(title_id)
    except ApiError as err:
        if err.status_code == LINKS_DOWN:
            _log.debug("adaptations of title %s skipped: unavailable right now", title_id)
            return None
        if err.status_code == NO_CATALOG_ENTRY:
            return []
        raise


def hint_text(links: list[dict], translate) -> str | None:
    """Home's line for a book being read: "Also a film", "Also a series" or "Also on screen" (both kinds)."""
    kinds = {link["media_type"] for link in links if link["media_type"] in SCREEN_TYPES}
    if not kinds:
        return None
    if kinds == {"film"}:
        return translate("Also a film")
    if kinds == {"tv_show"}:
        return translate("Also a series")
    return translate("Also on screen")


def _open(page: ft.Page, link: dict) -> None:
    """Open a linked title's page. One that isn't in the library yet opens as a catalog card, where it can be added."""
    if link["media_type"] == "book":
        catalog = {"title_id": link["title_id"], "title": link["title"], "year": link.get("year")}
        ctx = {"catalog": {**catalog, "media_type": "book", "poster_url": link.get("poster_url")}, "media_type": "book"}
        ctx["back"] = "/library"
    else:
        catalog = {"title_id": link["title_id"], "title": link["title"], "year": link.get("year")}
        ctx = {"catalog": {**catalog, "media_type": link["media_type"], "poster_url": link.get("poster_url")}}
        ctx.update({"media_type": link["media_type"], "back": "/library"})
    page.session.store.set("title_ctx", ctx)
    if page.route == "/title":
        # a title from a title (a book's film, a film's book): navigate() would reuse the screen already open
        page.reopen_route()
    else:
        page.navigate("/title")


def _match_caption(link: dict, translate) -> str | None:
    """ "Based on part of this book" / "Based on the full work"; None for a direct link."""
    return translate(_MATCH_LABELS[link["match"]]) if link.get("match") in _MATCH_LABELS else None


def link_card(page: ft.Page, api: ApiClient, link: dict) -> ft.Control:
    """One linked title: its poster, title, year and whether the reader has it."""
    translate = tr(page)
    caption = [ft.Text(link["title"], size=12, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS)]
    if link.get("year"):
        caption.append(ft.Text(str(link["year"]), size=11, color=ft.Colors.ON_SURFACE_VARIANT))
    if (match := _match_caption(link, translate)) is not None:
        caption.append(ft.Text(match, size=11, color=ft.Colors.ON_SURFACE_VARIANT))
    if link.get("in_library"):
        caption.append(ft.Text(translate("In your library"), size=11, color=text_primary()))
    poster = poster_image(api, link.get("poster_url"), ft.Icons.IMAGE_NOT_SUPPORTED, width=96, height=144, size="w342")
    return ft.Container(
        content=ft.Column([poster, *caption], spacing=4, tight=True, width=96),
        on_click=lambda e: _open(page, link),
        ink=True,
        border_radius=8,
    )


def _sorted(links: list[dict]) -> list[dict]:
    return sorted(links, key=lambda link: (link.get("year") or 0, link["title"]))


def on_screen_controls(page: ft.Page, api: ApiClient, links: list[dict]) -> list[ft.Control]:
    """A book's "On screen" row: the films and series in year order, or nothing when there are none."""
    if not links:
        return []
    translate = tr(page)
    cards = [link_card(page, api, link) for link in _sorted(links)]
    return [ft.Text(translate("On screen"), size=16, weight=ft.FontWeight.W_600), ft.Row(cards, wrap=True, spacing=10)]


def based_on_controls(page: ft.Page, api: ApiClient, links: list[dict]) -> list[ft.Control]:
    """A film's or series' "Based on the book" cards: the book(s) it comes from."""
    if not links:
        return []
    translate = tr(page)
    cards = [link_card(page, api, link) for link in _sorted(links)]
    return [ft.Text(translate("Based on the book"), size=16, weight=ft.FontWeight.W_600), ft.Row(cards, wrap=True)]


def report_link_failure(page: ft.Page, api: ApiClient, err: Exception) -> None:
    """A failed links load leaves its row empty and says nothing on screen: the row is optional (a book's or a
    film's extra links), so no toast is raised for it. The failure is logged once; a 401 sends the reader to sign in.
    Called from the except block of each load, which log_api_failure reads the exception from."""
    if isinstance(err, ApiError) and handle_401(page, api, err):
        return
    log_api_failure(_log, "could not load the linked titles")


def link_slot() -> ft.Column:
    """The place a title page keeps for its links: hidden until links arrive, so a title without any (or one whose
    load failed) has no empty row, and no extra gap of its page's spacing, between its sections."""
    return ft.Column(spacing=10, visible=False)


def _show_in_slot(page: ft.Page, slot: ft.Column, controls: list[ft.Control]) -> None:
    slot.controls = controls
    slot.visible = bool(controls)
    page.update()


def fill_book_row(page: ft.Page, api: ApiClient, title_id: int, *, slot: ft.Column) -> None:
    """Load a book's links (on a worker thread) into ``slot``, the place reserved under its details."""
    try:
        links = fetch_links(api, title_id)
    except Exception as err:
        report_link_failure(page, api, err)
        return
    _show_in_slot(page, slot, on_screen_controls(page, api, links or []))


def fill_based_on(page: ft.Page, api: ApiClient, title_id: int, *, slot: ft.Column) -> None:
    """Load a film's or series' book links, for ``title_id``, into ``slot``."""
    try:
        links = fetch_links(api, title_id)
    except Exception as err:
        report_link_failure(page, api, err)
        return
    _show_in_slot(page, slot, based_on_controls(page, api, links or []))
