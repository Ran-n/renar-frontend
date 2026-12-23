#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 16:12:02.017823
Revised: 2026/12/23 16:26:57.727361

One badge up close: its drawing, why it was earned, and the day of each tier.
The shelf (badge_shelf.py) hands it over; nothing is loaded here.
"""

import flet as ft

import badges as words
from api_client import ApiClient
from branding.badge_art import badge_art
from branding.themes import themed_view
from i18n import tr
from media_labels import format_moment_day
from views.profile.badge_shelf import CONTEXT_KEY, DETAIL_ROUTE
from views.ui import back_button

_ART_SIZE = 128
_TIER_ART_SIZE = 36
_FALLBACK_ROUTE = "/profile"


def _tier_row(badge: dict, _) -> ft.ListTile:
    """One earned tier: what it took and the day it was reached."""
    earned = _("Earned {date}").format(date=format_moment_day(badge["earned_at"], _))
    return ft.ListTile(
        leading=badge_art(badge["code"], _TIER_ART_SIZE, words.tier_of(badge)),
        title=ft.Text(words.tier_label(badge, _) or words.reason(badge, _) or words.name(badge, _)),
        subtitle=ft.Text(earned, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
    )


def _details(tiers: list[dict], _) -> list[ft.Control]:
    best = tiers[0]
    title = [ft.Text(best["title"]["title"], size=16, text_align=ft.TextAlign.CENTER)] if best.get("title") else []
    return [
        badge_art(best["code"], _ART_SIZE, words.tier_of(best)),
        ft.Text(words.name(best, _), size=24, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER),
        *title,
        ft.Text(words.reason(best, _), color=ft.Colors.ON_SURFACE_VARIANT, text_align=ft.TextAlign.CENTER),
        ft.Container(
            content=ft.Column([_tier_row(badge, _) for badge in tiers], spacing=0),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
            margin=ft.Margin(top=12),
        ),
    ]


def badge_detail_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    context = page.session.store.get(CONTEXT_KEY) or {}
    tiers = context.get("tiers")
    # opened by its address, without a badge to show
    body = _details(tiers, _) if tiers else [ft.Text(_("No badges yet"), color=ft.Colors.ON_SURFACE_VARIANT)]
    return themed_view(
        page,
        route=DETAIL_ROUTE,
        appbar=ft.AppBar(leading=back_button(page, context.get("back") or _FALLBACK_ROUTE), title=ft.Text(_("Badge"))),
        controls=[
            ft.Column(
                body,
                scroll=ft.ScrollMode.AUTO,
                expand=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=8,
            )
        ],
        padding=16,
    )
