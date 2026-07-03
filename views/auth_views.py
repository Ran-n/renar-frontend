"""Login and registration views."""
import flet as ft

from api_client import ApiClient, ApiError


def login_view(page: ft.Page, api: ApiClient) -> ft.View:
    username = ft.TextField(label="Username or email", autofocus=True, width=320)
    password = ft.TextField(
        label="Password", password=True, can_reveal_password=True, width=320,
        on_submit=lambda e: do_login(e),
    )
    error_text = ft.Text(color=ft.Colors.RED_400, visible=False)

    def do_login(e):
        error_text.visible = False
        if not username.value or not password.value:
            error_text.value = "Fill in both fields"
            error_text.visible = True
            page.update()
            return
        try:
            api.login(username.value.strip(), password.value)
            page.client_storage.set("xoutaim.token", api.token)
            page.go("/library")
        except ApiError as err:
            error_text.value = err.detail
            error_text.visible = True
            page.update()
        except Exception:
            error_text.value = "Cannot reach server — is the backend running?"
            error_text.visible = True
            page.update()

    return ft.View(
        route="/login",
        vertical_alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Image(src="/icon.png", width=96, height=96),
            ft.Text("Xoutaim", size=40, weight=ft.FontWeight.BOLD),
            ft.Text("Your films, shows & videos in one place", size=14),
            ft.Container(height=20),
            username,
            password,
            error_text,
            ft.Container(height=10),
            ft.FilledButton("Log in", width=320, on_click=do_login),
            ft.TextButton("No account? Register", on_click=lambda e: page.go("/register")),
        ],
    )


def register_view(page: ft.Page, api: ApiClient) -> ft.View:
    username = ft.TextField(label="Username", autofocus=True, width=320)
    email = ft.TextField(label="Email", width=320)
    password = ft.TextField(
        label="Password (min 8 chars)", password=True, can_reveal_password=True, width=320,
    )
    error_text = ft.Text(color=ft.Colors.RED_400, visible=False)

    def do_register(e):
        error_text.visible = False
        if not username.value or not email.value or not password.value:
            error_text.value = "Fill in all fields"
            error_text.visible = True
            page.update()
            return
        try:
            api.register(username.value.strip(), email.value.strip(), password.value)
            api.login(username.value.strip(), password.value)
            page.client_storage.set("xoutaim.token", api.token)
            page.go("/library")
        except ApiError as err:
            error_text.value = err.detail
            error_text.visible = True
            page.update()
        except Exception:
            error_text.value = "Cannot reach server — is the backend running?"
            error_text.visible = True
            page.update()

    return ft.View(
        route="/register",
        vertical_alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Image(src="/icon.png", width=72, height=72),
            ft.Text("Create account", size=32, weight=ft.FontWeight.BOLD),
            ft.Container(height=20),
            username,
            email,
            password,
            error_text,
            ft.Container(height=10),
            ft.FilledButton("Register", width=320, on_click=do_register),
            ft.TextButton("Back to login", on_click=lambda e: page.go("/login")),
        ],
    )
