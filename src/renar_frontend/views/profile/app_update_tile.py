#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/09 21:52:54.420211
Revised: 2026/11/09 23:36:49.319299

Profile → About "App version" tile: shows the running version, and on a
sideloaded Android build with a newer release published, "0.22.0 · 0.23.0
available" plus an Update button that downloads, verifies and installs it
(see app_update.py for the logic; this module only renders its state).
"""

import logging

import flet as ft

import app_update
from api_client import frontend_version
from views.ui import loading_row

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


def app_version_tile(page: ft.Page, view_ref: dict, notify, _) -> ft.ListTile:
    """`view_ref["view"]` is filled in by the caller once its View exists, so
    the progress listener can drop itself when that View is left."""
    current = frontend_version()
    ctl = app_update.controller()
    subtitle = ft.Text(current, size=12, color=ft.Colors.ON_SURFACE_VARIANT)
    tile = ft.ListTile(leading=ft.Icon(ft.Icons.PHONE_ANDROID), title=ft.Text(_("App version")), subtitle=subtitle)
    if ctl is None:
        return tile

    def on_download_done(result: app_update.DownloadResult) -> None:
        if result is app_update.DownloadResult.DAMAGED:
            notify(_("The download was damaged. Try again."), error=True)
        elif result is app_update.DownloadResult.FAILED:
            notify(_("Couldn't download the update. Check your connection and try again."), error=True)
        elif result is app_update.DownloadResult.OK:
            snap = ctl.snapshot()
            if snap.apk_path is not None:
                page.run_task(run_install, page, snap.apk_path, notify, _)

    def on_update_click(e) -> None:
        snap = ctl.snapshot()
        if snap.state is app_update.State.READY and snap.apk_path is not None:
            page.run_task(run_install, page, snap.apk_path, notify, _)
        else:
            ctl.start_download(on_done=on_download_done)

    def render(snap: app_update.Snapshot) -> None:
        if snap.release is None:
            subtitle.value, tile.trailing = current, None
            return
        latest = snap.release["version"]
        if snap.state is app_update.State.DOWNLOADING:
            subtitle.value = _("Downloading… {percent}%").format(percent=snap.percent)
            tile.trailing = ft.Container(loading_row(page), width=48)
        else:
            subtitle.value = _("{current} · {latest} available").format(current=current, latest=latest)
            tile.trailing = ft.FilledButton(_("Update"), on_click=on_update_click)

    def listener(snap: app_update.Snapshot) -> None:
        view = view_ref.get("view")
        if view is not None and view not in page.views:
            ctl.unsubscribe(listener)  # Profile was left; the download keeps going
            return
        render(snap)
        try:
            tile.update()
        except RuntimeError:
            ctl.unsubscribe(listener)  # not on screen (any more)

    render(ctl.snapshot())
    ctl.subscribe(listener)
    return tile
