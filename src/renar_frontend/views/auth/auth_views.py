#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.955760
Revised: 2026/12/23 13:04:38.016325

Login and registration views.
"""
# File-size reason: over 500 lines until its split, planned in BACKLOG.md B39, lands.

import asyncio
import logging
import time

import flet as ft
import flet_secure_storage as fss

from api_client import ApiClient, ApiError, LoginChallenge, build_channel, log_api_failure
from api_params import ProfileUpdate, Registration
from branding import animated_logo, drawing_logo, primary_button
from branding.account_theme import apply_account_theme
from branding.text_colors import text_error, text_primary
from branding.themes import themed_view
from i18n import LANGUAGES, apply_lang, flag_image, get_lang, set_title_names, title_names_of, tr
from release_channels import SOURCE_CHANNEL, server_address_allowed
from session_keys import TOKEN_KEY
from views.auth import login_challenge
from views.auth.confirm_code import normalized, sign_in_name, stamp_code_sent, typed_address
from views.auth.consent_field import ConsentField
from views.auth.current_account import outdate_answers, refresh_account
from views.auth.turnstile_field import TurnstileField
from views.auth.username_check import UsernameCheck
from views.ui import api_error_message, close_dialog, handle_401, make_notifier, set_field_error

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


def forget_password(page: ft.Page) -> None:
    """Leaving the sign-in or sign-up flow: the password is not kept for the next
    visit, the username and e-mail stay as typed (the draft prefills them)."""
    draft = getattr(page, "_auth_draft", None)
    if draft:
        draft.pop("password", None)


def back_to_login(page: ft.Page) -> None:
    """The way out of the sign-in or sign-up flow to the login screen."""
    forget_password(page)
    page.navigate("/login")


def _open_confirm_email(page: ft.Page, **draft: str) -> None:
    """Open the code screen without a session, so with the credentials:
    /auth/confirm-email is credential-based, not token-based (registering
    doesn't log in, and a blocked login gives no token)."""
    page._auth_draft = draft
    page.navigate("/confirm-email")


async def _remember_server(page: ft.Page, api: ApiClient, server_field: ft.TextField) -> bool:
    """Saves the address the client now uses; a failure shows on the address field."""
    try:
        await ft.SharedPreferences().set("renar.server", api.base_url)
    except Exception as err:
        server_field.error = api_error_message(err, tr(page))
        page.update()
        return False
    return True


def secret_tap_hint(remaining: int, server_visible: bool, _) -> str:
    """The countdown under the hidden server field: taps left to hide it, or to reveal it when it is hidden. The
    singular wording at exactly one tap left."""
    if server_visible:
        text = (
            _("{n} more tap to hide server settings") if remaining == 1 else _("{n} more taps to hide server settings")
        )
    else:
        text = (
            _("{n} more tap to reveal server settings")
            if remaining == 1
            else _("{n} more taps to reveal server settings")
        )
    return text.format(n=remaining)


# Size reason: over the limits until BACKLOG B39 splits it.
def _secret_server_field(page: ft.Page, api: ApiClient) -> tuple[ft.TextField, callable, callable]:  # noqa: PLR0915 until BACKLOG B39 splits it
    """Server-address field hidden behind a secret tap gesture, shared by
    login_view and register_view: tap the "Renar" name in quick succession
    to reveal/hide it (10 taps to open, 5 to close), instead of a plainly
    visible toggle button. Unlike Android's developer-options easter egg,
    there's no "you are now a developer" reveal message — just a quiet
    countdown hint for the last few taps.

    On web neither does anything: there the calls come from this server, so
    the field would let any visitor point it at any address it can reach.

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
        # only a source checkout may use plain http (release_channels.py)
        helper=(
            _("e.g. http://192.168.0.50:8000 from your phone")
            if build_channel() == SOURCE_CHANNEL
            else _("e.g. https://api.example.org")
        ),
    )

    def toggle_server(e):
        server_field.visible = not server_field.visible
        page.update()

    _secret_tap_state = {"count": 0, "last": 0.0}

    def name_tapped(e):
        if page.web:
            return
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
            msg = secret_tap_hint(remaining, server_field.visible, _)
            # short-lived — taps arrive faster than the default snackbar
            # duration, so a stale count would otherwise linger on screen
            notify(msg, duration_ms=700)

    async def apply_server() -> bool:
        """Points the client at the typed address; False (with the field's error
        shown) when this build may not use it: release builds talk https only."""
        url = (server_field.value or "").strip()
        if not url or url == api.base_url or page.web:
            return True
        if not server_address_allowed(url, build_channel()):
            _log.warning("refused a plain-http server address in a %s build", build_channel())
            server_field.error = _("Use an https:// address")
            page.update()
            return False
        server_field.error = None
        api.set_base_url(url)
        return await _remember_server(page, api, server_field)

    return server_field, name_tapped, apply_server


# Size reason: over the limits until BACKLOG B39 splits it.
def _language_selector(page: ft.Page) -> ft.Control:
    """Flag + name button that opens a language picker, for the pre-login
    screens. Picking a language here only switches the page's language —
    there's no account yet to sync it to. The chosen language is picked up
    by do_login/do_register once the account exists."""
    _ = tr(page)
    current = get_lang(page)

    async def choose(dialog: ft.AlertDialog, code: str):
        close_dialog(page, dialog)
        if code != current:
            await apply_lang(page, code)
            reload = getattr(page, "reload_views", None)
            if reload:
                reload()

    def lang_row(dialog: ft.AlertDialog, code: str, name: str) -> ft.Control:
        selected = code == current
        return ft.Container(
            content=ft.Row(
                [
                    flag_image(code, height=24),
                    ft.Text(
                        name,
                        size=15,
                        weight=ft.FontWeight.W_600 if selected else None,
                        color=text_primary() if selected else None,
                        expand=True,
                    ),
                    ft.Icon(ft.Icons.CHECK, size=18, color=ft.Colors.PRIMARY) if selected else ft.Container(),
                ],
                spacing=14,
            ),
            on_click=lambda e, c=code: page.run_task(choose, dialog, c),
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
                        on_click=lambda e: close_dialog(page, dialog),
                        icon_size=18,
                        style=ft.ButtonStyle(padding=0),
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
        )
        dialog.content = ft.Column(
            [lang_row(dialog, code, name) for code, name in LANGUAGES.items()],
            tight=True,
            width=300,
            spacing=2,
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
    outdate_answers(page)
    await fss.SecureStorage().set(TOKEN_KEY, api.token)
    user = await asyncio.to_thread(refresh_account, page, api)
    # whatever language was picked (or left default) on the pre-login screens
    # wins and becomes the account's language on any device, not just
    # whatever was last saved server-side
    selected_lang = get_lang(page)
    if selected_lang != user["language"]:
        try:
            await asyncio.to_thread(api.update_profile, ProfileUpdate(language=selected_lang))
        except Exception:
            log_api_failure(_log, "could not sync selected language to backend")
    await apply_lang(page, selected_lang, api.user_id)
    set_title_names(page, title_names_of(user))
    await apply_account_theme(page, user)
    page._auth_draft = {}
    if user.get("has_seen_welcome", False):
        page.navigate("/home" if user.get("home_on_launch", True) else "/library")
    else:
        page.navigate("/welcome")


async def _finish_sign_in(page: ft.Page, api: ApiClient, error_text: ft.Text) -> None:
    """The signed-in part of a login whose password was right. A failure here is not
    a refused password, so it shows what failed: the session's end, or the server
    (unreachable) or the device (it could not keep the token)."""
    try:
        await complete_login(page, api)
    except Exception as err:
        if not (isinstance(err, ApiError) and handle_401(page, api, err)):
            set_field_error(page, error_text, api_error_message(err, tr(page)))


def _ignore_while_busy(handler, busy_overlay: ft.Control):
    """A tap handler that does nothing while `busy_overlay` (shown by a form's set_busy) is up: the second tap of a
    double submit is refused, not sent as a second sign-in or registration."""

    async def guarded(e):
        if busy_overlay.visible:
            return
        await handler(e)

    return guarded


def _login_refusal(err: ApiError, _) -> str:
    """The line under the login form for a refused sign-in."""
    if err.status_code == 429:
        return _("Too many attempts — please wait a moment and try again")
    if err.status_code == 403:
        return _("Access blocked — contact support if this persists")
    return api_error_message(err, _)


# Size reason: over the limits until BACKLOG B39 splits it.
def login_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0914, PLR0915 until BACKLOG B39 splits it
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
    error_text = ft.Text(color=text_error(), visible=False)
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

    async def do_login(e):  # noqa: PLR0915 until BACKLOG B39 splits it
        error_text.visible = False
        if not username.value or not password.value:
            set_field_error(page, error_text, _("Fill in both fields"))
            return
        set_busy(True)
        try:
            if not await apply_server():
                return
            await asyncio.to_thread(api.login, sign_in_name(username.value), password.value)
        except LoginChallenge as challenge:  # the account's authenticator comes next
            page.navigate(login_challenge.remember(page, challenge))
        except ApiError as err:
            if err.detail == "email_not_confirmed":
                # the grace period expired — the account can't get a token
                # at all until it confirms. Its address is only known if it
                # is what was typed: one left over from the register form
                # can be another account's.
                typed = sign_in_name(username.value)
                _open_confirm_email(
                    page,
                    confirm_reason="login_blocked",
                    username=typed,
                    password=password.value,
                    email=typed if "@" in typed else "",
                )
            else:
                set_field_error(page, error_text, _login_refusal(err, _))
        except Exception as err:
            unreachable = _("Cannot reach server — is the backend running?")
            if server_field.visible:
                # debug mode already revealed (secret tap) — the user can see
                # and edit the server address, so the url is fair to show
                unreachable = _("Cannot reach {url} — check the server address").format(url=api.base_url)
            set_field_error(page, error_text, api_error_message(err, _, unreachable))
        else:
            await _finish_sign_in(page, api, error_text)
        finally:
            set_busy(False)

    login_button.on_click = password.on_submit = _ignore_while_busy(do_login, loading_overlay)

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
            ft.Text(_("Your films, shows & books in one place"), size=14),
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

    return themed_view(
        page,
        route="/login",
        controls=[
            ft.SafeArea(
                ft.Stack(
                    [
                        ft.Container(content=form, expand=True, alignment=ft.Alignment.CENTER),
                        ft.Container(content=_language_selector(page), top=12, right=12),
                    ],
                    expand=True,
                ),
                expand=True,
            ),
        ],
    )


# Size reason: over the limits until BACKLOG B39 splits it.
def register_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0914, PLR0915 until BACKLOG B39 splits it
    _ = tr(page)
    draft = getattr(page, "_auth_draft", {})
    name_check = UsernameCheck(page, _, api)

    def on_username_change(e):
        _save_draft(page, "username", e.control.value)
        name_check.on_change(e.control.value)

    username = ft.TextField(
        label=_("Username"),
        autofocus=True,
        width=320,
        value=draft.get("username", ""),
        on_change=on_username_change,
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
    error_text = ft.Text(color=text_error(), visible=False)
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

    # Size reason: over the limits until BACKLOG B39 splits it.
    async def do_register(e):  # noqa: PLR0915 until BACKLOG B39 splits it
        error_text.visible = False
        email.value = typed_address(email.value or "")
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
        set_busy(True)
        try:
            if not await apply_server():
                return
            await asyncio.to_thread(
                api.register,
                Registration(
                    username.value.strip(),
                    email.value,
                    password.value,
                    invite_code.value.strip() if invite_code.visible else None,
                    turnstile.token,
                    consent.accepted,
                ),
            )
            if reg_state["email_confirmation_enabled"]:
                # creating the account sent its code
                stamp_code_sent(page, email.value)
                _open_confirm_email(
                    page,
                    confirm_reason="register",
                    username=username.value.strip(),
                    password=password.value,
                    email=normalized(email.value),
                )
            else:
                # admin has the feature off (site_settings.email_confirmation_enabled)
                # — the account came back already confirmed, no code was
                # sent, so there's nothing to confirm; log straight in.
                await asyncio.to_thread(api.login, username.value.strip(), password.value)
                await complete_login(page, api)
        except Exception as err:
            unreachable = _("Cannot reach server — is the backend running?")
            set_field_error(page, error_text, api_error_message(err, _, unreachable))
            await turnstile.renew()
        finally:
            set_busy(False)

    register_button.on_click = _ignore_while_busy(do_register, loading_overlay)

    form = ft.Column(
        [
            drawing_logo(96, page=page),
            ft.GestureDetector(content=ft.Text("Renar", size=24, weight=ft.FontWeight.W_600), on_tap=name_tapped),
            ft.Text(_("Create account"), size=32, weight=ft.FontWeight.BOLD),
            ft.Container(height=20),
            username,
            name_check.control,
            email,
            password,
            invite_code,
            server_field,
            turnstile.control,
            consent.control,
            error_text,
            ft.Container(height=10),
            ft.Stack([register_button, loading_overlay]),
            ft.IconButton(ft.Icons.ARROW_BACK, tooltip=_("Back to login"), on_click=lambda e: back_to_login(page)),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    page.run_task(load_registration_status)
    if username.value:
        name_check.on_change(username.value)  # a restored draft is checked once

    return themed_view(
        page,
        route="/register",
        controls=[
            ft.SafeArea(
                ft.Stack(
                    [
                        ft.Container(content=form, expand=True, alignment=ft.Alignment.CENTER),
                        ft.Container(content=_language_selector(page), top=12, right=12),
                    ],
                    expand=True,
                ),
                expand=True,
            ),
        ],
    )
