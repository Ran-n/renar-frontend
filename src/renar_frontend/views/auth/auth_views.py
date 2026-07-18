#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.955760
Revised: 2026/07/18 00:26:57.597995

Login and registration views.
"""

import asyncio
import logging
import time

import flet as ft

from api_client import ApiClient, ApiError
from branding import logo, primary_button
from i18n import LANGUAGES, apply_lang, flag_image, get_lang, set_show_original_titles, tr
from views.ui import make_notifier, set_field_error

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
            title=ft.Text(_("Language")),
            content=ft.Column(
                [lang_row(code, name) for code, name in LANGUAGES.items()],
                tight=True,
                width=300,
                spacing=2,
            ),
            actions=[ft.IconButton(ft.Icons.CLOSE, tooltip=_("Close"), on_click=lambda e: page.pop_dialog())],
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

    # secret gesture: tap the logo in quick succession to reveal/hide the
    # server-address field, instead of a plainly visible toggle button.
    # 10 taps to open, 5 to close again. Unlike Android's developer-options
    # easter egg, there's no "you are now a developer" reveal message — just
    # a quiet countdown hint for the last few taps.
    notify = make_notifier(page)
    _secret_tap_state = {"count": 0, "last": 0.0}

    def logo_tapped(e):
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

    login_button = primary_button(ft.Icons.LOGIN, _("Log in"), on_click=None)
    loading_ring = ft.ProgressRing(width=24, height=24, stroke_width=3, color=ft.Colors.ON_PRIMARY)
    loading_overlay = ft.Container(loading_ring, alignment=ft.Alignment.CENTER, width=320, height=48, visible=False)

    def set_busy(busy: bool):
        username.disabled = busy
        password.disabled = busy
        login_button.disabled = busy
        login_button.icon_color = ft.Colors.TRANSPARENT if busy else None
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
            await ft.SharedPreferences().set("renar.token", api.token)
            user = await asyncio.to_thread(api.me)
            # whatever language was picked (or left default) on this screen
            # wins and becomes the account's language on any device, not just
            # whatever was last saved server-side
            selected_lang = get_lang(page)
            if selected_lang != user["language"]:
                try:
                    await asyncio.to_thread(api.update_profile, language=selected_lang)
                except Exception:
                    _log.warning("could not sync selected language to backend", exc_info=True)
            await apply_lang(page, selected_lang, api.user_id)
            set_show_original_titles(page, bool(user.get("show_original_titles", False)))
            page._auth_draft = {}
            if user.get("has_seen_welcome", False):
                page.navigate("/home" if user.get("home_on_launch", True) else "/library")
            else:
                page.navigate("/welcome")
        except ApiError as err:
            set_field_error(page, error_text, err.detail)
        except Exception:
            _log.warning("login request failed", exc_info=True)
            server_field.visible = True
            set_field_error(
                page, error_text, _("Cannot reach {url} — check the server address").format(url=api.base_url)
            )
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
            _log.warning("could not load registration status", exc_info=True)
            return  # keep the link visible — a stale "closed" would just error on click
        if not status.get("registration_open", True):
            register_link.visible = False
            page.update()

    page.run_task(load_registration_visibility)

    form = ft.Column(
        [
            ft.GestureDetector(content=logo(96, page=page), on_tap=logo_tapped),
            ft.Text("Renar", size=40, weight=ft.FontWeight.BOLD),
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
    register_button = primary_button(ft.Icons.APP_REGISTRATION, _("Register"), on_click=None)
    loading_ring = ft.ProgressRing(width=24, height=24, stroke_width=3, color=ft.Colors.ON_PRIMARY)
    loading_overlay = ft.Container(loading_ring, alignment=ft.Alignment.CENTER, width=320, height=48, visible=False)

    def set_busy(busy: bool):
        username.disabled = busy
        email.disabled = busy
        password.disabled = busy
        invite_code.disabled = busy
        register_button.disabled = busy
        register_button.icon_color = ft.Colors.TRANSPARENT if busy else None
        loading_overlay.visible = busy
        page.update()

    async def load_registration_status():
        try:
            status = await asyncio.to_thread(api.registration_status)
        except Exception:
            _log.warning("could not load registration status", exc_info=True)
            return  # keep the plain form — a stale invite_only=False is the safer default
        if not status.get("registration_open", True):
            set_field_error(page, error_text, _("Registration is currently closed"))
            username.disabled = True
            email.disabled = True
            password.disabled = True
            register_button.disabled = True
            register_button.opacity = 0.5
            page.update()
            return
        if status.get("invite_only", False):
            invite_code.visible = True
            page.update()

    async def do_register(e):
        error_text.visible = False
        required = [username.value, email.value, password.value]
        if invite_code.visible:
            required.append(invite_code.value)
        if not all(required):
            set_field_error(page, error_text, _("Fill in all fields"))
            return
        set_busy(True)
        try:
            await asyncio.to_thread(
                api.register,
                username.value.strip(),
                email.value.strip(),
                password.value,
                invite_code.value.strip() if invite_code.visible else None,
            )
            await asyncio.to_thread(api.login, username.value.strip(), password.value)
            await ft.SharedPreferences().set("renar.token", api.token)
            await asyncio.to_thread(api.me)  # side-effect: populates api.user_id
            # brand-new account defaults to English server-side — push whatever
            # language was picked with the selector on this screen so it's
            # there from the first login on any other device too
            selected_lang = get_lang(page)
            try:
                await asyncio.to_thread(api.update_profile, language=selected_lang)
            except Exception:
                _log.warning("could not sync selected language to backend", exc_info=True)
            await apply_lang(page, selected_lang, api.user_id)
            set_show_original_titles(page, False)  # brand-new account — server default
            page._auth_draft = {}
            page.navigate("/welcome")
        except ApiError as err:
            set_field_error(page, error_text, err.detail)
        except Exception:
            _log.warning("register request failed", exc_info=True)
            set_field_error(page, error_text, _("Cannot reach server — is the backend running?"))
        finally:
            set_busy(False)

    register_button.on_click = do_register

    form = ft.Column(
        [
            logo(72, page=page),
            ft.Text(_("Create account"), size=32, weight=ft.FontWeight.BOLD),
            ft.Container(height=20),
            username,
            email,
            password,
            invite_code,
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
