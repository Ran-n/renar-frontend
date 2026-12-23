#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 16:19:57.862402
Revised: 2026/12/23 18:53:44.370917

The full-screen card of a badge just earned. Closing it shows the next one, or
goes back to where the user was. The queue is badge_queue.py.
"""

from collections.abc import Callable

import flet as ft

import badges as words
from api_client import ApiClient
from badge_queue import CARD_ROUTE, CONTEXT_KEY, DETAIL_ROUTE, BadgeQueue
from branding.badge_art import badge_art
from branding.themes import themed_view
from i18n import tr
from views.ui import go_back, navigate_safe

_ART_SIZE = 168
_FALLBACK_ROUTE = "/home"
_BUTTON_HEIGHT = 48


def _celebration(badge: dict, _) -> list[ft.Control]:
    tier = words.tier_label(badge, _)
    about = badge["title"]["title"] if badge.get("title") else ""
    centred = ft.TextAlign.CENTER
    return [
        ft.Text(_("You earned a badge"), size=16, color=ft.Colors.ON_SURFACE_VARIANT, text_align=centred),
        ft.Container(
            badge_art(badge["code"], _ART_SIZE, words.tier_of(badge)), margin=ft.Margin.symmetric(vertical=16)
        ),
        ft.Text(words.name(badge, _), size=28, weight=ft.FontWeight.BOLD, text_align=centred),
        *([ft.Text(tier, size=16, weight=ft.FontWeight.W_600, text_align=centred)] if tier else []),
        *([ft.Text(about, size=16, text_align=centred)] if about else []),
        ft.Text(words.reason(badge, _), color=ft.Colors.ON_SURFACE_VARIANT, text_align=centred),
    ]


class _Card:
    """The screen's content, repainted in place for each badge of the queue."""

    def __init__(self, page: ft.Page, queue: BadgeQueue) -> None:
        self._page, self._queue, self._t = page, queue, tr(page)
        self.body = ft.Column(
            expand=True,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            scroll=ft.ScrollMode.AUTO,
            spacing=6,
        )
        self.view_button = ft.OutlinedButton(
            self._t("View badge"), height=_BUTTON_HEIGHT, on_click=lambda e: self._finish(self._view_badge)
        )
        self.close_button = ft.FilledButton(
            self._t("Close"), height=_BUTTON_HEIGHT, on_click=lambda e: self._finish(self._next)
        )
        self._paint()

    def _paint(self) -> None:
        badge = self._queue.current
        self.body.controls = _celebration(badge, self._t) if badge else []
        self.view_button.visible = badge is not None
        self._set_busy(value=False)

    def _set_busy(self, *, value: bool) -> None:
        self.view_button.disabled = self.close_button.disabled = value

    def _finish(self, then: Callable[[dict | None], None]) -> None:
        """Mark the badge seen, with the buttons grey meanwhile, and go on."""
        badge = self._queue.current
        self._set_busy(value=True)
        self._page.update()

        def work() -> None:
            self._queue.finish()
            if self._queue.on_card:  # else Back left it meanwhile: there is no screen to go on from
                then(badge)

        self._page.run_thread(work)

    def _next(self, _badge: dict | None) -> None:
        if self._queue.current is None:
            self._queue.leave()
            go_back(self._page, _FALLBACK_ROUTE)
            return
        self._paint()
        self._page.update()

    def _view_badge(self, badge: dict | None) -> None:
        """The badge screen takes this card's place, so Back goes to where the user was."""
        self._queue.leave()
        self._page.session.store.set(CONTEXT_KEY, {"tiers": [badge], "back": _FALLBACK_ROUTE})

        def replace_card() -> str:
            if len(self._page.views) > 1 and self._page.views[-1].route == CARD_ROUTE:
                self._page.views.pop()
            return DETAIL_ROUTE

        navigate_safe(self._page, replace_card)


def badge_card_view(page: ft.Page, api: ApiClient) -> ft.View:
    card = _Card(page, page.badge_queue)
    buttons = ft.Column(
        [card.view_button, card.close_button], spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH
    )
    return themed_view(
        page,
        route=CARD_ROUTE,
        controls=[
            ft.SafeArea(
                ft.Column([card.body, buttons], horizontal_alignment=ft.CrossAxisAlignment.STRETCH), expand=True
            )
        ],
        padding=24,
    )
