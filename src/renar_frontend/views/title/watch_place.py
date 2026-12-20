#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/01 10:45:13.678931
Revised: 2026/12/20 23:11:36.661438

Where something was watched (renar-backend item 66), chosen in the page.

Beside a watch's date (item 52) a chip shows the place: the platform's logo and
name and the icon of the screen, either alone, or "Where?" when neither is said.
Tapping it opens the choices under the line, in the page (no dialog). What it was
seen on and the platform it came from are two separate choices, so "Prime Video,
on the TV" is one tap each; tapping a chosen one again clears it. A tap shows at
once and is saved behind it, and the choices stay open for the next one.
"""

import asyncio
import logging
import threading
from collections.abc import Callable
from dataclasses import replace

import flet as ft

from api_client import ApiClient, log_api_failure
from api_params import WatchPlaceKey
from i18n import tr
from views.title.watch_place_marks import (
    SCREENS,
    known_providers,
    place_marks,
    place_name,
    platform_name,
    screen_name,
    session_providers,
)
from views.title.watch_place_platforms import PlatformChoices
from views.title.watch_place_prefs import remember
from views.title.watch_place_tiles import SCREEN_ICON, Choice, heading, mark_tiles, screen_row
from views.ui import make_notifier, run_action

_log = logging.getLogger(__name__)
_PANEL_WIDTH = 520


class WatchPlaceChip:
    """The chip (`chip`) and the choices it opens (`panel`, placed under the
    line). `save(where)` runs off the UI loop: it sends the new place and lets
    the page read it back, without a repaint, which would close the choices."""

    def __init__(self, page: ft.Page, api: ApiClient, where: WatchPlaceKey, *, save: Callable[[WatchPlaceKey], object]):
        self._page = page
        self._api = api
        self._where = where  # as shown: the last tap, saved or on its way
        self._stored = where  # as the server has it
        self._save = save
        self._saving = False  # a save is in flight; with _where, guarded by _state: the saves end on a worker
        self._state = threading.Lock()
        self._screens = ft.Container()
        self.platforms = PlatformChoices(page, api, self.pick)
        self.chip = ft.Container(
            on_click=self.toggle,
            ink=True,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=16,
            padding=ft.Padding.symmetric(horizontal=10, vertical=4),
        )
        self.panel = self._panel()
        self._draw_chip()
        self._draw_screens()
        if where.provider_id is not None and known_providers(api) is None:
            page.run_task(self._name_platform)  # the chip says "Streaming" until the names are had

    async def _name_platform(self) -> None:
        """Fetch the platforms off the UI loop, then name the chip's one. A failure leaves "Streaming": the place
        is still right, only its name waits for the next opening."""
        try:
            services = await asyncio.to_thread(session_providers, self._api)
        except Exception:
            log_api_failure(_log, "could not name the watch's platform")
            return
        if self.platforms.services is None:  # a short list (the catalog down) is not kept by the session: keep it here
            self.platforms.services = services
        self._draw_chip()
        self._page.update()

    def _panel(self) -> ft.Container:
        return ft.Container(
            content=ft.Column(
                [
                    heading(tr(self._page)("Screen")),
                    self._screens,
                    self.platforms.search_row,
                    self.platforms.results,
                ],
                spacing=8,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            visible=False,
            width=_PANEL_WIDTH,  # on a phone the page is narrower and wins
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=16,
            padding=12,
        )

    def _draw_chip(self) -> None:
        _ = tr(self._page)
        known = known_providers(self._api) or self.platforms.services
        mark, *screen = place_marks(self._api, self._where, known)
        label = platform_name(self._where, known, _) or screen_name(self._where, _) or _("Where?")
        name = ft.Text(label, size=13, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, expand=True, expand_loose=True)
        self.chip.content = ft.Row(
            [mark, name, *screen], spacing=6, tight=True, vertical_alignment=ft.CrossAxisAlignment.CENTER
        )
        said = [place_name(self._where, known, _)] if self._where != WatchPlaceKey() else []
        self.chip.tooltip = ": ".join([_("Where you watched it"), *said])

    def _draw_screens(self) -> None:
        _ = tr(self._page)
        self._screens.content = screen_row(
            [
                Choice(("screen", key), ft.Icon(icon, size=SCREEN_ICON), _(label), key == self._where.screen)
                for key, (icon, label) in SCREENS.items()
            ],
            self.pick,
        )

    def _redraw(self) -> None:
        self._draw_chip()
        self._draw_screens()
        self.platforms.draw(self._where.provider_id)
        self._page.update()

    def _mark(self) -> None:
        """After a tap or a failed save: the same tiles, restyled, so a tap made meanwhile still reaches its tile."""
        self._draw_chip()
        mark_tiles(self._screens.content.controls, ("screen", self._where.screen))
        self.platforms.mark(self._where.provider_id)
        self._page.update()

    def toggle(self, e=None) -> None:
        self.panel.visible = not self.panel.visible
        self._page.update()
        if self.panel.visible:
            self._page.run_task(self._open_platforms)

    async def _open_platforms(self) -> None:
        if await self.platforms.load(self._where.provider_id):
            self._redraw()  # the chip too: it can name its platform now

    # ---------- saving ----------

    def pick(self, key: tuple[str, str | int]) -> None:
        """Choose a screen or a platform, or clear it when it is the one already chosen. The other one stays."""
        kind, value = key
        field = "screen" if kind == "screen" else "provider_id"
        with self._state:
            self._where = replace(self._where, **{field: None if getattr(self._where, field) == value else value})
            start = not self._saving
            self._saving = True
            sent = self._where
        self._mark()
        if start:
            self._send(sent)

    def _send(self, sent: WatchPlaceKey) -> None:
        """Save `sent`; the caller has marked a save in flight. Taps made meanwhile are sent together when it ends,
        so the last one always wins and only one save is ever on its way."""
        unreachable = tr(self._page)("Cannot reach server")
        route = self._page.route

        def failed(message: str) -> None:
            with self._state:
                self._saving = False
                self._where = self._stored  # the taps made meanwhile were never sent: all of them go
            self._mark()
            if self._page.route == route:  # once the reader has left the screen: no toast over another one
                self._say_failed(message if message == unreachable else None)

        run_action(
            self._page,
            self._api,
            lambda: self._save(sent),
            on_error=failed,
            unreachable_msg=unreachable,
            on_success=lambda: self._saved(sent),
        )

    def _saved(self, sent: WatchPlaceKey) -> None:
        if sent.provider_id is not None and sent.provider_id != self._stored.provider_id:
            self._page.run_task(remember, self._api, sent.provider_id)
        with self._state:
            self._stored = sent
            following = self._where if self._where != sent else None
            self._saving = following is not None
        if following is not None:
            self._send(following)

    def _say_failed(self, message: str | None) -> None:
        text = message or tr(self._page)("Could not save where you watched it — please try again.")
        make_notifier(self._page)(text, error=True)


def date_and_place(date_line: ft.Control | None, chip: WatchPlaceChip | None) -> list[ft.Control]:
    """The date line with the place chip beside it, and the choices under both.
    Where both don't fit side by side the chip goes whole to the next line."""
    if date_line is None:
        return []
    if chip is None:
        return [date_line]
    row = ft.Row(
        [date_line, chip.chip],
        wrap=True,
        spacing=8,
        run_spacing=6,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    return [ft.Column([row, chip.panel], spacing=8, tight=True)]
