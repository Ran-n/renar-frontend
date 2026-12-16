#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:45:13.190751
Revised: 2026/12/14 02:42:05.312720

The desktop updater's Settings › Updates section (status line, automatic checks, skip, update, and the removal of an
older all-users copy). It renders the `DesktopUpdater` snapshot and calls its actions; the logic is in update/. The
bottom banner is `update_desktop_banner.py`, which shares the `Ui` and `Handlers` built here.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field

import flet as ft

from update import LOGGER_NAME
from update.controller import DesktopUpdater, InstallProblem, Phase, Snapshot
from update.download import Reason
from update.registration import OldCopy
from update.runtime import desktop
from views.update_desktop_text import failure_text, install_problem_text, removal_text, status_text

_DESKTOP_PLATFORMS = (ft.PagePlatform.WINDOWS, ft.PagePlatform.LINUX, ft.PagePlatform.MACOS)
_log = logging.getLogger(LOGGER_NAME)


@dataclass(frozen=True)
class Ui:
    """What the screens need from the running page: the page, its notifier, and the translator."""

    page: ft.Page
    notify: Callable
    tr: Callable
    state: dict = field(default_factory=dict)  # the banner's ✕ choice for this run: {"closed": version}


@dataclass(frozen=True)
class Handlers:
    """The tap handlers for one updater: download, restart, check, cancel, skip choices, and the old copy's removal."""

    download: Callable
    restart: Callable
    check_now: Callable
    cancel: Callable
    skip: Callable[[str], None]
    stop_skipping: Callable[[], None]
    remove_old: Callable[[OldCopy], None]


def on_desktop(page: ft.Page) -> bool:
    return not getattr(page, "web", False) and getattr(page, "platform", None) in _DESKTOP_PLATFORMS


def _download_handler(ui: Ui, updater: DesktopUpdater) -> Callable:
    _ = ui.tr

    def on_download_done(reason: Reason | None) -> None:
        if reason is None or reason is Reason.CANCELLED:  # a cancel is the user's own choice: no message
            return
        ui.notify(failure_text(reason, _), error=True)

    def start_download(_e=None) -> None:
        if not updater.start_download(on_done=on_download_done) and updater.snapshot().failure is Reason.NO_BLAKE3:
            ui.notify(failure_text(Reason.NO_BLAKE3, _), error=True)  # refused before any byte was fetched

    return start_download


def _restart_handler(ui: Ui, updater: DesktopUpdater) -> Callable:
    _ = ui.tr

    async def after_install(problem) -> None:
        if problem is InstallProblem.IN_PROGRESS:
            return  # a second tap while the first starts the helper: the first one closes the window, or says why not
        if problem is not None:
            ui.notify(install_problem_text(problem, _), error=True)
            return
        await ui.page.window.close()

    def install_then_close() -> None:
        # the copy of the folder is written off the UI thread; the window closes when the helper is started
        ui.page.run_task(after_install, updater.install_now())

    def restart(_e=None) -> None:
        if updater.is_busy():
            updater.request_install_on_close()  # the restart starts when the app closes; the banner says so
            return
        ui.page.run_thread(install_then_close)

    return restart


def _removal_handler(ui: Ui, updater: DesktopUpdater) -> Callable[[OldCopy], None]:
    _ = ui.tr

    def remove_old_then_tell(old: OldCopy) -> None:
        result = updater.remove_old_copy()
        ui.notify(removal_text(result, old.folder, _), error=result.problem is not None)

    return lambda old: ui.page.run_thread(remove_old_then_tell, old)


def make_handlers(ui: Ui, updater: DesktopUpdater) -> Handlers:
    return Handlers(
        download=_download_handler(ui, updater),
        restart=_restart_handler(ui, updater),
        check_now=lambda _e=None: ui.page.run_thread(updater.check_now),
        cancel=lambda _e=None: updater.cancel_download(),
        skip=updater.skip,
        stop_skipping=updater.stop_skipping,
        remove_old=_removal_handler(ui, updater),
    )


def desktop_update_controls(page: ft.Page, notify, _) -> list[ft.Control]:
    """The Settings › Updates block as controls to list in Profile; none on a phone or web build.

    A build from source gets its source line and no update controls.
    """
    if not on_desktop(page):
        return []
    ui = Ui(page, notify, _)
    heading = ft.Text(_("Updates"), weight=ft.FontWeight.BOLD)
    updater = desktop()
    if updater is None:
        source_line = ft.Text(_("This copy was built from source. Update it with git pull and a new build."), size=12)
        return [_inset(heading, source_line)]
    return [_inset(heading, _section(ui, updater, make_handlers(ui, updater)))]


def _inset(*controls: ft.Control) -> ft.Container:
    """The block as one column inset like the tiles around it, so its text lines up with their text."""
    return ft.Container(
        padding=ft.Padding(left=16, top=8, right=16, bottom=8),
        content=ft.Column(list(controls), spacing=8),
    )


def _section(ui: Ui, updater: DesktopUpdater, handlers: Handlers) -> ft.Column:
    _ = ui.tr
    status = ft.Text(size=12, color=ft.Colors.ON_SURFACE_VARIANT)
    buttons = ft.Row(wrap=True, spacing=8)
    auto = ft.Switch(label=_("Check for updates automatically"), on_change=lambda e: updater.set_auto(e.control.value))
    old = _old_copy_row(ui, updater.old_copy(), handlers)

    def render(snap: Snapshot) -> None:
        status.value = status_text(snap, _)
        auto.value = snap.choices.auto
        buttons.controls = _buttons(snap, handlers, _)

    def listener(snap: Snapshot) -> None:
        render(snap)
        try:
            for control in (status, buttons, auto):
                control.update()
        except RuntimeError:
            _log.debug("the updates section is no longer on the page; no longer listening", exc_info=True)
            updater.unsubscribe(listener)  # the screen is gone

    render(updater.snapshot())
    updater.subscribe(listener)
    return ft.Column([status, buttons, auto, *old], spacing=8)


def _old_copy_row(ui: Ui, old: OldCopy | None, handlers: Handlers) -> list[ft.Control]:
    """The line and the button for an older all-users copy the registry names; none when there is no such copy.

    The row is listed again the next time Settings opens, so a copy removed here is no longer offered there.
    """
    if old is None:
        return []
    _ = ui.tr
    line = ft.Text(_("An older copy of Renar is installed in {folder}.").format(folder=old.folder), size=12)
    button = ft.OutlinedButton(_("Remove the old copy"), on_click=lambda _e: handlers.remove_old(old))
    return [line, button]


def _buttons(snap: Snapshot, handlers: Handlers, _) -> list[ft.Control]:
    shown: list[ft.Control] = [ft.OutlinedButton(_("Check now"), on_click=handlers.check_now)]
    if snap.phase is Phase.AVAILABLE and snap.offer is not None:
        if snap.choices.skipped == snap.version:
            shown.append(ft.TextButton(_("Stop skipping"), on_click=lambda _e: handlers.stop_skipping()))
        else:
            shown.append(ft.TextButton(_("Skip this version"), on_click=lambda _e: handlers.skip(snap.version)))
        shown.append(ft.FilledButton(_("Update"), on_click=handlers.download))
    elif snap.phase is Phase.DOWNLOADING:
        shown.append(ft.TextButton(_("Cancel"), on_click=handlers.cancel))
    elif snap.phase is Phase.READY:
        shown.append(ft.FilledButton(_("Update and restart"), on_click=handlers.restart))
    return shown
