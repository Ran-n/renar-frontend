#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.955760
Revised: 2026/11/22 01:52:34.059012

Login and registration views.
"""

import asyncio
import logging
import time

import flet as ft
import flet_secure_storage as fss

from api_client import ApiClient, ApiError, log_api_failure
from branding import animated_logo, drawing_logo, primary_button
from i18n import LANGUAGES, apply_lang, flag_image, get_lang, set_show_original_titles, tr
from views.auth.consent_field import ConsentField
from views.auth.turnstile_field import TurnstileField
from views.ui import make_notifier, set_email_confirm_pending, set_field_error

_log = logging.getLogger(__name__)

_SECRET_TAP_OPEN = 10  # taps to reveal the hidden server field
_SECRET_TAP_CLOSE = 5  # taps to hide it again, once revealed
_SECRET_TAP_HINT_AT = 5  # start the "N more taps" countdown this close to the target
_SECRET_TAP_WINDOW = 1.5  # seconds between taps to keep counting


def _save_draft(page: ft.Page, key: str, value: str) -> None:
    # a language switch on this screen rebuilds the whole view (to
    # retranslate its labels); stash typed values so they survive that
    draft = getattr(page, "_auth_draft", None)
    if draft is None:
        draft = {}
        page._auth_draft = draft
    draft[key] = value


def _set_confirm_reason(page: ft.Page, reason: str) -> None:
    # confirm_email_view reads this to tell an account-just-created user
    # apart from one whose login grace period already expired — the two
    # need different framing (see confirm_email_view.py's ACCOUNT_STATE_TEXT).
    _save_draft(page, "confirm_reason", reason)


def _secret_server_field(page: ft.Page, api: ApiClient) -> tuple[ft.TextField, callable, callable]:
    """Server-address field hidden behind a secret tap gesture, shared by
    login_view and register_view: tap the "Renar" name in quick succession
    to reveal/hide it (10 taps to open, 5 to close), instead of a plainly
    visible toggle button. Unlike Android's developer-options easter egg,
    there's no "you are now a developer" reveal message — just a quiet
    countdown hint for the last few taps.

    Returns (server_field, name_tapped, apply_server) for the caller to wire
    into its own layout/gesture detector/submit flow.
    """
    _ = tr(page)
    notify = make_notifier(page)
    server_field = ft.TextField(
        label=_("Server"),
        value=api.base_url,
        width=320,
        dense=True,
        prefix_icon=ft.Icons.DNS,
        visible=False,
        helper=_("e.g. http://192.168.0.50:8000 from your phone"),
    )

    def toggle_server(e):
        server_field.visible = not server_field.visible
        page.update()

    _secret_tap_state = {"count": 0, "last": 0.0}

    def name_tapped(e):
        now = time.monotonic()
        if now - _secret_tap_state["last"] > _SECRET_TAP_WINDOW:
            _secret_tap_state["count"] = 0
        _secret_tap_state["last"] = now
        _secret_tap_state["count"] += 1

        target = _SECRET_TAP_CLOSE if server_field.visible else _SECRET_TAP_OPEN
        remaining = target - _secret_tap_state["count"]
        if remaining <= 0:
            _secret_tap_state["count"] = 0
            toggle_server(e)
        elif remaining <= _SECRET_TAP_HINT_AT:
            msg = (
                _("{n} more taps to hide server settings").format(n=remaining)
                if server_field.visible
                else _("{n} more taps to reveal server settings").format(n=remaining)
            )
            # short-lived — taps arrive faster than the default snackbar
            # duration, so a stale count would otherwise linger on screen
            notify(msg, duration_ms=700)

    async def apply_server():
        url = (server_field.value or "").strip()
        if url and url != api.base_url:
            api.set_base_url(url)
            await ft.SharedPreferences().set("renar.server", api.base_url)

    return server_field, name_tapped, apply_server


def _language_selector(page: ft.Page) -> ft.Control:
    """Flag + name button that opens a language picker, for the pre-login
    screens. Picking a language here only switches the page's language —
    there's no account yet to sync it to. The chosen language is picked up
    by do_login/do_register once the account exists."""
    _ = tr(page)
    current = get_lang(page)

    async def choose(code: str):
        page.pop_dialog()
        if code != current:
            await apply_lang(page, code)
            reload = getattr(page, "reload_views", None)
            if reload:
                reload()

    def lang_row(code: str, name: str) -> ft.Control:
        selected = code == current
        return ft.Container(
            content=ft.Row(
                [
                    flag_image(code, height=24),
                    ft.Text(
                        name,
                        size=15,
                        weight=ft.FontWeight.W_600 if selected else None,
                        color=ft.Colors.PRIMARY if selected else None,
                        expand=True,
                    ),
                    ft.Icon(ft.Icons.CHECK, size=18, color=ft.Colors.PRIMARY) if selected else ft.Container(),
                ],
                spacing=14,
            ),
            on_click=lambda e, c=code: page.run_task(choose, c),
            ink=True,
            border_radius=8,
            padding=ft.Padding(left=8, right=8, top=10, bottom=10),
        )

    def open_dialog(e):
        dialog = ft.AlertDialog(
            title=ft.Row(
                [
                    ft.Text(_("Language"), expand=True),
                    ft.IconButton(
                        ft.Icons.CLOSE,
                        tooltip=_("Close"),
                        on_click=lambda e: page.pop_dialog(),
                        icon_size=18,
                        style=ft.ButtonStyle(padding=0),
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            content=ft.Column(
                [lang_row(code, name) for code, name in LANGUAGES.items()],
                tight=True,
                width=300,
                spacing=2,
            ),
        )
        page.show_dialog(dialog)

    return ft.TextButton(
        content=ft.Row(
            [flag_image(current, height=18), ft.Text(LANGUAGES[current], size=13)],
            spacing=6,
            tight=True,
        ),
        on_click=open_dialog,
    )


async def complete_login(page: ft.Page, api: ApiClient) -> None:
    """After api.token is already set (by api.login): persist it, fetch
    /me, sync language/prefs, clear the auth draft, and navigate to the
    right first screen. Shared by do_login and confirm_email_view's
    post-confirm login (see views/auth/confirm_email_view.py) — both reach
    this the same way, an authenticated token in hand with nowhere to go
    yet."""
    await fss.SecureStorage().set("renar.token", api.token)
    user = await asyncio.to_thread(api.me)
    # whatever language was picked (or left default) on the pre-login screens
    # wins and becomes the account's language on any device, not just
    # whatever was last saved server-side
    selected_lang = get_lang(page)
    if selected_lang != user["language"]:
        try:
            await asyncio.to_thread(api.update_profile, language=selected_lang)
        except Exception:
            log_api_failure(_log, "could not sync selected language to backend")
    await apply_lang(page, selected_lang, api.user_id)
    set_show_original_titles(page, bool(user.get("show_original_titles", False)))
    if not user.get("email_confirmed", True):
        # still inside the login grace period (routers/auth.py's login would
        # have 403'd otherwise) — a soft nudge, not a block. The action
        # re-navigates through /confirm-email, which needs the draft's
        # username/password — grab _ and clear the draft after, not before.
        username_for_confirm = getattr(page, "_auth_draft", {}).get("username", "")
        password_for_confirm = getattr(page, "_auth_draft", {}).get("password", "")
        # confirm_email_view stamps this on its own draft whenever it sends a
        # code, so a code sent on an earlier visit stays valid across this
        # function's own draft reset below — e.g. session mode's back button
        # is complete_login itself, so "send code, go back" re-enters here
        # and would otherwise wipe the stamp before the user gets a chance to
        # click the banner back to /confirm-email.
        code_sent_at_for_confirm = getattr(page, "_auth_draft", {}).get("code_sent_at")

        email_for_confirm = user.get("email", "")

        def _go_confirm(e):
            page._auth_draft = {
                "username": username_for_confirm,
                "password": password_for_confirm,
                "email": email_for_confirm,
                "confirm_reason": "login_reminder",
                "code_sent_at": code_sent_at_for_confirm,
                "grace_days_remaining": user.get("grace_days_remaining"),
            }
            page.navigate("/confirm-email")

        set_email_confirm_pending(page, _go_confirm)
    page._auth_draft = {}
    if user.get("has_seen_welcome", False):
        page.navigate("/home" if user.get("home_on_launch", True) else "/library")
    else:
        page.navigate("/welcome")


def login_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    draft = getattr(page, "_auth_draft", {})
    username = ft.TextField(
        label=_("Username or email"),
        autofocus=True,
        width=320,
        value=draft.get("username", ""),
        on_change=lambda e: _save_draft(page, "username", e.control.value),
    )
    password = ft.TextField(
        label=_("Password"),
        password=True,
        can_reveal_password=True,
        width=320,
        value=draft.get("password", ""),
        on_change=lambda e: _save_draft(page, "password", e.control.value),
    )
    error_text = ft.Text(color=ft.Colors.ERROR, visible=False)
    server_field, name_tapped, apply_server = _secret_server_field(page, api)

    login_button = primary_button(ft.Icons.LOGIN, _("Log in"), on_click=None)
    loading_ring = animated_logo(24, page=page)
    loading_overlay = ft.Container(loading_ring, alignment=ft.Alignment.CENTER, width=320, height=48, visible=False)

    def set_busy(busy: bool):
        username.disabled = busy
        password.disabled = busy
        login_button.disabled = busy
        login_button.icon_color = ft.Colors.TRANSPARENT if busy else None
        login_button.opacity = 0.5 if busy else 1
        loading_overlay.visible = busy
        page.update()

    async def do_login(e):
        error_text.visible = False
        if not username.value or not password.value:
            set_field_error(page, error_text, _("Fill in both fields"))
            return
        await apply_server()
        set_busy(True)
        try:
            await asyncio.to_thread(api.login, username.value.strip(), password.value)
            await complete_login(page, api)
        except ApiError as err:
            if err.detail == "email_not_confirmed":
                # the grace period expired — the account can't get a token
                # at all until it confirms; the draft still has username/
                # password, which confirm_email_view reads (and needs, since
                # /auth/confirm-email is credential- not token-based).
                _set_confirm_reason(page, "login_blocked")
                page.navigate("/confirm-email")
            elif err.status_code == 429:
                set_field_error(page, error_text, _("Too many attempts — please wait a moment and try again"))
            elif err.status_code == 403:
                set_field_error(page, error_text, _("Access blocked — contact support if this persists"))
            else:
                set_field_error(page, error_text, err.detail)
        except Exception:
            log_api_failure(_log, "login request failed")
            if server_field.visible:
                # debug mode already revealed (secret tap) — the user can see
                # and edit the server address, so the url is fair to show
                set_field_error(
                    page, error_text, _("Cannot reach {url} — check the server address").format(url=api.base_url)
                )
            else:
                set_field_error(page, error_text, _("Cannot reach server — is the backend running?"))
        finally:
            set_busy(False)

    login_button.on_click = do_login
    password.on_submit = do_login

    register_link = ft.IconButton(
        ft.Icons.PERSON_ADD,
        tooltip=_("No account? Register"),
        on_click=lambda e: page.navigate("/register"),
    )

    async def load_registration_visibility():
        try:
            status = await asyncio.to_thread(api.registration_status)
        except Exception:
            log_api_failure(_log, "could not load registration status")
            return  # keep the link visible — a stale "closed" would just error on click
        if not status.get("registration_open", True):
            register_link.visible = False
            page.update()

    page.run_task(load_registration_visibility)

    form = ft.Column(
        [
            drawing_logo(96, page=page),
            ft.GestureDetector(content=ft.Text("Renar", size=40, weight=ft.FontWeight.BOLD), on_tap=name_tapped),
            ft.Text(_("Your films & TV shows in one place"), size=14),
            ft.Container(height=20),
            username,
            password,
            server_field,
            error_text,
            ft.Container(height=10),
            ft.Stack([login_button, loading_overlay]),
            register_link,
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    return ft.View(
        route="/login",
        controls=[
            ft.Stack(
                [
                    ft.Container(content=form, expand=True, alignment=ft.Alignment.CENTER),
                    ft.Container(content=_language_selector(page), top=12, right=12),
                ],
                expand=True,
            ),
        ],
    )


def register_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    draft = getattr(page, "_auth_draft", {})
    username = ft.TextField(
        label=_("Username"),
        autofocus=True,
        width=320,
        value=draft.get("username", ""),
        on_change=lambda e: _save_draft(page, "username", e.control.value),
    )
    email = ft.TextField(
        label=_("Email"),
        width=320,
        value=draft.get("email", ""),
        on_change=lambda e: _save_draft(page, "email", e.control.value),
    )
    password = ft.TextField(
        label=_("Password (min 8 chars)"),
        password=True,
        can_reveal_password=True,
        width=320,
        value=draft.get("password", ""),
        on_change=lambda e: _save_draft(page, "password", e.control.value),
    )
    invite_code = ft.TextField(
        label=_("Invite code"),
        width=320,
        visible=False,  # shown once registration-status confirms invite_only is on
        value=draft.get("invite_code", ""),
        on_change=lambda e: _save_draft(page, "invite_code", e.control.value),
    )
    error_text = ft.Text(color=ft.Colors.ERROR, visible=False)
    server_field, name_tapped, apply_server = _secret_server_field(page, api)

    turnstile = TurnstileField(page, _, api)
    register_button = primary_button(ft.Icons.APP_REGISTRATION, _("Register"), on_click=None)
    loading_ring = animated_logo(24, page=page)
    loading_overlay = ft.Container(loading_ring, alignment=ft.Alignment.CENTER, width=320, height=48, visible=False)
    # Register stays disabled and dimmed while registration is closed or the
    # consent box is unticked.
    gate = {"closed": False}

    def refresh_register_button():
        blocked = gate["closed"] or not consent.accepted
        register_button.disabled = blocked
        register_button.opacity = 0.5 if blocked else 1

    def on_consent_change():
        refresh_register_button()
        if consent.accepted:
            error_text.visible = False
        page.update()

    consent = ConsentField(page, _, on_consent_change)
    refresh_register_button()

    def set_busy(busy: bool):
        username.disabled = busy
        email.disabled = busy
        password.disabled = busy
        invite_code.disabled = busy
        consent.set_disabled(busy)
        register_button.icon_color = ft.Colors.TRANSPARENT if busy else None
        if busy:
            register_button.disabled = True
            register_button.opacity = 0.5
        else:
            refresh_register_button()
        loading_overlay.visible = busy
        page.update()

    # True (require confirmation) is the safe default if the status fetch
    # below fails: do_register still routes through /confirm-email, and an
    # account that turns out to be auto-confirmed just sees a harmless "no
    # confirmation pending" there with a working "back to login" escape —
    # the reverse default (skip the screen) would silently strand a user who
    # actually needs to confirm.
    reg_state = {"email_confirmation_enabled": True}

    async def load_registration_status():
        try:
            status = await asyncio.to_thread(api.registration_status)
        except Exception:
            log_api_failure(_log, "could not load registration status")
            return  # keep the plain form — a stale invite_only=False is the safer default
        reg_state["email_confirmation_enabled"] = status.get("email_confirmation_enabled", True)
        if not status.get("registration_open", True):
            set_field_error(page, error_text, _("Registration is currently closed"))
            username.disabled = True
            email.disabled = True
            password.disabled = True
            consent.set_disabled(True)
            gate["closed"] = True
            refresh_register_button()
            page.update()
            return
        if status.get("invite_only", False):
            invite_code.visible = True
            page.update()
        if status.get("turnstile_site_key"):
            await turnstile.configure()

    async def do_register(e):
        error_text.visible = False
        required = [username.value, email.value, password.value]
        if invite_code.visible:
            required.append(invite_code.value)
        if not all(required):
            set_field_error(page, error_text, _("Fill in all fields"))
            return
        if not turnstile.resolved:
            set_field_error(page, error_text, _("Verification not complete — try again"))
            return
        if not consent.accepted:
            set_field_error(page, error_text, _("Tick the box to accept the Terms and confirm your age"))
            return
        await apply_server()
        set_busy(True)
        try:
            await asyncio.to_thread(
                api.register,
                username.value.strip(),
                email.value.strip(),
                password.value,
                invite_code.value.strip() if invite_code.visible else None,
                turnstile.token,
                consent.accepted,
            )
            if reg_state["email_confirmation_enabled"]:
                # username/email/password are already in page._auth_draft
                # (each field's on_change saves it) — confirm_email_view
                # reads them from there, since /auth/confirm-email is
                # credential-based, not token-based (there's no token yet:
                # register doesn't log in).
                _set_confirm_reason(page, "register")
                page.navigate("/confirm-email")
            else:
                # admin has the feature off (site_settings.email_confirmation_enabled)
                # — the account came back already confirmed, no code was
                # sent, so there's nothing to confirm; log straight in.
                await asyncio.to_thread(api.login, username.value.strip(), password.value)
                await complete_login(page, api)
        except ApiError as err:
            set_field_error(page, error_text, err.detail)
        except Exception:
            log_api_failure(_log, "register request failed")
            set_field_error(page, error_text, _("Cannot reach server — is the backend running?"))
        finally:
            set_busy(False)

    register_button.on_click = do_register

    form = ft.Column(
        [
            drawing_logo(96, page=page),
            ft.GestureDetector(content=ft.Text("Renar", size=24, weight=ft.FontWeight.W_600), on_tap=name_tapped),
            ft.Text(_("Create account"), size=32, weight=ft.FontWeight.BOLD),
            ft.Container(height=20),
            username,
            email,
            password,
            invite_code,
            server_field,
            turnstile.control,
            consent.control,
            error_text,
            ft.Container(height=10),
            ft.Stack([register_button, loading_overlay]),
            ft.IconButton(ft.Icons.ARROW_BACK, tooltip=_("Back to login"), on_click=lambda e: page.navigate("/login")),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    page.run_task(load_registration_status)

    return ft.View(
        route="/register",
        controls=[
            ft.Stack(
                [
                    ft.Container(content=form, expand=True, alignment=ft.Alignment.CENTER),
                    ft.Container(content=_language_selector(page), top=12, right=12),
                ],
                expand=True,
            ),
        ],
    )
