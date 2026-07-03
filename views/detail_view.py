"""Detail view for one saved item: episodes, ratings, favorite, comments."""
import flet as ft

from api_client import ApiClient, ApiError

STATUSES = [
    ("want_to_watch", "Want to watch"),
    ("watching", "Watching"),
    ("completed", "Completed"),
    ("dropped", "Dropped"),
]


def detail_view(page: ft.Page, api: ApiClient) -> ft.View:
    item_id = page.session.get("detail_item_id")

    header = ft.Row(spacing=16, vertical_alignment=ft.CrossAxisAlignment.START)
    summary_text = ft.Text(size=14, color=ft.Colors.AMBER_400)
    episodes_section = ft.Column(spacing=4)
    comments_column = ft.Column(spacing=4)
    comment_input = ft.TextField(
        hint_text="Write a comment…", expand=True, on_submit=lambda e: send_comment()
    )
    fav_button = ft.IconButton(ft.Icons.FAVORITE_BORDER, tooltip="Favorite")
    loading = ft.ProgressRing()

    state: dict = {"item": None, "seasons": [], "watched": {}, "ratings": {}}

    def notify(msg: str, error: bool = False):
        page.open(ft.SnackBar(ft.Text(msg), bgcolor=ft.Colors.RED_400 if error else None))

    def apply_summary(s: dict):
        parts = []
        if s.get("overall_rating"):
            parts.append(f"Your grade {s['overall_rating']}/10")
        if s.get("episode_avg"):
            parts.append(f"Episodes {s['episode_avg']}/10 ({s['rated_episodes']} rated)")
        if s.get("combined_score"):
            parts.append(f"Combined ★ {s['combined_score']}")
        summary_text.value = " · ".join(parts) if parts else "Not rated yet"

    # ---------- header ----------

    def build_header(item: dict):
        fav_button.icon = ft.Icons.FAVORITE if item["is_favorite"] else ft.Icons.FAVORITE_BORDER
        fav_button.icon_color = ft.Colors.RED_400 if item["is_favorite"] else None
        fav_button.on_click = toggle_favorite

        link_row = []
        if item.get("url"):
            link_row.append(
                ft.TextButton("Open link", icon=ft.Icons.OPEN_IN_NEW,
                              on_click=lambda e, u=item["url"]: page.launch_url(u))
            )

        status_dd = ft.Dropdown(
            label="Status", value=item["status"], width=180,
            options=[ft.dropdown.Option(v, lbl) for v, lbl in STATUSES],
            on_change=lambda e: patch_item({"status": e.control.value}),
        )
        rating_dd = ft.Dropdown(
            label="Your grade", width=120,
            value=str(item["rating"]) if item.get("rating") else None,
            options=[ft.dropdown.Option(str(i), f"{i}/10") for i in range(1, 11)],
            on_change=lambda e: patch_item({"rating": int(e.control.value)}),
        )

        poster = (
            ft.Image(src=api.poster_src(item["poster_url"]), width=110, height=165,
                     fit=ft.ImageFit.COVER, border_radius=8,
                     error_content=ft.Icon(ft.Icons.BROKEN_IMAGE))
            if item.get("poster_url")
            else ft.Container(width=110, height=165, border_radius=8,
                              bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                              content=ft.Icon(ft.Icons.MOVIE, size=40),
                              alignment=ft.alignment.center)
        )
        info = ft.Column(
            [
                ft.Text(
                    item["title"] + (f" ({item['year']})" if item.get("year") else ""),
                    size=20, weight=ft.FontWeight.BOLD, max_lines=2,
                ),
                ft.Text(item.get("genres") or "", size=12,
                        color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Row([status_dd, rating_dd], wrap=True),
                summary_text,
                *link_row,
            ],
            spacing=6, expand=True,
        )
        header.controls = [poster, info]

    def toggle_favorite(e):
        item = state["item"]
        patch_item({"is_favorite": not item["is_favorite"]})

    def patch_item(payload: dict):
        try:
            state["item"] = api.update_media(item_id, payload)
        except ApiError as err:
            notify(err.detail, error=True)
            return
        build_header(state["item"])
        refresh_summary()
        page.update()

    def refresh_summary():
        try:
            apply_summary(api.list_episodes(item_id))
        except Exception:
            pass

    # ---------- episodes (TV shows with TMDB id) ----------

    def build_episodes(item: dict):
        if item["media_type"] != "tv_show":
            return
        if not item.get("tmdb_id"):
            episodes_section.controls = [
                ft.Text("Link this show to TMDB (edit → search) to track episodes.",
                        color=ft.Colors.ON_SURFACE_VARIANT),
            ]
            return

        try:
            details = api.tmdb_details("tv_show", item["tmdb_id"])
        except Exception:
            episodes_section.controls = [ft.Text("Could not load seasons from TMDB")]
            return
        state["seasons"] = details.get("seasons") or []
        if not state["seasons"]:
            return

        season_dd = ft.Dropdown(
            label="Season", width=220,
            value=str(state["seasons"][0]["season"]),
            options=[
                ft.dropdown.Option(str(s["season"]),
                                   f"{s['name']} · {s['episode_count']} eps")
                for s in state["seasons"]
            ],
            on_change=lambda e: load_season(int(e.control.value)),
        )
        episode_list = ft.Column(spacing=0)
        mark_all_btn = ft.TextButton("Mark season watched")

        def load_season(season_num: int):
            episode_list.controls = [ft.ProgressRing()]
            page.update()
            try:
                eps = api.tmdb_season(item["tmdb_id"], season_num)
                watched_data = api.list_episodes(item_id)
            except Exception:
                episode_list.controls = [ft.Text("Could not load episodes")]
                page.update()
                return
            apply_summary(watched_data)
            watched = {(w["season"], w["episode"]): w for w in watched_data["watched"]}

            def episode_row(ep: dict) -> ft.Row:
                key = (ep["season"], ep["episode"])
                w = watched.get(key)

                def on_check(e, ep=ep):
                    try:
                        s = api.set_episode(
                            item_id, ep["season"], ep["episode"],
                            watched=e.control.value,
                        )
                        apply_summary(s)
                    except ApiError as err:
                        notify(err.detail, error=True)
                    page.update()

                def on_rate(e, ep=ep):
                    try:
                        s = api.set_episode(
                            item_id, ep["season"], ep["episode"],
                            watched=True, rating=int(e.control.value),
                        )
                        apply_summary(s)
                    except ApiError as err:
                        notify(err.detail, error=True)
                    page.update()

                return ft.Row(
                    [
                        ft.Checkbox(value=w is not None, on_change=on_check),
                        ft.Text(
                            f"E{ep['episode']:02d} · {ep['name']}",
                            expand=True, max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Dropdown(
                            width=90, dense=True, hint_text="★",
                            value=str(w["rating"]) if w and w.get("rating") else None,
                            options=[ft.dropdown.Option(str(i)) for i in range(1, 11)],
                            on_change=on_rate,
                        ),
                    ],
                    spacing=8,
                )

            def mark_all(e):
                try:
                    s = api.bulk_episodes(
                        item_id, season_num, [ep["episode"] for ep in eps], watched=True
                    )
                    apply_summary(s)
                except ApiError as err:
                    notify(err.detail, error=True)
                load_season(season_num)

            mark_all_btn.on_click = mark_all
            episode_list.controls = [episode_row(ep) for ep in eps]
            page.update()

        episodes_section.controls = [
            ft.Text("Episodes", size=16, weight=ft.FontWeight.W_600),
            ft.Row([season_dd, mark_all_btn]),
            episode_list,
        ]
        load_season(state["seasons"][0]["season"])

    # ---------- comments ----------

    def comment_tile(cm: dict) -> ft.Container:
        def toggle_like(e, cm=cm):
            try:
                if cm["liked_by_me"]:
                    api.unlike_comment(cm["id"])
                else:
                    api.like_comment(cm["id"])
            except ApiError as err:
                notify(err.detail, error=True)
                return
            load_comments()

        def delete(e, cm=cm):
            try:
                api.delete_comment(cm["id"])
            except ApiError as err:
                notify(err.detail, error=True)
                return
            load_comments()

        actions = [
            ft.TextButton(
                text=str(cm["likes"]) if cm["likes"] else "",
                icon=ft.Icons.FAVORITE if cm["liked_by_me"] else ft.Icons.FAVORITE_BORDER,
                on_click=toggle_like,
            ),
        ]
        if cm["mine"]:
            actions.append(
                ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_size=18, on_click=delete)
            )
        return ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(cm["username"], weight=ft.FontWeight.W_600, size=13),
                            ft.Text(cm["created_at"][:10], size=11,
                                    color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        spacing=8,
                    ),
                    ft.Text(cm["text"], size=14),
                    ft.Row(actions, spacing=0),
                ],
                spacing=2,
            ),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=8,
            padding=10,
        )

    def load_comments():
        item = state["item"]
        try:
            cms = api.comments(item["media_type"], item.get("tmdb_id"), item["title"])
        except Exception:
            comments_column.controls = [ft.Text("Could not load comments")]
            page.update()
            return
        comments_column.controls = (
            [comment_tile(cm) for cm in cms]
            if cms else [ft.Text("No comments yet — be the first!",
                                 color=ft.Colors.ON_SURFACE_VARIANT)]
        )
        page.update()

    def send_comment():
        text = (comment_input.value or "").strip()
        if not text:
            return
        item = state["item"]
        try:
            api.post_comment(item["media_type"], item.get("tmdb_id"), item["title"], text)
        except ApiError as err:
            notify(err.detail, error=True)
            return
        comment_input.value = ""
        load_comments()

    # ---------- load ----------

    body = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=16)

    def load():
        try:
            state["item"] = api.get_media(item_id)
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
            body.controls = [ft.Text(err.detail, color=ft.Colors.RED_400)]
            page.update()
            return
        except Exception:
            body.controls = [ft.Text("Cannot reach server", color=ft.Colors.RED_400)]
            page.update()
            return

        item = state["item"]
        build_header(item)
        refresh_summary()
        build_episodes(item)
        body.controls = [
            header,
            episodes_section,
            ft.Text("Comments", size=16, weight=ft.FontWeight.W_600),
            ft.Row([comment_input,
                    ft.IconButton(ft.Icons.SEND, on_click=lambda e: send_comment())]),
            comments_column,
        ]
        page.update()
        load_comments()

    view = ft.View(
        route="/detail",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK,
                                  on_click=lambda e: page.go("/library")),
            title=ft.Text("Details"),
            actions=[fav_button],
        ),
        controls=[body],
        padding=16,
    )

    body.controls = [ft.Row([loading], alignment=ft.MainAxisAlignment.CENTER)]
    page.run_thread(load)
    return view
