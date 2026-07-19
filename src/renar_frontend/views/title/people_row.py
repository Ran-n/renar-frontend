#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:32.356981
Revised: 2026/07/18 17:21:02.310831

Horizontally scrolling row of person cards (photo + name + role).

Shared by the title page's cast/crew section and the episode page's guest
star section, so the layout only exists in one place.
"""

import flet as ft

from api_client import ApiClient

CARD_HEIGHT = 132


def build_people_row(people: list[dict], api: ApiClient) -> ft.Container:
    cards = []
    for p in people:
        src = api.poster_src(p.get("profile_url"))
        photo = (
            ft.Container(
                content=ft.Image(src=src, width=64, height=64, fit=ft.BoxFit.COVER),
                width=64,
                height=64,
                border_radius=32,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            )
            if src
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
