#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/20 00:00:00.000000
Revised: 2026/08/20 13:17:31.819591

Legal view: third-party data attribution and links to our policies —
split out of about_view.py so the brand story isn't sharing a screen
with compliance boilerplate.
"""

import base64
import logging
from pathlib import Path

import flet as ft

from api_client import ApiClient
from i18n import tr
from views.ui import back_button

_log = logging.getLogger(__name__)

_ASSETS = Path(__file__).resolve().parent.parent.parent / "assets"


def _tmdb_logo_b64() -> str | None:
    try:
        return base64.b64encode((_ASSETS / "tmdb_logo.svg").read_bytes()).decode()
    except OSError:
        _log.warning("tmdb_logo.svg missing from assets", exc_info=True)
        return None


_TMDB_LOGO_B64 = _tmdb_logo_b64()


def legal_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)

    def card(title: str, subtitle: str, *controls: ft.Control) -> ft.Container:
        return ft.Container(
            content=ft.Column(
                [
                    ft.Column(
                        [
                            ft.Text(title.upper(), size=11, weight=ft.FontWeight.W_600, color=ft.Colors.PRIMARY),
                            ft.Text(subtitle, size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        spacing=2,
                    ),
                    *controls,
                ],
                spacing=14,
            ),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
            padding=18,
        )

    def body(text: str) -> ft.Text:
        return ft.Text(text, size=14, color=ft.Colors.ON_SURFACE, style=ft.TextStyle(height=1.45))

    def section_divider() -> ft.Divider:
        return ft.Divider(height=1, thickness=1, color=ft.Colors.OUTLINE_VARIANT)

    def legal_link(icon: str, label: str) -> ft.Row:
        # Greyed out (not a live link) until the policy pages have a hosted
        # URL to open — see docs/backlog.md's privacy-policy/ToS item. Wire
        # open_url(page, "https://renar.breren.com/...") here once that lands.
        return ft.Row(
            [
                ft.Icon(icon, size=18, color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Text(label, size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Text(_("— coming soon"), size=12, italic=True, color=ft.Colors.OUTLINE),
            ],
            spacing=8,
        )

    content = ft.Column(
        [
            card(
                _("Content data"),
                _("Where Renar's film & TV metadata comes from."),
                body(_("Renar uses The Movie Database (TMDB) to fetch posters, titles, and episode data.")),
                ft.Row(
                    [
                        *(
                            [ft.Image(src=_TMDB_LOGO_B64, width=28, height=28, fit=ft.BoxFit.CONTAIN)]
                            if _TMDB_LOGO_B64
                            else []
                        ),
                        # Required verbatim per TMDB's API Terms of Use — kept in
                        # English, untranslated, in the exact wording their terms
                        # specify.
                        ft.Text(
                            "This product uses the TMDB API but is not endorsed or certified by TMDB.",
                            size=14,
                            color=ft.Colors.ON_SURFACE,
                            style=ft.TextStyle(height=1.45),
                            expand=True,
                        ),
                    ],
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                body(_("TheTVDB is used as a fallback when TMDB has no match for a title.")),
            ),
            card(
                _("Policies"),
                _("Where to find our legal documents."),
                legal_link(ft.Icons.PRIVACY_TIP_OUTLINED, _("Privacy Policy")),
                section_divider(),
                legal_link(ft.Icons.GAVEL_OUTLINED, _("Terms of Service")),
            ),
        ],
        scroll=ft.ScrollMode.AUTO,
        scroll_interval=0,
        expand=True,
        spacing=16,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )

    return ft.View(
        route="/legal",
        appbar=ft.AppBar(leading=back_button(page, "/profile"), title=ft.Text(_("Legal"))),
        controls=[content],
        padding=20,
    )
