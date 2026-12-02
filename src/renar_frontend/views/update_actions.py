#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/16 12:00:00.000000
Revised: 2026/11/30 03:36:32.105979

What an "Update" tap does and what the status line says, shared by the
Profile "App version" tile and the bottom update banner, so both drive the
same download and show the same progress (app_update.py holds the logic).
"""
# File-size reason: functions over the clean-code limits (`on_download_done` (nesting 4)) until the split
# planned in BACKLOG.md B62 lands.

import logging
from collections.abc import Callable

import flet as ft

import app_update

_log = logging.getLogger(__name__)


async def run_install(page: ft.Page, path, notify, _) -> None:
    """Hand a verified APK to Android's installer and report the outcome."""
    from flet_apk_installer import ApkInstaller

    try:
        raw = await ApkInstaller().install(str(path))
    except Exception as exc:
        _log.error("could not reach the native APK installer", exc_info=True)
        raw = f"error:{exc}"
    outcome, _detail = app_update.install_outcome(raw)
    if outcome is app_update.InstallOutcome.NEEDS_PERMISSION:
        notify(_("Allow Renar to install updates, then tap Update again."))
    elif outcome is app_update.InstallOutcome.ERROR:
        notify(_("Couldn't start the installer."), error=True)


def update_tap_handler(page: ft.Page, ctl: app_update.UpdateController, notify, _) -> Callable:
    """on_click for an Update button: install a verified download, or start
    downloading and install once it is verified."""

    def on_download_done(result: app_update.DownloadResult) -> None:
        if result is app_update.DownloadResult.DAMAGED:
            notify(_("The download was damaged. Try again."), error=True)
        elif result is app_update.DownloadResult.FAILED:
            notify(_("Couldn't download the update. Check your connection and try again."), error=True)
        elif result is app_update.DownloadResult.OK:
            snap = ctl.snapshot()
            if snap.apk_path is not None:
                page.run_task(run_install, page, snap.apk_path, notify, _)

    def on_click(e) -> None:
        snap = ctl.snapshot()
        if snap.state is app_update.State.READY and snap.apk_path is not None:
            page.run_task(run_install, page, snap.apk_path, notify, _)
        else:
            ctl.start_download(on_done=on_download_done)

    return on_click


def is_downloading(snap: app_update.Snapshot) -> bool:
    return snap.state is app_update.State.DOWNLOADING


def downloading_text(snap: app_update.Snapshot, _) -> str:
    return _("Downloading… {percent}%").format(percent=snap.percent)
