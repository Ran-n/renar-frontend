#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/19 00:00:00.000000
Revised: 2026/12/13 22:25:39.436197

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

Windows/Linux desktop builds have no WebView at all (flet_webview has no
desktop support — flet-dev/flet-webview#17), so they can't embed the widget
inline like mobile/web do. They get the same widget page opened in the
system's default browser instead (webbrowser.open) — the token poll below
doesn't care where the page is displayed, so this reuses the exact same
polling loop, just with a "open in browser" control in place of the WebView.
"""

import asyncio
import logging
import webbrowser

import flet as ft
from flet_webview import JavaScriptMode, WebView

from api_client import log_api_failure
from api_params import TurnstileMode

_log = logging.getLogger(__name__)

# 1.6s: still feels responsive for a human clicking a checkbox, but roughly
# halves request volume vs. the original 0.7s — each poll is now a real DB
# round-trip (turnstile_widget_sessions), not an in-memory dict lookup, so
# the interval matters more than it used to over a full 5-minute wait.
_POLL_INTERVAL_SECONDS = 1.6
_POLL_TIMEOUT_SECONDS = 5 * 60
_INLINE_WEBVIEW_PLATFORMS = (ft.PagePlatform.ANDROID, ft.PagePlatform.IOS, ft.PagePlatform.MACOS)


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
        # the screen the widget belongs to: its token poll stops once the user leaves it
        self._route = page.route
        self.token: str | None = None
        self.resolved: bool = True  # nothing configured yet == nothing to block on
        self.on_resolve = None  # optional callback(bool)

        self._status_text = ft.Text(size=11, color=ft.Colors.ON_SURFACE_VARIANT)
        # A Row with MainAxisAlignment.CENTER, not a Container with
        # alignment=CENTER: a Container centers its child via intrinsic-size
        # + alignment box math, which nested inside Column/Container layers
        # like this one is, has been visibly unreliable here. A Row's
        # centering is pure flex math (this control simply *is* a flex
        # container whose one "child slot" is centered within it) — far
        # fewer places for a renderer-specific layout quirk to hide.
        # width=304: self.control's 320 minus its 8px left/right padding.
        self._slot = ft.Row(width=304, height=68, alignment=ft.MainAxisAlignment.CENTER)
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

    async def configure(self) -> None:  # noqa: PLR0915 until BACKLOG B39 splits it
        _ = self._
        inline = self.page.platform in _INLINE_WEBVIEW_PLATFORMS or self.page.web

        try:
            session = await asyncio.to_thread(self.api.create_turnstile_session)
        except Exception:
            log_api_failure(_log, "could not create turnstile session")
            if self.control.visible:
                self._show_retry(_("Cannot reach server"))
            # never shown: stays resolved=True — a signup blocked on a down
            # endpoint is worse than an unchecked one
            return

        theme = "light" if self.page.theme_mode == ft.ThemeMode.LIGHT else "dark"
        webview: WebView | None = None
        self._status_text.visible = True  # undo a prior _mark_resolved() hiding it, in case this is a retry

        if inline:
            # Fixed height: WebView needs an explicit pixel size to lay out
            # its iframe correctly, unlike the button/success-row controls
            # below which should hug their own (much shorter) content.
            self._slot.height = 68
            url = self.api.turnstile_widget_url(session["session_id"], theme)
            webview = WebView(url=url, height=68, width=300, bgcolor=ft.Colors.TRANSPARENT)
            self._slot.controls = [webview]
            self._status_text.value = _("Verifying you're human…")
        else:
            # Desktop — see module docstring. No inline WebView, so the
            # widget page opens in the system browser instead; the token
            # poll below is identical either way. mode=TurnstileMode.STANDALONE tells the
            # page to try window.close() on success — best-effort, since
            # it's a real tab now, not an inline embed the user never has to
            # think about closing.
            self._slot.height = 56  # a bit shorter than the WebView's 68px, not fully hugged-tight either
            url = self.api.turnstile_widget_url(session["session_id"], theme, mode=TurnstileMode.STANDALONE)
            self._slot.controls = [
                ft.OutlinedButton(
                    _("Open verification"),
                    icon=ft.Icons.OPEN_IN_NEW,
                    on_click=lambda e: webbrowser.open(url),
                )
            ]
            self._status_text.value = _("Complete verification in the browser tab that just opened")
            webbrowser.open(url)

        self.resolved = False
        self.token = None
        self.control.visible = True
        self.page.update()

        if webview is not None and not await self._enable_javascript(webview):
            return  # the failure is shown with a Try again

        self._poll_generation += 1
        self.page.run_task(self._poll_for_token, session["session_id"], self._poll_generation)

    async def _enable_javascript(self, webview: WebView) -> bool:
        """webview_flutter's Android/iOS/macOS backend leaves JavaScript disabled unless
        told otherwise (flutter's own default) — flet_webview never sets it, so without
        this the Turnstile widget page loads (plain GET, no JS needed for that) but its
        <script src=".../api.js"> never runs: the checkbox never renders and the
        "Verifying..." placeholder text is all that's ever seen, silently, forever. The
        web build's WebView maps to a real browser iframe (webview_web.dart) which
        doesn't even implement this method — JS is already on there, so this call is
        Android/iOS/macOS-only. A failure is logged and shown with a Try again, since no
        token can come from a widget that cannot run."""
        if self.page.platform not in _INLINE_WEBVIEW_PLATFORMS:
            return True
        try:
            await webview.set_javascript_mode(JavaScriptMode.UNRESTRICTED)
        except Exception:
            _log.warning("turnstile: could not turn JavaScript on in the verification view", exc_info=True)
            self._show_retry(self._("Something went wrong"))
            return False
        return True

    async def renew(self) -> None:
        """Start over with a new check, after a sign-up that failed: Cloudflare
        accepts each token once, so the one just sent is spent whatever the
        answer was. Does nothing when the check isn't in use."""
        if self.control.visible:
            await self.configure()

    def _show_retry(self, reason: str) -> None:
        """No token is coming anymore: say so and offer a new check."""
        _ = self._
        self.token = None
        self.resolved = False
        self._slot.controls = [
            ft.OutlinedButton(
                _("Try again"),
                icon=ft.Icons.REFRESH,
                on_click=lambda e: self.page.run_task(self.configure),
            )
        ]
        self._status_text.value = reason
        self._status_text.visible = True
        self.page.update()

    async def _poll_for_token(self, session_id: str, generation: int) -> None:
        elapsed = 0.0
        while elapsed < _POLL_TIMEOUT_SECONDS:
            if generation != self._poll_generation:
                return  # widget was reconfigured (e.g. a language switch rebuilt the view)
            if self.page.route != self._route:
                return  # the user left the screen: nobody is waiting for the token
            try:
                token = await asyncio.to_thread(self.api.turnstile_token, session_id)
            except Exception:
                # one lost request must not end the check: the next poll
                # can still find the token the user already earned
                log_api_failure(_log, "turnstile token poll failed")
                token = None
            if token:
                self._mark_resolved(token)
                return
            await asyncio.sleep(_POLL_INTERVAL_SECONDS)
            elapsed += _POLL_INTERVAL_SECONDS
        if generation == self._poll_generation:
            self._show_retry(self._("The verification took too long"))

    def _mark_resolved(self, token: str) -> None:
        _ = self._
        self.token = token
        self.resolved = True
        if self._slot.controls and isinstance(self._slot.controls[0], WebView):
            self._status_text.value = _("Verified — you're human")
        else:
            # Desktop: the widget lived in a separate browser tab we no
            # longer control (closed or not) — show our own success state,
            # a solid-badge checkmark echoing Cloudflare's own success icon,
            # in place of the now-stale "Open verification" button instead
            # of leaving it sitting there after the fact. These become
            # _slot's own children directly (it's a Row now — see __init__)
            # instead of one more nested Row, so MainAxisAlignment.CENTER
            # centers them without an extra layer of alignment math.
            _icon_size = 20
            self._slot.controls = [
                # top padding=2: the badge and "Success!" land on the same
                # mathematical vertical center by default, but tuned by eye
                # against the actual native-Windows render (not derived from
                # font metrics, and not just my own web-renderer
                # reproduction — the two don't match pixel-for-pixel).
                # Previously 6, which read as sitting too low against the
                # text's own middle.
                ft.Container(
                    content=ft.Container(
                        # white on #16a34a is 3.3:1 (the 3:1 icon rule); #22c55e was 2.3:1
                        content=ft.Icon(ft.Icons.CHECK, color="#ffffff", size=13),
                        width=_icon_size,
                        height=_icon_size,
                        bgcolor="#16a34a",
                        border_radius=_icon_size / 2,
                        alignment=ft.Alignment.CENTER,
                    ),
                    padding=ft.Padding(top=2, bottom=0, left=0, right=0),
                ),
                ft.Text(_("Success!"), size=14, weight=ft.FontWeight.W_600),
                # Invisible spacer matching the badge's own width exactly —
                # not a group-centered Row (which centers icon+text *as a
                # unit*, so the text itself lands off-center by half the
                # badge's width). Balancing the badge with an equal-width gap
                # on the other side makes the *text* the true middle
                # element, landing it dead-center regardless of its own
                # length — robust across every locale's translation of
                # "Success!", not just the English string measured by eye.
                ft.Container(width=_icon_size),
            ]
            self._slot.spacing = 10
            self._status_text.value = ""
            # visible=False, not just an empty string: an empty ft.Text
            # still reserves its own line height below _slot (Column isn't
            # told to collapse it), leaving dead space under the success
            # row that reads as the checkmark+text sitting "too high" in
            # the overall box even though _slot itself centers them fine
            # within its own 56px.
            self._status_text.visible = False
        if self.on_resolve:
            self.on_resolve(True)
        self.page.update()
