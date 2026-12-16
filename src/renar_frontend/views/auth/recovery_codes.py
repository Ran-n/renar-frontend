#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 02:41:52.835493
Revised: 2026/12/14 17:54:27.646752

The recovery codes of an authenticator, shown once right after they are made (when it
is turned on, and on "New recovery codes"): what they are for, the codes in a fixed
font, Copy, and "I saved them", which is the only way on. The server keeps only their
hashes, so this screen is the one chance to save them.
"""

import inspect
from collections.abc import Callable

import flet as ft

from i18n import tr
from views.ui import make_notifier


async def _way_on(on_saved: Callable, e) -> bool:
    """Runs the way on; False when it failed (the callback has shown why), so the button is given back."""
    result = on_saved(e)
    if inspect.isawaitable(result):
        result = await result
    return result is not False


def _code_grid(codes: list[str]) -> ft.Column:
    return ft.Column(
        [ft.Text(code, font_family="monospace", size=16, selectable=True) for code in codes],
        spacing=4,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )


def recovery_codes(page: ft.Page, codes: list[str], on_saved: Callable) -> ft.Column:
    _ = tr(page)
    notify = make_notifier(page)

    async def copy(e):
        await ft.Clipboard().set("\n".join(codes))
        notify(_("Copied to clipboard"))

    saved = ft.FilledButton(_("I saved them"))

    async def on_saved_tap(e):
        if saved.disabled:  # the only way on: a second tap would run on_saved again
            return
        saved.disabled = True
        page.update()
        done = False
        try:
            done = await _way_on(on_saved, e)
        finally:
            if not done:  # failed or raised: the codes stay on screen, and the button comes back
                saved.disabled = False
                page.update()

    saved.on_click = on_saved_tap
    return ft.Column(
        [
            ft.Text(_("Recovery codes"), size=20, weight=ft.FontWeight.W_600),
            ft.Text(
                _(
                    "Each of these codes signs you in once if you lose your authenticator. "
                    "Keep them somewhere safe: they are shown only now."
                ),
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Container(_code_grid(codes), padding=12, border_radius=10, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST),
            ft.TextButton(_("Copy"), icon=ft.Icons.CONTENT_COPY, on_click=copy),
            saved,
        ],
        width=320,
        spacing=12,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )
