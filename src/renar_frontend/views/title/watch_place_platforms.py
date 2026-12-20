#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/20 17:57:06.897153
Revised: 2026/12/20 22:50:58.143422

The platforms of the place picker (item 53): a search field over a grid that shows the ones used before on this
device first, then the server's order (those offered in the device's country first), then the ones that are no
streaming service. They are fetched once per session; a failure says so in their place, with "Try again".
"""

import asyncio
import logging
from collections.abc import Callable

import flet as ft

from api_client import ApiClient, log_api_failure
from i18n import tr
from views.load_failure import failure_with_retry
from views.title.watch_place_marks import (
    OWN_PLATFORMS,
    known_providers,
    matching_services,
    ordered_services,
    service_mark,
    service_name,
    session_providers,
)
from views.title.watch_place_prefs import load_remembered
from views.title.watch_place_tiles import LOGO, Choice, heading, mark_tiles, platform_grid

_log = logging.getLogger(__name__)

# two rows of services at first; each "Show more" adds six
FIRST_SERVICES = 8
MORE_SERVICES = 24


class PlatformChoices:
    """`search_row` (the heading and the search field) and `results` under it. `on_pick(key)` gets a tapped tile's
    key; the owner answers with `draw(chosen)`."""

    def __init__(self, page: ft.Page, api: ApiClient, on_pick: Callable[[tuple[str, str | int]], None]):
        _ = tr(page)
        self._page = page
        self._api = api
        self._on_pick = on_pick
        self._chosen: int | None = None
        self._first: list[int] = []  # listed first, settled when the choices open so a tap moves no tile
        self._limit = FIRST_SERVICES
        self.services: list[dict] | None = None  # this opening's platforms; None until they are had
        self.search = ft.TextField(
            hint_text=_("Search platforms"),
            dense=True,
            expand=True,
            text_size=13,
            border_radius=20,
            content_padding=ft.Padding.symmetric(horizontal=12, vertical=8),
            prefix_icon=ft.Icon(ft.Icons.SEARCH, size=18),
            on_change=self._filter,
        )
        self.search_row = ft.Row([heading(_("Platform")), self.search], spacing=12)
        self.results = ft.Column(spacing=8, tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

    async def load(self, chosen: int | None) -> bool:
        """Settle the order and fetch the platforms if this session has none yet. False when they can't be had."""
        self._chosen = chosen
        remembered = await load_remembered(self._api)
        self._first = [i for i in dict.fromkeys((chosen, *remembered)) if i is not None]
        self.services = known_providers(self._api)
        if self.services is None:
            self._show_status(None)
            try:
                self.services = await asyncio.to_thread(session_providers, self._api)
            except Exception:
                log_api_failure(_log, "could not load the streaming services")
                self._show_status(tr(self._page)("Could not load the services"))
                return False
        self.draw(chosen)
        return True

    def draw(self, chosen: int | None) -> None:
        """The grid with `chosen` marked; the caller updates the page. Nothing while the platforms aren't known."""
        self._chosen = chosen
        known = self.services
        if known is None:
            return
        _ = tr(self._page)
        query = self.search.value or ""
        services = matching_services(ordered_services(known, self._first, _, chosen=chosen), query, _)
        if not services:
            self.results.controls = [ft.Text(_("No matches found"), size=13, color=ft.Colors.ON_SURFACE_VARIANT)]
            return
        # what is no streaming service has its own rows at the end, unless it is searched for or was used before
        own = [] if query.strip() else [p for p in services if p.get("own") and p["id"] not in self._first]
        listed = [p for p in services if p not in own]
        shown = [self._grid(listed[: self._limit])] if listed else []
        if len(listed) > self._limit:
            shown.append(ft.TextButton(_("Show more"), on_click=self._show_more))
        self.results.controls = [*shown, self._grid(sorted(own, key=_own_rank))] if own else shown

    def mark(self, chosen: int | None) -> None:
        """Mark `chosen` in the tiles already drawn, without drawing new ones; the caller updates the page."""
        self._chosen = chosen
        for grid in self.results.controls:
            if isinstance(grid, ft.ResponsiveRow):
                mark_tiles(grid.controls, ("platform", chosen))

    def _grid(self, services: list[dict]) -> ft.ResponsiveRow:
        _ = tr(self._page)
        choices = [
            Choice(("platform", p["id"]), service_mark(self._api, p, LOGO), service_name(p, _), p["id"] == self._chosen)
            for p in services
        ]
        return platform_grid(choices, self._on_pick)

    def _retry(self, e=None) -> None:
        self._page.run_task(self._load_again)

    async def _load_again(self) -> None:
        if await self.load(self._chosen):
            self._page.update()

    def _show_status(self, message: str | None) -> None:
        """A spinner while the platforms load (None), or a failure with "Try again"."""
        waiting = ft.Row([ft.ProgressRing(width=18, height=18, stroke_width=2)])
        self.results.controls = [waiting if message is None else failure_with_retry(self._page, message, self._retry)]
        self._page.update()

    def _show_more(self, e=None) -> None:
        self._limit += MORE_SERVICES
        self.draw(self._chosen)
        self._page.update()

    def _filter(self, e=None) -> None:
        self._limit = FIRST_SERVICES
        self.draw(self._chosen)
        self._page.update()


def _own_rank(service: dict) -> int:
    order = list(OWN_PLATFORMS)
    return order.index(service["own"]) if service["own"] in order else len(order)
