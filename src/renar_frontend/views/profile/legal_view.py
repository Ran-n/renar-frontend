#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/20 00:00:00.000000
Revised: 2026/12/13 22:36:26.798230

Legal view: third-party data attribution and links to our policies —
split out of about_view.py so the brand story isn't sharing a screen
with compliance boilerplate.
"""

import base64
import logging
from functools import cache
from pathlib import Path

import flet as ft

from api_client import ApiClient
from branding.text_colors import text_primary
from branding.themes import themed_view
from i18n import get_lang, tr
from views.ui import back_button, open_url

_log = logging.getLogger(__name__)

_ASSETS = Path(__file__).resolve().parent.parent.parent / "assets"


@cache  # read once: the views are built on the UI loop
def _tmdb_logo_b64() -> str | None:
    try:
        return base64.b64encode((_ASSETS / "tmdb_logo.svg").read_bytes()).decode()
    except OSError:
        _log.warning("tmdb_logo.svg missing from assets", exc_info=True)
        return None


_TMDB_LOGO_B64 = _tmdb_logo_b64()

# Hosted on Cloudflare Pages (project `renar-site`) from landing/privacy/ and
# landing/terms/; the trailing slash skips Pages' 308 redirect.
PRIVACY_POLICY_URL = "https://renar.app/privacy/"
TERMS_OF_SERVICE_URL = "https://renar.app/terms/"
_SITE = "https://renar.app/"
# App languages the legal pages are translated into (landing/<lang>/privacy/
# and landing/<lang>/terms/); every other language opens the English pages.
_TRANSLATED_LEGAL_LANGUAGES = frozenset({"es"})


def legal_url(page: ft.Page, url: str) -> str:
    """``url`` (one of the two English page URLs above) in the app's
    language when the page is translated into it."""
    lang = get_lang(page)
    if lang not in _TRANSLATED_LEGAL_LANGUAGES:
        return url
    return _SITE + lang + "/" + url.removeprefix(_SITE)


# Size reason: over the limits until BACKLOG B37 splits it.
def legal_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)

    def card(title: str, subtitle: str, *controls: ft.Control) -> ft.Container:
        return ft.Container(
            content=ft.Column(
                [
                    ft.Column(
                        [
                            ft.Text(title.upper(), size=11, weight=ft.FontWeight.W_600, color=text_primary()),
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

    def legal_link(icon: str, label: str, url: str) -> ft.Control:
        """A row that opens a hosted legal page in the browser."""
        return ft.Container(
            content=ft.Row(
                [
                    ft.Icon(icon, size=18, color=ft.Colors.PRIMARY),
                    ft.Text(label, size=13, color=text_primary(), expand=True),
                    ft.Icon(ft.Icons.OPEN_IN_NEW, size=16, color=ft.Colors.ON_SURFACE_VARIANT),
                ],
                spacing=8,
            ),
            on_click=lambda _e: open_url(page, url),
            ink=True,
            border_radius=8,
            padding=ft.Padding.symmetric(vertical=6),
        )

    content = ft.Column(
        [
            card(
                _("Content data"),
                _("Where Renar's film, TV and book data comes from."),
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
                body(_("Books, their editions and covers come from Open Library, run by the Internet Archive.")),
                body(_("Which films and series are based on which books comes from Wikidata.")),
            ),
            card(
                _("Policies"),
                _("Where to find our legal documents."),
                legal_link(ft.Icons.PRIVACY_TIP_OUTLINED, _("Privacy Policy"), legal_url(page, PRIVACY_POLICY_URL)),
                section_divider(),
                legal_link(ft.Icons.GAVEL_OUTLINED, _("Terms of Service"), legal_url(page, TERMS_OF_SERVICE_URL)),
            ),
        ],
        scroll=ft.ScrollMode.AUTO,
        scroll_interval=0,
        expand=True,
        spacing=16,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )

    return themed_view(
        page,
        route="/legal",
        appbar=ft.AppBar(leading=back_button(page, "/profile"), title=ft.Text(_("Legal"))),
        controls=[content],
        padding=20,
    )
