#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.091201
Revised: 2026/07/08 18:07:36.249748

Social view: activity feed of followed users, user search, following list.
"""

import flet as ft

from api_client import ApiClient, ApiError
from branding import avatar
from i18n import tr
from media_labels import status_verb
from views.lazy_list import fill_chunked
from views.ui import loading_row, make_notifier, poster_image


def social_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    feed_column = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)
    search_results = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO, expand=True)
    following_column = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO, expand=True)
    search_field = ft.TextField(
        label=_("Find people"),
        prefix_icon=ft.Icons.SEARCH,
        expand=True,
        on_submit=lambda e: page.run_thread(do_search),
    )

    notify = make_notifier(page)

    def handle_401(err: ApiError) -> bool:
        if err.status_code == 401:
            api.logout()
            page.go("/login")
            return True
        return False

    # ---------- feed ----------

    def feed_tile(entry: dict) -> ft.Card:
        verb = _(status_verb(entry))
        detail_parts = []
        if entry["media_type"] == "tv_show" and entry.get("episodes_watched"):
            total = f"/{entry['total_episodes']}" if entry.get("total_episodes") else ""
            detail_parts.append(_("{eps}{total} eps").format(eps=entry["episodes_watched"], total=total))
        if entry.get("rating"):
            detail_parts.append(f"★ {entry['rating']}/10")
        leading = poster_image(api, entry.get("poster_url"), ft.Icons.MOVIE, width=40, height=60, border_radius=4)

        def open_user(e, uid=entry["user_id"]):
            page.session.set("profile_user_id", uid)
            page.go("/user")

        return ft.Card(
            content=ft.ListTile(
                leading=leading,
                title=ft.Text(f"{entry['username']} {verb} {entry['title']}", size=14, weight=ft.FontWeight.W_500),
                subtitle=ft.Text(" · ".join(detail_parts) or entry["updated_at"][:10]),
                on_click=open_user,
            )
        )

    def render_feed(entries: list[dict]) -> None:
        fill_chunked(
            page,
            api,
            feed_column,
            entries,
            feed_tile,
            empty_state=ft.Container(
                content=ft.Text(_("Your feed is empty — follow people in Find!"), color=ft.Colors.ON_SURFACE_VARIANT),
                padding=30,
                alignment=ft.alignment.center,
            ),
        )

    def load_feed():
        cached = api.cache_get("feed")
        if cached is not None:
            render_feed(cached)  # paint the last-known feed instantly, then refresh below
        try:
            entries = api.feed()
        except ApiError as err:
            if handle_401(err):
                return
            if cached is None:
                feed_column.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
                page.update()
            return
        except Exception:
            if cached is None:
                feed_column.controls = [ft.Text(_("Cannot reach server"), color=ft.Colors.ERROR)]
                page.update()
            return
        api.cache_set("feed", entries)
        render_feed(entries)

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

        button = ft.IconButton(
            ft.Icons.PERSON_REMOVE if u["is_following"] else ft.Icons.PERSON_ADD,
            tooltip=_("Unfollow") if u["is_following"] else _("Follow"),
            on_click=toggle,
        )

        def open_user(e, uid=u["id"]):
            page.session.set("profile_user_id", uid)
            page.go("/user")

        return ft.ListTile(
            leading=avatar(u, 20, api),
            title=ft.Text(u["username"]),
            subtitle=ft.Text(
                _("{items} saved · {followers} followers").format(items=u["items"], followers=u["followers"])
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
            notify(_("Cannot reach server"), error=True)
            return
        search_results.controls = [user_tile(u, do_search) for u in users] if users else [ft.Text(_("No users found"))]
        page.update()

    def load_following():
        try:
            me = api.me()
            users = api.following(me["id"])
        except ApiError as err:
            if handle_401(err):
                return
            following_column.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
            following_column.controls = [ft.Text(_("Cannot reach server"))]
            page.update()
            return
        following_column.controls = (
            [user_tile(u, load_following) for u in users]
            if users
            else [ft.Text(_("You are not following anyone yet"), color=ft.Colors.ON_SURFACE_VARIANT)]
        )
        page.update()

    # ---------- layout ----------

    feed_tab = ft.Column([feed_column], expand=True)
    find_tab = ft.Column(
        [
            ft.Row([search_field, ft.IconButton(ft.Icons.SEARCH, on_click=lambda e: page.run_thread(do_search))]),
            search_results,
        ],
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
            ft.Tab(text=_("Feed"), icon=ft.Icons.DYNAMIC_FEED),
            ft.Tab(text=_("Find"), icon=ft.Icons.PERSON_SEARCH),
            ft.Tab(text=_("Following"), icon=ft.Icons.GROUP),
        ],
    )

    view = ft.View(
        route="/social",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: page.go("/profile")),
            title=ft.Text(_("Social")),
        ),
        controls=[tabs, content],
    )
    feed_column.controls = [loading_row()]
    page.run_thread(load_feed)
    return view
