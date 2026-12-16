#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 11:16:27.310570
Revised: 2026/12/13 23:37:33.860266

The desktop updater's bottom banner. It shows one of two things, each closed by its own ✕:

- the "not installed" notice, while no download or restart is under way: the last replacement could not install its
  update, the banner says so and links to the releases page; it is shown from the start of the run until its ✕;
- the offer: an offered, downloading or ready update (the offer's own ✕ hides that version for the run).

Closing the notice never hides an offer, and the notice is shown at once when the app starts, not at the first check.
It renders the `DesktopUpdater` snapshot; the handlers come from `update_desktop.make_handlers`.
"""

import logging

import flet as ft

from branding.themes import surface_colors
from update import LOGGER_NAME
from update.controller import DesktopUpdater, Phase, Snapshot
from views.ui import loading_row, open_url
from views.update_desktop import Handlers, Ui, make_handlers
from views.update_desktop_text import RELEASES_PAGE, not_installed_text, status_text

_log = logging.getLogger(LOGGER_NAME)
SIDE_MARGIN = 12
BANNER_KEY = "desktop-update-banner"
NOTICE = "notice"
OFFER = "offer"
_WORKING = frozenset({Phase.DOWNLOADING, Phase.READY, Phase.INSTALLING})


def _notice_shows(snap: Snapshot, state: dict) -> bool:
    return (
        snap.not_installed is not None
        and snap.phase not in _WORKING
        and state.get("closed_notice") != snap.not_installed
    )


def _offer_shows(snap: Snapshot, state: dict) -> bool:
    if snap.phase is Phase.IDLE or snap.offer is None or snap.choices.skipped == snap.version:
        return False
    return state.get("closed") != snap.version


def _kind(snap: Snapshot, state: dict) -> str | None:
    """Which banner the snapshot calls for, or None when the banner has nothing to show."""
    if _notice_shows(snap, state):
        return NOTICE
    if _offer_shows(snap, state):
        return OFFER
    return None


def show_desktop_banner(ui: Ui, updater: DesktopUpdater) -> ft.Container | None:
    """Add the banner to page.overlay while there is a notice or an offer to show; None otherwise.

    The ✕ closes what the banner shows for this run only; Settings › Updates still shows the update.
    """
    snap = updater.snapshot()
    if _kind(snap, ui.state) is None:
        return None
    if any(getattr(c, "data", None) == BANNER_KEY for c in ui.page.overlay):
        return None  # one banner per run; the listener calls this again on every change
    banner = _Banner(ui, updater, make_handlers(ui, updater))
    banner.render(snap)
    ui.page.overlay.append(banner.container)
    # A control has no page until a page update takes it in (Flet attaches it while building that update), so the
    # banner is updated only after this one; the listener below would otherwise find it detached and remove it.
    ui.page.update()
    updater.subscribe(banner.listener)
    banner.listener(updater.snapshot())  # a change between the first snapshot and the subscribe is shown too
    return banner.container


class _Banner:
    """The banner's controls and the listener that keeps them in step with the updater."""

    def __init__(self, ui: Ui, updater: DesktopUpdater, handlers: Handlers):
        self._ui, self._updater, self._handlers = ui, updater, handlers
        bg, fg = surface_colors(ui.page)
        self._title = ft.Text(size=14, weight=ft.FontWeight.BOLD, color=fg)
        self._status = ft.Text(size=12, color=fg)
        self._action = ft.Container()
        self.container = ft.Container(bgcolor=bg, border_radius=12, padding=ft.Padding(16, 8, 4, 8))
        self.container.left, self.container.right, self.container.bottom = SIDE_MARGIN, SIDE_MARGIN, SIDE_MARGIN
        self.container.data = BANNER_KEY
        self._kind = NOTICE
        self._closing = ("closed", "")  # the ✕ sets this key in the UI state for what is shown now
        close = ft.IconButton(ft.Icons.CLOSE, icon_color=fg, tooltip=ui.tr("Close"), on_click=lambda _e: self.close())
        text = ft.Column([self._title, self._status], spacing=2, expand=True, tight=True)
        self.container.content = ft.Row([text, self._action, close], vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def render(self, current: Snapshot) -> None:
        self._kind = _kind(current, self._ui.state) or OFFER
        if self._kind == NOTICE:
            self._render_notice(current)
        else:
            self._render_offer(current)

    def _render_notice(self, current: Snapshot) -> None:
        _ = self._ui.tr
        self._closing = ("closed_notice", current.not_installed)
        self._title.value = _("Renar {version} was not installed").format(version=current.not_installed)
        self._status.value = not_installed_text(_)
        self._action.content = ft.TextButton(_("Releases"), on_click=lambda _e: open_url(self._ui.page, RELEASES_PAGE))

    def _render_offer(self, current: Snapshot) -> None:
        _ = self._ui.tr
        self._closing = ("closed", current.version)
        self._title.value = _("Renar {version} is available").format(version=current.version)
        # the title already says "available": the line is for the phases that change what the banner says
        self._status.value = "" if current.phase is Phase.AVAILABLE else status_text(current, _)
        self._action.content = _banner_action(current, self._handlers, self._ui)

    def close(self) -> None:
        """The ✕: hide what this banner shows for the rest of the run. An offer behind a closed notice still shows."""
        key, value = self._closing
        self._ui.state[key] = value
        self._refresh(self._updater.snapshot())

    def remove(self) -> None:
        self._updater.unsubscribe(self.listener)
        if self.container in self._ui.page.overlay:
            self._ui.page.overlay.remove(self.container)
            self._ui.page.update()

    def listener(self, current: Snapshot) -> None:
        self._refresh(current)

    def _refresh(self, current: Snapshot) -> None:
        if _kind(current, self._ui.state) is None:
            self.remove()
            return
        self.render(current)
        try:
            self.container.update()
        except RuntimeError:
            _log.debug("the banner is no longer on the page; removing it", exc_info=True)
            self.remove()  # the page is not showing the banner any more


def _banner_action(snap: Snapshot, handlers: Handlers, ui: Ui) -> ft.Control:
    _ = ui.tr
    if snap.phase is Phase.DOWNLOADING:
        return ft.Container(loading_row(ui.page), width=48)
    if snap.phase is Phase.READY:
        return ft.FilledButton(_("Update and restart"), on_click=handlers.restart)
    if snap.phase is Phase.AVAILABLE:
        return ft.FilledButton(_("Update"), on_click=handlers.download)
    return ft.Container()
