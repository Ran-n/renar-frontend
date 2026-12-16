#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:32.356981
Revised: 2026/12/13 22:45:15.887518

Horizontally scrolling row of person cards (photo + name + role).

Shared by the title page's cast/crew section and the episode page's guest
star section, so the layout only exists in one place.
"""

import flet as ft

from api_client import ApiClient
from image_disk_cache import cached_path, warm

CARD_HEIGHT = 132


def build_people_row(people: list[dict], api: ApiClient) -> ft.Container:
    cards = [_person_card(p, api) for p in people if p.get("name")]
    return ft.Container(
        content=ft.Row(cards, spacing=10, scroll=ft.ScrollMode.AUTO),
        height=CARD_HEIGHT,
    )


def _person_card(p: dict, api: ApiClient) -> ft.Column:
    name = p["name"]
    columns = [_photo(api, p, name), ft.Text(name, size=11, max_lines=2, text_align=ft.TextAlign.CENTER)]
    if p.get("character"):
        columns.append(
            ft.Text(
                p["character"],
                size=10,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        )
    return ft.Column(
        columns,
        width=80,
        spacing=3,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )


def _photo(api: ApiClient, p: dict, name: str) -> ft.Control:
    src = _photo_src(api, p.get("profile_url"))
    if src:
        return ft.Container(
            content=ft.Image(src=src, width=64, height=64, fit=ft.BoxFit.COVER),
            width=64,
            height=64,
            border_radius=32,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        )
    return ft.CircleAvatar(content=ft.Text(name[:1]), radius=32)


def _photo_src(api: ApiClient, profile_url: str | None) -> str | None:
    """Same disk-cache-first pattern as views/ui.py's poster_image() — a cast/crew row re-renders every time its
    title/episode page is opened, so an uncached photo re-fetched over the network on every visit was the one
    poster-like image in the app that never got the persistent-cache treatment."""
    src = api.poster_src(profile_url)
    if not src:
        return None
    local = cached_path(src)
    if local is not None:
        return str(local)
    warm(src)
    return src
