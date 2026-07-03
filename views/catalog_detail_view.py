"""Catalog page for an Explore/search result: info, actions, comments."""
import flet as ft

from api_client import ApiClient, ApiError

STATUSES = [
    ("want_to_watch", "Want to watch"),
    ("watching", "Watching"),
    ("completed", "Completed"),
]


def catalog_detail_view(page: ft.Page, api: ApiClient) -> ft.View:
    data: dict = page.session.get("catalog_item") or {}
    media_type: str = page.session.get("catalog_media_type") or "film"

    body = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=16)
    comments_column = ft.Column(spacing=6)
    comment_input = ft.TextField(hint_text="Write a comment…", expand=True,
                                 on_submit=lambda e: send_comment())

    def notify(msg: str, error: bool = False):
        page.open(ft.SnackBar(ft.Text(msg), bgcolor=ft.Colors.RED_400 if error else None))

    # ---------- comments (global per title) ----------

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
            actions.append(ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_size=18,
                                         on_click=delete))
        return ft.Container(
            content=ft.Column(
                [
                    ft.Row([
                        ft.Text(cm["username"], weight=ft.FontWeight.W_600, size=13),
                        ft.Text(cm["created_at"][:10], size=11,
                                color=ft.Colors.ON_SURFACE_VARIANT),
                    ], spacing=8),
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
        try:
            cms = api.comments(media_type, data.get("tmdb_id"), data.get("title", ""))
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
        try:
            api.post_comment(media_type, data.get("tmdb_id"), data.get("title", ""), text)
        except ApiError as err:
            notify(err.detail, error=True)
            return
        comment_input.value = ""
        load_comments()

    # ---------- load ----------

    def load():
        details = {}
        owned = None
        try:
            if data.get("tmdb_id"):
                details = api.tmdb_details(media_type, data["tmdb_id"])
            library = api.list_media(media_type=media_type)
            owned = next(
                (it for it in library if it.get("tmdb_id") == data.get("tmdb_id")),
                None,
            )
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
        except Exception:
            pass

        poster_b64 = api.poster_b64(data.get("poster_url") or details.get("poster_url"))
        poster = (
            ft.Image(src_base64=poster_b64, width=130, height=195,
                     fit=ft.ImageFit.COVER, border_radius=10)
            if poster_b64
            else ft.Container(width=130, height=195, border_radius=10,
                              bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                              content=ft.Icon(ft.Icons.MOVIE, size=40),
                              alignment=ft.alignment.center)
        )

        facts = []
        if data.get("vote_average"):
            facts.append(f"★ {data['vote_average']} community")
        if details.get("runtime_minutes"):
            if media_type == "film":
                facts.append(f"{details['runtime_minutes']} min")
            else:
                facts.append(f"~{details['runtime_minutes']} min/ep")
        if details.get("total_seasons"):
            facts.append(f"{details['total_seasons']} seasons · "
                         f"{details['total_episodes']} episodes")

        genre_chips = ft.Row(
            [
                ft.Container(
                    content=ft.Text(g.strip(), size=12),
                    padding=ft.padding.symmetric(horizontal=10, vertical=4),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=14,
                )
                for g in (details.get("genres") or "").split(",") if g.strip()
            ],
            wrap=True, spacing=6, run_spacing=6,
        )

        # ----- actions -----
        if owned:
            def open_library_item(e, item_id=owned["id"]):
                page.session.set("detail_item_id", item_id)
                page.go("/detail")

            actions_control = ft.FilledTonalButton(
                "In your library — open", icon=ft.Icons.VIDEO_LIBRARY,
                on_click=open_library_item,
            )
        else:
            status_dd = ft.Dropdown(
                value="want_to_watch", width=190,
                options=[ft.dropdown.Option(v, lbl) for v, lbl in STATUSES],
            )

            def add(e):
                payload = {
                    "media_type": media_type,
                    "title": data["title"],
                    "year": data.get("year"),
                    "poster_url": data.get("poster_url") or details.get("poster_url"),
                    "tmdb_id": data.get("tmdb_id"),
                    "status": status_dd.value,
                    "runtime_minutes": details.get("runtime_minutes"),
                    "total_episodes": details.get("total_episodes"),
                    "genres": details.get("genres"),
                }
                try:
                    api.create_media(payload)
                except ApiError as err:
                    notify(err.detail, error=True)
                    return
                notify(f'Added "{data["title"]}" to your library')
                load()  # switch button to "open in library"

            actions_control = ft.Row(
                [status_dd,
                 ft.FilledButton("Add", icon=ft.Icons.ADD, on_click=add)],
                spacing=8,
            )

        header = ft.Row(
            [
                poster,
                ft.Column(
                    [
                        ft.Text(
                            data.get("title", "?")
                            + (f" ({data['year']})" if data.get("year") else ""),
                            size=20, weight=ft.FontWeight.BOLD, max_lines=3,
                        ),
                        ft.Text(" · ".join(facts), size=13,
                                color=ft.Colors.ON_SURFACE_VARIANT),
                        genre_chips,
                        actions_control,
                    ],
                    spacing=8, expand=True,
                ),
            ],
            spacing=16,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )

        body.controls = [header]
        if data.get("overview"):
            body.controls += [
                ft.Text("Overview", size=16, weight=ft.FontWeight.W_600),
                ft.Text(data["overview"], size=14),
            ]
        body.controls += [
            ft.Text("Comments", size=16, weight=ft.FontWeight.W_600),
            ft.Row([comment_input,
                    ft.IconButton(ft.Icons.SEND, on_click=lambda e: send_comment())]),
            comments_column,
        ]
        page.update()
        load_comments()

    view = ft.View(
        route="/catalog",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK,
                                  on_click=lambda e: page.go("/explore")),
            title=ft.Text(data.get("title", "Details")),
        ),
        controls=[body],
        padding=16,
    )
    body.controls = [ft.Row([ft.ProgressRing()],
                            alignment=ft.MainAxisAlignment.CENTER)]
    page.run_thread(load)
    return view
