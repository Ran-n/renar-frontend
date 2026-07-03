"""Social view: activity feed of followed users, user search, following list."""
import flet as ft

from api_client import ApiClient, ApiError
from views.nav import build_navbar

STATUS_VERBS = {
    "want_to_watch": "wants to watch",
    "watching": "is watching",
    "completed": "finished",
    "dropped": "dropped",
}


def social_view(page: ft.Page, api: ApiClient) -> ft.View:
    feed_column = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)
    search_results = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO, expand=True)
    following_column = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO, expand=True)
    search_field = ft.TextField(
        label="Find people", prefix_icon=ft.Icons.SEARCH, expand=True,
        on_submit=lambda e: do_search(),
    )

    def notify(msg: str, error: bool = False):
        page.open(ft.SnackBar(ft.Text(msg), bgcolor=ft.Colors.RED_400 if error else None))

    def handle_401(err: ApiError) -> bool:
        if err.status_code == 401:
            api.logout()
            page.go("/login")
            return True
        return False

    # ---------- feed ----------

    def feed_tile(entry: dict) -> ft.Card:
        verb = STATUS_VERBS.get(entry["status"], entry["status"])
        detail_parts = []
        if entry["media_type"] == "tv_show" and entry.get("episodes_watched"):
            total = f"/{entry['total_episodes']}" if entry.get("total_episodes") else ""
            detail_parts.append(f"{entry['episodes_watched']}{total} eps")
        if entry.get("rating"):
            detail_parts.append(f"★ {entry['rating']}/10")
        leading = (
            ft.Image(src=api.poster_src(entry["poster_url"]), width=40, height=60,
                     fit=ft.ImageFit.COVER, border_radius=4,
                     error_content=ft.Icon(ft.Icons.BROKEN_IMAGE))
            if entry.get("poster_url") else ft.Icon(ft.Icons.MOVIE)
        )
        def open_user(e, uid=entry["user_id"]):
            page.session.set("profile_user_id", uid)
            page.go("/user")

        return ft.Card(
            content=ft.ListTile(
                leading=leading,
                title=ft.Text(f"{entry['username']} {verb} {entry['title']}",
                              size=14, weight=ft.FontWeight.W_500),
                subtitle=ft.Text(" · ".join(detail_parts) or entry["updated_at"][:10]),
                on_click=open_user,
            )
        )

    def load_feed():
        try:
            entries = api.feed()
        except ApiError as err:
            if handle_401(err):
                return
            feed_column.controls = [ft.Text(err.detail, color=ft.Colors.RED_400)]
            page.update()
            return
        except Exception:
            feed_column.controls = [ft.Text("Cannot reach server", color=ft.Colors.RED_400)]
            page.update()
            return
        feed_column.controls = (
            [feed_tile(e) for e in entries]
            if entries
            else [ft.Container(
                content=ft.Text("Your feed is empty — follow people in Find!",
                                color=ft.Colors.ON_SURFACE_VARIANT),
                padding=30, alignment=ft.alignment.center,
            )]
        )
        page.update()

    # ---------- find / follow ----------

    def user_tile(u: dict, on_done) -> ft.ListTile:
        def toggle(e):
            try:
                if u["is_following"]:
                    api.unfollow(u["id"])
                else:
                    api.follow(u["id"])
            except ApiError as err:
                if not handle_401(err):
                    notify(err.detail, error=True)
                return
            on_done()

        button = ft.OutlinedButton(
            "Unfollow" if u["is_following"] else "Follow", on_click=toggle
        )

        def open_user(e, uid=u["id"]):
            page.session.set("profile_user_id", uid)
            page.go("/user")

        return ft.ListTile(
            leading=ft.CircleAvatar(content=ft.Text(u["username"][:1].upper())),
            title=ft.Text(u["username"]),
            subtitle=ft.Text(
                f"{u['items']} saved · {u['followers']} followers"
            ),
            trailing=button,
            on_click=open_user,
        )

    def do_search():
        q = (search_field.value or "").strip()
        if not q:
            return
        try:
            users = api.search_users(q)
        except ApiError as err:
            if not handle_401(err):
                notify(err.detail, error=True)
            return
        except Exception:
            notify("Cannot reach server", error=True)
            return
        search_results.controls = (
            [user_tile(u, do_search) for u in users]
            if users else [ft.Text("No users found")]
        )
        page.update()

    def load_following():
        try:
            me = api.me()
            users = api.following(me["id"])
        except ApiError as err:
            if handle_401(err):
                return
            following_column.controls = [ft.Text(err.detail, color=ft.Colors.RED_400)]
            page.update()
            return
        except Exception:
            following_column.controls = [ft.Text("Cannot reach server")]
            page.update()
            return
        following_column.controls = (
            [user_tile(u, load_following) for u in users]
            if users else [ft.Text("You are not following anyone yet",
                                   color=ft.Colors.ON_SURFACE_VARIANT)]
        )
        page.update()

    # ---------- layout ----------

    feed_tab = ft.Column([feed_column], expand=True)
    find_tab = ft.Column(
        [ft.Row([search_field,
                 ft.IconButton(ft.Icons.SEARCH, on_click=lambda e: do_search())]),
         search_results],
        expand=True,
    )
    following_tab = ft.Column([following_column], expand=True)

    def on_tab_change(e: ft.ControlEvent):
        idx = e.control.selected_index
        content.content = [feed_tab, find_tab, following_tab][idx]
        if idx == 0:
            page.run_thread(load_feed)
        elif idx == 2:
            page.run_thread(load_following)
        page.update()

    content = ft.Container(content=feed_tab, expand=True)
    tabs = ft.Tabs(
        selected_index=0,
        on_change=on_tab_change,
        tabs=[
            ft.Tab(text="Feed", icon=ft.Icons.DYNAMIC_FEED),
            ft.Tab(text="Find", icon=ft.Icons.PERSON_SEARCH),
            ft.Tab(text="Following", icon=ft.Icons.GROUP),
        ],
    )

    view = ft.View(
        route="/social",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK,
                                  on_click=lambda e: page.go("/profile")),
            title=ft.Text("Social"),
        ),
        controls=[tabs, content],
    )
    feed_column.controls = [ft.Row([ft.ProgressRing()],
                                   alignment=ft.MainAxisAlignment.CENTER)]
    page.run_thread(load_feed)
    return view
