"""Public profile of another user: info, follow button, their library."""
import flet as ft

from api_client import ApiClient, ApiError

STATUS_LABELS = {
    "want_to_watch": "Want to watch",
    "watching": "Watching",
    "completed": "Completed",
    "dropped": "Dropped",
}

TYPE_ICONS = {
    "film": ft.Icons.MOVIE,
    "tv_show": ft.Icons.TV,
    "youtube": ft.Icons.PLAY_CIRCLE,
}


def user_profile_view(page: ft.Page, api: ApiClient) -> ft.View:
    user_id = page.session.get("profile_user_id")
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=12)

    def notify(msg: str, error: bool = False):
        page.open(ft.SnackBar(ft.Text(msg), bgcolor=ft.Colors.RED_400 if error else None))

    def item_card(item: dict) -> ft.Card:
        subtitle = [STATUS_LABELS.get(item["status"], item["status"])]
        if item.get("year"):
            subtitle.append(str(item["year"]))
        if item["media_type"] == "tv_show" and item.get("episodes_watched"):
            total = f"/{item['total_episodes']}" if item.get("total_episodes") else ""
            subtitle.append(f"{item['episodes_watched']}{total} eps")
        if item.get("rating"):
            subtitle.append(f"★ {item['rating']}/10")
        leading = (
            ft.Image(src=api.poster_src(item["poster_url"]), width=40, height=60,
                     fit=ft.ImageFit.COVER, border_radius=4,
                     error_content=ft.Icon(ft.Icons.BROKEN_IMAGE))
            if item.get("poster_url")
            else ft.Icon(TYPE_ICONS.get(item["media_type"], ft.Icons.APPS))
        )
        return ft.Card(
            content=ft.ListTile(
                leading=leading,
                title=ft.Text(item["title"], weight=ft.FontWeight.W_500),
                subtitle=ft.Text(" · ".join(subtitle)),
            )
        )

    def load():
        try:
            user = api.get_user(user_id)
            items = api.user_media(user_id)
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
            content.controls = [ft.Text(err.detail, color=ft.Colors.RED_400)]
            page.update()
            return
        except Exception:
            content.controls = [ft.Text("Cannot reach server", color=ft.Colors.RED_400)]
            page.update()
            return

        follow_btn = ft.FilledButton(
            "Unfollow" if user["is_following"] else "Follow",
            icon=ft.Icons.PERSON_REMOVE if user["is_following"] else ft.Icons.PERSON_ADD,
            visible=not user["is_me"],
        )

        def toggle_follow(e):
            try:
                if user["is_following"]:
                    api.unfollow(user_id)
                else:
                    api.follow(user_id)
            except ApiError as err:
                notify(err.detail, error=True)
                return
            load()

        follow_btn.on_click = toggle_follow

        header = ft.Column(
            [
                ft.CircleAvatar(
                    content=ft.Text(user["username"][:1].upper(), size=30), radius=40
                ),
                ft.Text(user["username"], size=24, weight=ft.FontWeight.BOLD),
                ft.Text(
                    f"{user['followers']} followers · {user['following']} following · "
                    f"{user['items']} saved",
                    size=13, color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                follow_btn,
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
        )
        content.controls = [
            ft.Container(content=header, alignment=ft.alignment.center, padding=10),
            ft.Text("Library", size=16, weight=ft.FontWeight.W_600),
            *(
                [item_card(it) for it in items]
                if items
                else [ft.Text("Nothing saved yet", color=ft.Colors.ON_SURFACE_VARIANT)]
            ),
        ]
        page.update()

    view = ft.View(
        route="/user",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK,
                                  on_click=lambda e: page.go("/social")),
            title=ft.Text("Profile"),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [ft.Row([ft.ProgressRing()],
                               alignment=ft.MainAxisAlignment.CENTER)]
    page.run_thread(load)
    return view
