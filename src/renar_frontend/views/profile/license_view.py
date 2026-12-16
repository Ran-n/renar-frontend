#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 17:46:35.295445
Revised: 2026/12/11 18:38:31.296769

License view (Profile → About → License): the full text of the project's
LICENSE, scrollable. The text comes from the license stamp, bundled with the app.
"""

import logging

import flet as ft

from api_client import ApiClient
from branding.text_colors import text_error
from branding.themes import themed_view
from i18n import tr
from license_data import AppLicense
from licenses import load_app_license
from views.ui import back_button, loading_row

_log = logging.getLogger(__name__)

ROUTE = "/license"


def _load_into(page: ft.Page, column: ft.Column, _) -> None:
    """Runs on a worker thread: the LICENSE text is read off the UI loop, then replaces the loading row."""
    try:
        app: AppLicense = load_app_license()
    except (OSError, ValueError, KeyError, TypeError):
        _log.error("the app's license text can't be read", exc_info=True)
        column.controls = [ft.Text(_("Could not load the license text."), color=text_error())]
    else:
        column.controls = [
            ft.Text(app.text, size=13, selectable=True, color=ft.Colors.ON_SURFACE, style=ft.TextStyle(height=1.4))
        ]
    page.update()


def license_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, controls=[loading_row(page)])
    page.run_thread(_load_into, page, content, _)
    return themed_view(
        page,
        route=ROUTE,
        appbar=ft.AppBar(leading=back_button(page, "/profile"), title=ft.Text(_("License"))),
        controls=[content],
        padding=20,
    )
