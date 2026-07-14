#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:32.356981
Revised: 2026/07/07 13:25:32.356981

Horizontally scrolling row of person cards (photo + name + role).

Shared by the title page's cast/crew section and the episode page's guest
star section, so the layout only exists in one place.
"""

import flet as ft

from api_client import ApiClient

CARD_HEIGHT = 132


def build_people_row(people: list[dict], api: ApiClient) -> ft.Container:
    # no size hint: TMDB profile images only exist in w45/w185/h632 buckets,
    # which _tmdb_resize (poster sizes) cannot express; the backend stores
    # profiles at w185, so the fetch is already small
    api.prefetch_posters([p.get("profile_url") for p in people])
    cards = []
    for p in people:
        b64 = api.poster_b64(p.get("profile_url"))
        photo = (
            ft.Container(
                content=ft.Image(src=b64, width=64, height=64, fit=ft.BoxFit.COVER),
                width=64,
                height=64,
                border_radius=32,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            )
            if b64
            else ft.CircleAvatar(content=ft.Text(p["name"][:1]), radius=32)
        )
        columns = [
            photo,
            ft.Text(p["name"], size=11, max_lines=2, text_align=ft.TextAlign.CENTER),
        ]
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
        cards.append(
            ft.Column(
                columns,
                width=80,
                spacing=3,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )
    return ft.Container(
        content=ft.Row(cards, spacing=10, scroll=ft.ScrollMode.AUTO),
        height=CARD_HEIGHT,
    )
