#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/01 10:45:13.678931
Revised: 2026/12/07 17:22:57.549081

Where something was watched (renar-backend item 66), chosen in the page.

Beside a watch's date (item 52) a chip shows the place: the streaming
service's logo and name, or an icon and "Cinema", "TV", "Disc", "File",
"Other"; "Where?" when not said. Tapping it opens the choices under the line,
in the page (no dialog): the five places, then the services, the ones used
before on this device first and the rest in the server's order, with a search
field. Tapping the chosen one again clears it. The services are fetched once
per session; when they can't be, the five places still work.
"""

import asyncio
import logging
from collections.abc import Callable

import flet as ft

from api_client import ApiClient, log_api_failure
from api_params import WatchPlaceKey
from i18n import tr
from views.title.watch_place_marks import (
    MAX_SERVICES_SHOWN,
    PLACES,
    STREAMING_ICON,
    known_providers,
    logo_tile,
    ordered_services,
    place_mark,
    place_name,
    session_providers,
)
from views.title.watch_place_prefs import load_remembered, remember
from views.ui import make_notifier, run_action

_log = logging.getLogger(__name__)

_SAVING_OPACITY = 0.4


class WatchPlaceChip:
    """The chip (`chip`) and the choices it opens (`panel`, placed under the
    line). `save(where)` runs off the UI loop and sends the new place;
    `on_saved` then repaints the page."""

    # Size reason: over the limits until BACKLOG B36 splits it.
    def __init__(
        self,
        page: ft.Page,
        api: ApiClient,
        where: WatchPlaceKey,
        save: Callable[[WatchPlaceKey], object],
        on_saved: Callable[[], None],
    ):
        _ = tr(page)
        self._page = page
        self._api = api
        self._where = where
        self._save = save
        self._on_saved = on_saved
        self._saving = False
        self._remembered: list[int] = []
        self._search = ft.TextField(
            hint_text=_("Search services"), dense=True, prefix_icon=ft.Icons.SEARCH, on_change=self._filter
        )
        # fixed-size chips, nothing expands: safe to wrap
        self._services = ft.Row(wrap=True, spacing=6, run_spacing=6)
        self.panel = ft.Container(
            content=ft.Column([self._places_row(), self._search, self._services], spacing=8, tight=True),
            visible=False,
            padding=ft.Padding.only(top=4),
        )
        self.chip = self._chip()

    def _chip(self) -> ft.Container:
        _ = tr(self._page)
        return ft.Container(
            content=ft.Row(
                [
                    place_mark(self._api, self._where, known_providers(self._api)),
                    ft.Text(
                        place_name(self._where, known_providers(self._api), _),
                        size=13,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
                spacing=6,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            tooltip=_("Where you watched it"),
            on_click=self.toggle,
            ink=True,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=16,
            padding=ft.Padding.symmetric(horizontal=10, vertical=4),
        )

    def _places_row(self) -> ft.Row:
        _ = tr(self._page)
        chips = [
            self._choice(WatchPlaceKey(place), ft.Icon(icon, size=18), _(label))
            for place, (icon, label) in PLACES.items()
        ]
        # fixed-size chips, nothing expands: safe to wrap
        return ft.Row(chips, wrap=True, spacing=6, run_spacing=6)

    def _choice(self, where: WatchPlaceKey, mark: ft.Control, label: str) -> ft.Container:
        chosen = where == self._where
        return ft.Container(
            content=ft.Row([mark, ft.Text(label, size=13)], spacing=6, tight=True),
            bgcolor=ft.Colors.PRIMARY_CONTAINER if chosen else None,
            border=ft.Border.all(1, ft.Colors.PRIMARY if chosen else ft.Colors.OUTLINE_VARIANT),
            border_radius=16,
            padding=ft.Padding.symmetric(horizontal=10, vertical=6),
            on_click=lambda e: self.choose(where),
            data=where,
        )

    # ---------- opening and the services ----------

    def toggle(self, e=None) -> None:
        if self._saving:
            return
        self.panel.visible = not self.panel.visible
        self._page.update()
        if self.panel.visible:
            self._page.run_task(self._load_services)

    async def _load_services(self) -> None:
        self._remembered = await load_remembered(self._api)
        if known_providers(self._api) is None:
            self._show_status(None)
            try:
                await asyncio.to_thread(session_providers, self._api)
            except Exception:
                log_api_failure(_log, "could not load the streaming services")
                self._show_status(tr(self._page)("Could not load the services"))
                return
        self._render_services()

    def retry(self, e=None) -> None:
        self._page.run_task(self._load_services)

    def _show_status(self, message: str | None) -> None:
        """A spinner while the services load (None), or a failure with "Try again"."""
        _ = tr(self._page)
        if message is None:
            self._services.controls = [ft.ProgressRing(width=18, height=18, stroke_width=2)]
        else:
            self._services.controls = [
                ft.Row(
                    [
                        ft.Text(message, size=13, color=ft.Colors.ERROR),
                        ft.TextButton(_("Try again"), on_click=self.retry),
                    ],
                    wrap=True,
                )
            ]
        self._page.update()

    def _render_services(self) -> None:
        services = ordered_services(known_providers(self._api) or [], self._remembered, self._search.value or "")
        self._services.controls = [
            self._choice(WatchPlaceKey("streaming", p["id"]), self._service_mark(p), p["name"])
            for p in services[:MAX_SERVICES_SHOWN]
        ]
        self._page.update()

    def _service_mark(self, service: dict) -> ft.Control:
        if service.get("logo_url"):
            return logo_tile(self._api, service["logo_url"], 20)
        return ft.Icon(STREAMING_ICON, size=18)

    def _filter(self, e=None) -> None:
        if known_providers(self._api) is not None:
            self._render_services()

    # ---------- saving ----------

    def choose(self, where: WatchPlaceKey) -> None:
        """Save `where`, or clear the place when it is the one already chosen."""
        if self._saving:
            return  # one change at a time: a second tap must not send another
        new = WatchPlaceKey() if where == self._where else where
        self._set_saving(True)
        _ = tr(self._page)
        unreachable = _("Cannot reach server")

        def failed(message: str) -> None:
            self._set_saving(False)
            text = message if message == unreachable else _("Could not save where you watched it — please try again.")
            make_notifier(self._page)(text, error=True)

        def succeeded() -> None:
            self._set_saving(False)
            if new.provider_id is not None:
                self._page.run_task(remember, self._api, new.provider_id)
            self._on_saved()

        run_action(
            self._page,
            self._api,
            lambda: self._save(new),
            on_error=failed,
            unreachable_msg=unreachable,
            on_success=succeeded,
        )

    def _set_saving(self, saving: bool) -> None:
        """The choices greyed out and deaf to taps while a place is on its way."""
        self._saving = saving
        self.panel.disabled = saving
        self.panel.opacity = _SAVING_OPACITY if saving else 1.0
        self._page.update()


def date_and_place(date_line: ft.Control | None, chip: WatchPlaceChip | None) -> list[ft.Control]:
    """The date line with the place chip beside it, and the choices under both.
    The date gives way (it wraps) so the chip never pushes off a 360 px screen."""
    if date_line is None:
        return []
    if chip is None:
        return [date_line]
    row = ft.Row(
        [ft.Container(content=date_line, expand=True, expand_loose=True), chip.chip],
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    return [ft.Column([row, chip.panel], spacing=4, tight=True)]
