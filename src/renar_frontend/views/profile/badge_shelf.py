#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 16:12:02.065470
Revised: 2026/12/23 18:36:06.946045

The badge shelf of a profile: the daily streak and one tile per badge, tapped
for its details. Both profile screens use it. It loads by itself, so a shelf
that fails leaves the rest of the profile alone. The server decides who sees it.
"""

import logging
from collections.abc import Callable

import flet as ft

import badges as words
from api_client import ApiClient, ApiError
from badge_queue import CONTEXT_KEY, DETAIL_ROUTE
from branding.badge_art import badge_art
from i18n import tr
from views.load_failure import failure_with_retry
from views.ui import api_error_message, handle_401, loading_row

_log = logging.getLogger(__name__)

SHOWN_AT_FIRST = 8
_TILE_WIDTH = 92
_ART_SIZE = 56
# No such profile for this viewer, or a suspended one: the screen says so itself.
_NO_SHELF = (404, 410)


def _line(text: str, size: int, **style) -> ft.Text:
    return ft.Text(
        text, size=size, text_align=ft.TextAlign.CENTER, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS, **style
    )


class BadgeShelf(ft.Container):
    """`fetch` answers `{"badges": [...], "streak": {...}}`; it runs on a worker
    thread. Call `load()` once the shelf is on its screen."""

    def __init__(self, page: ft.Page, api: ApiClient, fetch: Callable[[], dict]) -> None:
        super().__init__(bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, border_radius=12, padding=14)
        self._page, self._api, self._fetch, self._t = page, api, fetch, tr(page)
        self._show(loading_row(page))

    def load(self) -> None:
        self._page.run_thread(self._load)

    def _load(self) -> None:
        try:
            shelf = self._fetch()
        except Exception as err:
            self._failed(err)
        else:
            self._fill(shelf)
        self._page.update()

    def _failed(self, err: Exception) -> None:
        if isinstance(err, ApiError):
            if handle_401(self._page, self._api, err):
                return
            if err.status_code in _NO_SHELF:
                self.visible = False
                return
        _log.warning("badge shelf not loaded: %s", type(err).__name__)
        self._show(failure_with_retry(self._page, api_error_message(err, self._t), self._retry))

    def _retry(self) -> None:
        self._show(loading_row(self._page))
        self._page.update()
        self.load()

    def _show(self, *body: ft.Control) -> None:
        heading = ft.Text(self._t("Badges"), size=16, weight=ft.FontWeight.W_600)
        self.content = ft.Column([ft.Row([heading]), *body], spacing=10)  # a row is as wide as the screen

    def _fill(self, shelf: dict) -> None:
        streak = ft.Text(words.streak_line(shelf["streak"], self._t), size=13, color=ft.Colors.ON_SURFACE_VARIANT)
        entries = words.shelf_entries(shelf["badges"])
        if not entries:
            self._show(streak, ft.Text(self._t("No badges yet"), color=ft.Colors.ON_SURFACE_VARIANT))
            return
        tiles = [self._tile(tiers) for tiers in entries]
        # no `expand` child in a wrapping row: Flet draws a grey box for it
        row = ft.Row(tiles[:SHOWN_AT_FIRST], wrap=True, spacing=8, run_spacing=12)
        self._show(streak, row, *self._show_all(row, tiles))

    def _show_all(self, row: ft.Row, tiles: list[ft.Control]) -> list[ft.Control]:
        """The button that opens the rest in place, when there is a rest."""
        if len(tiles) <= SHOWN_AT_FIRST:
            return []
        button = ft.TextButton(self._t("Show all {n}").format(n=len(tiles)))

        def show(e) -> None:
            row.controls = tiles
            button.visible = False
            self._page.update()

        button.on_click = show
        return [button]

    def _tile(self, tiers: list[dict]) -> ft.Container:
        best = tiers[0]
        return ft.Container(
            content=ft.Column(
                [
                    badge_art(best["code"], _ART_SIZE, words.tier_of(best)),
                    _line(words.name(best, self._t), 12, weight=ft.FontWeight.W_600),
                    _line(words.caption(best, self._t), 11, color=ft.Colors.ON_SURFACE_VARIANT),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=3,
            ),
            width=_TILE_WIDTH,
            padding=4,
            border_radius=10,
            ink=True,
            tooltip=words.tier_label(best, self._t) or None,
            on_click=lambda e: self._open(tiers),
        )

    def _open(self, tiers: list[dict]) -> None:
        self._page.session.store.set(CONTEXT_KEY, {"tiers": tiers, "back": self._page.route})
        self._page.navigate(DETAIL_ROUTE)
