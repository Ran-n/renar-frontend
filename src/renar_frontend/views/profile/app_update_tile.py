#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/09 21:52:54.420211
Revised: 2026/11/22 01:52:34.155139

Profile → About "App version" tile: shows the running version, and on a
sideloaded Android build with a newer release published, "0.22.0 · 0.23.0
available" plus an Update button that downloads, verifies and installs it
(see app_update.py for the logic, views/update_actions.py for the tap; this
module only renders its state).
"""

import flet as ft

import app_update
from api_client import frontend_version
from views.ui import loading_row
from views.update_actions import downloading_text, is_downloading, run_install, update_tap_handler

__all__ = ["app_version_tile", "run_install"]


def app_version_tile(page: ft.Page, view_ref: dict, notify, _) -> ft.ListTile:
    """`view_ref["view"]` is filled in by the caller once its View exists, so
    the progress listener can drop itself when that View is left."""
    current = frontend_version()
    ctl = app_update.controller()
    subtitle = ft.Text(current, size=12, color=ft.Colors.ON_SURFACE_VARIANT)
    tile = ft.ListTile(leading=ft.Icon(ft.Icons.PHONE_ANDROID), title=ft.Text(_("App version")), subtitle=subtitle)
    if ctl is None:
        return tile
    on_update_click = update_tap_handler(page, ctl, notify, _)

    def render(snap: app_update.Snapshot) -> None:
        if snap.release is None:
            subtitle.value, tile.trailing = current, None
            return
        latest = snap.release["version"]
        if is_downloading(snap):
            subtitle.value = downloading_text(snap, _)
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
