#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.955760
Revised: 2026/07/08 18:07:34.939671

Login and registration views.
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError
from branding import logo, primary_button
from i18n import apply_lang, get_lang, tr
from views.ui import set_field_error

_log = logging.getLogger(__name__)


def login_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    username = ft.TextField(label=_("Username or email"), autofocus=True, width=320)
    password = ft.TextField(
        label=_("Password"),
        password=True,
        can_reveal_password=True,
        width=320,
        on_submit=lambda e: do_login(e),
    )
    error_text = ft.Text(color=ft.Colors.ERROR, visible=False)
    server_field = ft.TextField(
        label=_("Server"),
        value=api.base_url,
        width=320,
        dense=True,
        prefix_icon=ft.Icons.DNS,
        visible=False,
        helper_text=_("e.g. http://192.168.0.50:8000 from your phone"),
    )

    def toggle_server(e):
        server_field.visible = not server_field.visible
        page.update()

    def apply_server():
        url = (server_field.value or "").strip()
        if url and url != api.base_url:
            api.set_base_url(url)
            page.client_storage.set("xoutaim.server", api.base_url)

    def do_login(e):
        error_text.visible = False
        if not username.value or not password.value:
            set_field_error(page, error_text, _("Fill in both fields"))
            return
        apply_server()
        try:
            api.login(username.value.strip(), password.value)
            page.client_storage.set("xoutaim.token", api.token)
            user = api.me()
            # server is the source of truth for language — it follows the
            # account across devices, unlike client_storage
            apply_lang(page, user["language"], api.user_id)
            page.go("/library")
        except ApiError as err:
            set_field_error(page, error_text, err.detail)
        except Exception:
            server_field.visible = True
            set_field_error(
                page, error_text, _("Cannot reach {url} — check the server address").format(url=api.base_url)
            )

    return ft.View(
        route="/login",
        vertical_alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            logo(96),
            ft.Text("Xoutaim", size=40, weight=ft.FontWeight.BOLD),
            ft.Text(_("Your films, shows & videos in one place"), size=14),
            ft.Container(height=20),
            username,
            password,
            server_field,
            error_text,
            ft.Container(height=10),
            primary_button(ft.Icons.LOGIN, _("Log in"), on_click=do_login),
            ft.Row(
                [
                    ft.IconButton(
                        ft.Icons.PERSON_ADD, tooltip=_("No account? Register"), on_click=lambda e: page.go("/register")
                    ),
                    ft.IconButton(
                        ft.Icons.SETTINGS_ETHERNET, icon_size=18, tooltip=_("Server address"), on_click=toggle_server
                    ),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
            ),
        ],
    )


def register_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    username = ft.TextField(label=_("Username"), autofocus=True, width=320)
    email = ft.TextField(label=_("Email"), width=320)
    password = ft.TextField(
        label=_("Password (min 8 chars)"),
        password=True,
        can_reveal_password=True,
        width=320,
    )
    error_text = ft.Text(color=ft.Colors.ERROR, visible=False)

    def do_register(e):
        error_text.visible = False
        if not username.value or not email.value or not password.value:
            set_field_error(page, error_text, _("Fill in all fields"))
            return
        try:
            api.register(username.value.strip(), email.value.strip(), password.value)
            api.login(username.value.strip(), password.value)
            page.client_storage.set("xoutaim.token", api.token)
            api.me()
            # brand-new account defaults to English server-side — push whatever
            # language the visitor had picked on the login/register screens so
            # it's there from the first login on any other device too
            current_lang = get_lang(page)
            try:
                api.update_profile(language=current_lang)
            except Exception:
                _log.warning("could not sync initial language to backend", exc_info=True)
            apply_lang(page, current_lang, api.user_id)
            page.go("/library")
        except ApiError as err:
            set_field_error(page, error_text, err.detail)
        except Exception:
            set_field_error(page, error_text, _("Cannot reach server — is the backend running?"))

    return ft.View(
        route="/register",
        vertical_alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            logo(72),
            ft.Text(_("Create account"), size=32, weight=ft.FontWeight.BOLD),
            ft.Container(height=20),
            username,
            email,
            password,
            error_text,
            ft.Container(height=10),
            primary_button(ft.Icons.APP_REGISTRATION, _("Register"), on_click=do_register),
            ft.IconButton(ft.Icons.ARROW_BACK, tooltip=_("Back to login"), on_click=lambda e: page.go("/login")),
        ],
    )
