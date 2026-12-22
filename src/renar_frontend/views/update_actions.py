#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/16 12:00:00.000000
Revised: 2026/12/22 11:35:39.684357

What an "Update" tap does and what the status line says, shared by the
Profile "App version" tile and the bottom update banner, so both drive the
same download and show the same progress (app_update.py holds the logic).
"""

import logging
from collections.abc import Callable

import flet as ft

import app_update

_log = logging.getLogger(__name__)


# Size reason: over the limits until BACKLOG B62 splits it.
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


def download_failure_text(result: app_update.DownloadResult, _) -> str | None:
    """What to tell the user when a download didn't finish, or None for a download that did or was cancelled."""
    texts = {
        app_update.DownloadResult.DAMAGED: _(
            "The download didn't match its checksum or size, so it wasn't installed. Try again."
        ),
        app_update.DownloadResult.UNSIGNED: _(
            "The download isn't signed with Renar's release key, so it wasn't installed."
        ),
        app_update.DownloadResult.FAILED: _("Couldn't download the update. Check your connection and try again."),
        app_update.DownloadResult.TIMED_OUT: _(
            "The download took longer than 30 minutes and was stopped. Tap Update to continue where it stopped."
        ),
        app_update.DownloadResult.TOO_LARGE: _("The update is larger than 200 MB, so it wasn't downloaded."),
        app_update.DownloadResult.NOT_HTTPS: _("The update's download address isn't https, so it wasn't downloaded."),
    }
    return texts.get(result)


def notice_text(notice: app_update.Notice, _) -> str:
    """The Profile update line for a notice (see app_update.Notice)."""
    texts = {
        app_update.Notice.CHECK_FAILED: _("Couldn't check for updates. Try again later."),
        app_update.Notice.RELEASE_TOO_LARGE: _(
            "A newer version is larger than 200 MB, so Renar can't download it here."
        ),
        app_update.Notice.RELEASE_NOT_HTTPS: _(
            "A newer version's download address isn't https, so Renar won't download it."
        ),
    }
    return texts[notice]


# Size reason: over the limits until BACKLOG B62 splits it.
def update_tap_handler(page: ft.Page, ctl: app_update.UpdateController, notify, _) -> Callable:
    """on_click for an Update button: install a verified download, or start
    downloading and install once it is verified."""

    def on_download_done(result: app_update.DownloadResult) -> None:
        if result is app_update.DownloadResult.OK:
            snap = ctl.snapshot()
            if snap.apk_path is not None:
                page.run_task(run_install, page, snap.apk_path, notify, _)
            return
        text = download_failure_text(result, _)
        if text is not None:
            notify(text, error=True)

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


def ready_text(snap: app_update.Snapshot, _) -> str | None:
    """Once a verified APK waits for Android's installer: what Google Play Protect may do and which buttons let the
    update through (it blocked a signed Renar update as "Harmful app" on a real phone, TODO 88). None otherwise."""
    if snap.state is not app_update.State.READY:
        return None
    return _("Checked and ready. If Play Protect blocks it, tap More details, then Install anyway.")
