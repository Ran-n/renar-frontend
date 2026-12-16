#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:39:40.439340
Revised: 2026/12/13 22:45:16.317806

The dialog that lists one title's (or episode's) watch-throughs, shared by the
rewatch history and the rating history: it opens at once with a spinner, loads
off the UI loop, and runs one change at a time, reloading after each.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from i18n import tr
from views.ui import close_dialog, handle_401, loading_row, make_notifier, run_action

_log = logging.getLogger(__name__)


@dataclass(frozen=True)
class WatchScope:
    """Whose watch-throughs: a whole title, or one episode of it."""

    item_id: int
    season: int | None
    episode: int | None


class WatchEventsDialog:
    # Size reason: over the limits until BACKLOG B36 splits it.
    def __init__(self, page: ft.Page, api: ApiClient, scope: WatchScope, on_changed: Callable[[dict], None]):
        self._page = page
        self._api = api
        self._scope = scope
        self._on_changed = on_changed
        self._notify = make_notifier(page)
        self._list = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, tight=True)
        self._saving = False
        # set by the screen that uses the dialog
        self.row: Callable[[dict], ft.Control] = lambda event: ft.Text(event["watched_at"])
        self.shows: Callable[[dict], bool] = lambda event: True
        self.load_failed = ""

    @property
    def page(self) -> ft.Page:
        return self._page

    def open(self, title: str, width: int) -> None:
        _ = tr(self._page)
        self._list.controls = [loading_row(self._page)]
        self._dialog = ft.AlertDialog(
            title=ft.Row([
                ft.Text(title, size=16, weight=ft.FontWeight.W_600, expand=True),
                ft.IconButton(
                    ft.Icons.CLOSE, tooltip=_("Close"), on_click=lambda e: close_dialog(self._page, self._dialog)
                ),
            ]),
            content=ft.Container(content=self._list, width=width, height=200),
        )
        self._page.show_dialog(self._dialog)
        self._page.run_thread(self.load)

    def load(self) -> None:
        """Runs on a worker thread."""
        scope = self._scope
        try:
            events = self._api.list_rewatch_events(scope.item_id, scope.season, scope.episode)
            controls = self._rows(events)
        except Exception as err:
            log_api_failure(_log, "could not load watch events for %r", scope)
            if not (isinstance(err, ApiError) and handle_401(self._page, self._api, err)):
                self._show([self._note(self.load_failed)])
            return
        self._show(controls)

    def _rows(self, events: list[dict]) -> list[ft.Control]:
        """One row per shown event. Built inside `load`'s try: a row that cannot be drawn fails the whole list visibly
        rather than leaving the spinner up."""
        shown = [event for event in events if self.shows(event)]
        return [self.row(event) for event in shown] or [self._note(tr(self._page)("No rewatches yet"))]

    def change(self, action: Callable[[], dict], failed: str) -> None:
        """Run `action` (answers the item's new summary), then reload. Ignored
        while another change is on its way: a second tap must not repeat it."""
        if self._saving:
            return
        self._saving = True

        def work():
            try:
                summary = action()
            finally:
                self._saving = False
            self._on_changed(summary)

        run_action(
            self._page,
            self._api,
            work,
            on_error=lambda msg: self._notify(failed, error=True),
            unreachable_msg=failed,
            on_success=self.load,
        )

    def _show(self, controls: list[ft.Control]) -> None:
        self._list.controls = controls
        self._page.update()

    @staticmethod
    def _note(text: str) -> ft.Text:
        return ft.Text(text, size=13, color=ft.Colors.ON_SURFACE_VARIANT)


# Size reason: over the limits until BACKLOG B36 splits it.
def redate_handler(dialog: WatchEventsDialog, api: ApiClient, item_id: int, event: dict) -> Callable[[datetime], None]:
    """What a history row's date pencil does with the moment picked: the
    dialog saves it, one change at a time, and reloads."""

    def redate(moment: datetime) -> None:
        dialog.change(
            lambda: api.set_watch_event_date(item_id, event["id"], moment),
            tr(dialog.page)("Could not change the date — please try again."),
        )

    return redate
