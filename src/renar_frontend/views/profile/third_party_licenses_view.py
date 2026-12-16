#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 17:46:35.707765
Revised: 2026/12/11 18:38:31.421089

Third-party licenses view (Profile → About → Third-party licenses): every package
the app bundles, in two groups (App code (Python), Engine and plugins (Flutter/Dart)),
each one a row that expands to the package's full notice. The Flutter group runs to
over a hundred packages, so the rows load in chunks through views/lazy_list.py.
"""

import logging

import flet as ft

from api_client import ApiClient
from branding.text_colors import text_error, text_primary
from branding.themes import themed_view
from i18n import tr
from license_data import Licenses, Notice
from licenses import load_licenses
from views.lazy_list import fill_chunked
from views.ui import back_button, loading_row

_log = logging.getLogger(__name__)

ROUTE = "/licenses"


def _rows(licenses: Licenses, _) -> list[dict]:
    """The rows in order: a group header, then that group's packages (the stamp already sorts each group by name)."""
    return [
        {"header": _("App code (Python)")},
        *({"notice": notice} for notice in licenses.python),
        {"header": _("Engine and plugins (Flutter/Dart)")},
        *({"notice": notice} for notice in licenses.flutter),
    ]


def _header_row(label: str) -> ft.Control:
    return ft.Container(
        content=ft.Text(label.upper(), size=11, weight=ft.FontWeight.W_600, color=text_primary()),
        padding=ft.Padding.only(left=16, top=18, bottom=6),
    )


def _notice_row(notice: Notice, _) -> ft.ExpansionTile:
    """One package: its name, then version and license name; expanding it shows the full notice."""
    return ft.ExpansionTile(
        title=ft.Text(notice.name),
        subtitle=ft.Text(f"{notice.version} · {notice.license or _('Unknown')}", size=12),
        controls=[
            ft.Container(
                content=ft.Text(notice.text, size=12, selectable=True, style=ft.TextStyle(height=1.4)),
                padding=ft.Padding.symmetric(horizontal=16, vertical=8),
                alignment=ft.Alignment.TOP_LEFT,
            )
        ],
    )


def _row(item: dict, _) -> ft.Control:
    if "header" in item:
        return _header_row(item["header"])
    return _notice_row(item["notice"], _)


def _load_into(page: ft.Page, column: ft.Column, _) -> None:
    """Runs on a worker thread: the stamp is read off the UI loop, then the rows fill the column in chunks."""
    try:
        licenses = load_licenses()
    except (OSError, ValueError, KeyError, TypeError):
        _log.error("the third-party license list can't be read", exc_info=True)
        column.controls = [ft.Text(_("Could not load the license text."), color=text_error())]
        page.update()
        return
    fill_chunked(page, column, _rows(licenses, _), lambda item: _row(item, _))


def third_party_licenses_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    column = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=0, controls=[loading_row(page)])
    page.run_thread(_load_into, page, column, _)
    return themed_view(
        page,
        route=ROUTE,
        appbar=ft.AppBar(leading=back_button(page, "/profile"), title=ft.Text(_("Third-party licenses"))),
        controls=[column],
        padding=ft.Padding.symmetric(horizontal=4),
    )
