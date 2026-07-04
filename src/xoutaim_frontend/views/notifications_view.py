"""Notification center: new-episode alerts for tracked shows."""
import flet as ft

from api_client import ApiClient, ApiError


def notifications_view(page: ft.Page, api: ApiClient) -> ft.View:
    items_column = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)

    def notify(msg: str, error: bool = False):
        page.open(ft.SnackBar(ft.Text(msg), bgcolor=ft.Colors.RED_400 if error else None))

    def tile(n: dict) -> ft.Card:
        def on_click(e, n=n):
            if not n["read"]:
                try:
                    api.mark_notification_read(n["id"])
                except Exception:
                    pass
            if n.get("media_item_id"):
                page.session.set("title_ctx", {"item_id": n["media_item_id"],
                                               "back": "/notifications"})
                page.go("/title")
            else:
                load()

        def on_delete(e, n=n):
            try:
                api.delete_notification(n["id"])
            except ApiError as err:
                notify(err.detail, error=True)
                return
            load()

        return ft.Card(
            color=None if n["read"] else ft.Colors.PRIMARY_CONTAINER,
            content=ft.ListTile(
                leading=ft.Icon(
                    ft.Icons.TV,
                    color=ft.Colors.ON_SURFACE_VARIANT if n["read"] else ft.Colors.AMBER_400,
                ),
                title=ft.Text(
                    n["title"],
                    weight=ft.FontWeight.W_400 if n["read"] else ft.FontWeight.BOLD,
                ),
                subtitle=ft.Text(n["body"]),
                trailing=ft.IconButton(ft.Icons.CLOSE, icon_size=16, on_click=on_delete),
                on_click=on_click,
            ),
        )

    def load():
        try:
            notifs = api.notifications()
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
            items_column.controls = [ft.Text(err.detail, color=ft.Colors.RED_400)]
            page.update()
            return
        except Exception:
            items_column.controls = [ft.Text("Cannot reach server", color=ft.Colors.RED_400)]
            page.update()
            return
        items_column.controls = (
            [tile(n) for n in notifs]
            if notifs
            else [ft.Container(
                content=ft.Column(
                    [
                        ft.Icon(ft.Icons.NOTIFICATIONS_NONE, size=48,
                                color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text("No notifications yet.\nNew episodes of shows you track "
                                "will show up here.",
                                text_align=ft.TextAlign.CENTER,
                                color=ft.Colors.ON_SURFACE_VARIANT),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                padding=40, alignment=ft.alignment.center,
            )]
        )
        page.update()

    def mark_all(e):
        try:
            api.mark_all_notifications_read()
        except ApiError as err:
            notify(err.detail, error=True)
            return
        load()

    def check_now(e):
        try:
            created = api.check_notifications_now()
        except ApiError as err:
            notify(err.detail, error=True)
            return
        notify(f"Checked — {created} new notification(s)")
        load()

    view = ft.View(
        route="/notifications",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK,
                                  on_click=lambda e: page.go("/library")),
            title=ft.Text("Notifications"),
            actions=[
                ft.IconButton(ft.Icons.REFRESH, tooltip="Check for new episodes now",
                              on_click=check_now),
                ft.IconButton(ft.Icons.DONE_ALL, tooltip="Mark all read",
                              on_click=mark_all),
            ],
        ),
        controls=[items_column],
        padding=8,
    )
    items_column.controls = [ft.Row([ft.ProgressRing()],
                                    alignment=ft.MainAxisAlignment.CENTER)]
    page.run_thread(load)
    return view
