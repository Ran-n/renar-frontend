#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/09 21:52:54.420211
Revised: 2026/12/22 11:35:39.739274

Profile → About "App version" tile: shows the running version, and on a
sideloaded Android build with a newer release published, "0.22.0 · 0.23.0
available" plus an Update button that downloads, verifies and installs it
(see app_update.py for the logic, views/update_actions.py for the tap; this
module only renders its state).
"""

import flet as ft

import app_update
from api_client import build_channel, build_identifier, frontend_version
from licenses import build_label
from views.ui import loading_row
from views.update_actions import (
    downloading_text,
    is_downloading,
    notice_text,
    ready_text,
    run_install,
    update_tap_handler,
)

__all__ = ["app_version_tile", "run_install"]


# Size reason: over the limits until BACKLOG B37 splits it.
def app_version_tile(page: ft.Page, view_ref: dict, notify, _) -> ft.ListTile:  # noqa: PLR0915 until BACKLOG B37 splits it
    """`view_ref["view"]` is filled in by the caller once its View exists, so
    the progress listener can drop itself when that View is left. The title is
    the app's name; the subtitle reads "version · build · channel" (for example
    "0.22.0 · build 1a2b3c4 · Sideloaded APK") until an update is offered."""
    current = frontend_version()
    label = _("{version} · build {build} · {channel}").format(
        version=current, build=build_identifier(), channel=build_label(build_channel(), _)
    )
    ctl = app_update.controller()
    subtitle = ft.Text(label, size=12, color=ft.Colors.ON_SURFACE_VARIANT)
    tile = ft.ListTile(leading=ft.Icon(ft.Icons.PHONE_ANDROID), title=ft.Text("Renar"), subtitle=subtitle)
    if ctl is None:
        return tile
    on_update_click = update_tap_handler(page, ctl, notify, _)

    def render(snap: app_update.Snapshot) -> None:
        if snap.notice is not None and snap.release is None and not is_downloading(snap):
            subtitle.value, tile.trailing = f"{label}\n{notice_text(snap.notice, _)}", None
            return
        if snap.release is None:
            subtitle.value, tile.trailing = label, None
            return
        latest = snap.release["version"]
        if is_downloading(snap):
            subtitle.value = downloading_text(snap, _)
            tile.trailing = ft.Container(loading_row(page), width=48)
        else:
            subtitle.value = ready_text(snap, _) or _("{current} · {latest} available").format(
                current=current, latest=latest
            )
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
