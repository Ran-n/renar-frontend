#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/08 09:24:59.333627
Revised: 2026/07/08 09:24:59.333627

Small UI helpers shared across views: snackbars, loading placeholders,
and poster images with an icon fallback.
"""

from collections.abc import Callable

import flet as ft

from api_client import ApiClient


def make_notifier(page: ft.Page) -> Callable[..., None]:
    def notify(msg: str, error: bool = False) -> None:
        page.open(ft.SnackBar(ft.Text(msg), bgcolor=ft.Colors.ERROR if error else None))

    return notify


def set_field_error(page: ft.Page, error_text: ft.Text, msg: str) -> None:
    error_text.value = msg
    error_text.visible = True
    page.update()


def loading_row() -> ft.Row:
    return ft.Row([ft.ProgressRing()], alignment=ft.MainAxisAlignment.CENTER)


def poster_image(
    api: ApiClient,
    poster_url: str | None,
    fallback_icon: str,
    width: int | None = 44,
    height: int | None = 66,
    size: str | None = "w92",
    border_radius: int = 6,
    icon_size: int = 20,
    expand: bool = False,
) -> ft.Image | ft.Container:
    b64 = api.poster_b64(poster_url, size=size) if poster_url else None
    if b64:
        return ft.Image(
            src_base64=b64,
            width=width,
            height=height,
            fit=ft.ImageFit.COVER,
            border_radius=border_radius,
            expand=expand,
        )
    return ft.Container(
        width=width,
        height=height,
        border_radius=border_radius,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        content=ft.Icon(fallback_icon, size=icon_size),
        alignment=ft.alignment.center,
        expand=expand,
    )
