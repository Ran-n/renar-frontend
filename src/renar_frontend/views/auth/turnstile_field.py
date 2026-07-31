#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/19 00:00:00.000000
Revised: 2026/07/21 09:51:29.043878

Cloudflare Turnstile widget for register_view(). Styled as one more outlined
field (same border/radius as the TextFields around it) wrapping a WebView
that shows Cloudflare's own checkbox/status text and required wordmark — we
don't redraw those, only the frame around them.

One code path for every platform flet_webview actually supports (Android,
iOS, macOS, Web): the WebView is pointed at a real widget page hosted on the
*backend* (api.turnstile_widget_url — see users/turnstile.py's module
docstring on the backend) and this file polls api.turnstile_token() until
the page's own callback has reported a resolved token. No WebView event
handlers are used at all, deliberately — flet_webview's on_console_message/
on_url_change/load_html are documented iOS/Android/macOS-only, so an
event-based bridge can't work identically on Web; a plain HTTP poll works
the same way everywhere and needs nothing WebView-specific.

Windows/Linux desktop builds skip the widget entirely: flet_webview has no
WebView support there at all (flet-dev/flet-webview#17).
"""

import asyncio
import logging

import flet as ft
from flet_webview import WebView

from api_client import log_api_failure

_log = logging.getLogger(__name__)

_POLL_INTERVAL_SECONDS = 0.7
_POLL_TIMEOUT_SECONDS = 5 * 60
_SUPPORTED_PLATFORMS = (ft.PagePlatform.ANDROID, ft.PagePlatform.IOS, ft.PagePlatform.MACOS)


class TurnstileField:
    """Drop into a form Column between the last text field and the submit
    button. Call `await configure()` once registration_status() has
    confirmed Turnstile is configured (same async-fetch timing as
    invite_only); the control stays invisible and `resolved` is True until
    then, so a screen that fails to load status doesn't strand the user
    behind a check that never rendered."""

    def __init__(self, page: ft.Page, _, api):
        self.page = page
        self._ = _
        self.api = api
        self.token: str | None = None
        self.resolved: bool = True  # nothing configured yet == nothing to block on
        self.on_resolve = None  # optional callback(bool)

        self._status_text = ft.Text(size=11, color=ft.Colors.ON_SURFACE_VARIANT)
        self._slot = ft.Container(height=68, alignment=ft.Alignment.CENTER)
        self.control = ft.Container(
            content=ft.Column(
                [self._slot, self._status_text],
                spacing=2,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                tight=True,
            ),
            border=ft.Border.all(1.4, ft.Colors.OUTLINE),
            border_radius=4,
            padding=ft.Padding(left=8, right=8, top=8, bottom=6),
            width=320,
            visible=False,
        )
        self._poll_generation = 0

    async def configure(self) -> None:
        _ = self._
        if self.page.platform not in _SUPPORTED_PLATFORMS and not self.page.web:
            # Windows/Linux desktop — see module docstring.
            _log.info("Turnstile widget skipped: no WebView support on this platform")
            return

        try:
            session = await asyncio.to_thread(self.api.create_turnstile_session)
        except Exception:
            log_api_failure(_log, "could not create turnstile session")
            return  # stays resolved=True — a signup blocked on a down endpoint is worse than an unchecked one

        theme = "light" if self.page.theme_mode == ft.ThemeMode.LIGHT else "dark"
        url = self.api.turnstile_widget_url(session["session_id"], theme)
        webview = WebView(url=url, height=68, width=300, bgcolor=ft.Colors.TRANSPARENT)
        self._slot.content = webview

        self.resolved = False
        self.token = None
        self._status_text.value = _("Verifying you're human…")
        self.control.visible = True
        self.page.update()

        self._poll_generation += 1
        self.page.run_task(self._poll_for_token, session["session_id"], self._poll_generation)

    async def _poll_for_token(self, session_id: str, generation: int) -> None:
        elapsed = 0.0
        while elapsed < _POLL_TIMEOUT_SECONDS:
            if generation != self._poll_generation:
                return  # widget was reconfigured (e.g. a language switch rebuilt the view)
            try:
                token = await asyncio.to_thread(self.api.turnstile_token, session_id)
            except Exception:
                log_api_failure(_log, "turnstile token poll failed")
                return
            if token:
                self._mark_resolved(token)
                return
            await asyncio.sleep(_POLL_INTERVAL_SECONDS)
            elapsed += _POLL_INTERVAL_SECONDS

    def _mark_resolved(self, token: str) -> None:
        _ = self._
        self.token = token
        self.resolved = True
        self._status_text.value = _("Verified — you're human")
        if self.on_resolve:
            self.on_resolve(True)
        try:
            page = self.page
        except RuntimeError:
            return  # unmounted mid-poll (e.g. view was navigated away from)
        page.update()
