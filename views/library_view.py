"""Library view: browse, filter, add, edit and delete saved media."""
import flet as ft

from api_client import ApiClient, ApiError
from branding import logo
from media_labels import status_label, status_options
from views.nav import build_navbar

MEDIA_TYPES = [
    (None, "All", ft.Icons.APPS),
    ("film", "Films", ft.Icons.MOVIE),
    ("tv_show", "TV Shows", ft.Icons.TV),
    ("book", "Books", ft.Icons.MENU_BOOK),
    ("youtube", "YouTube", ft.Icons.PLAY_CIRCLE),
]

TYPE_ICONS = {
    "film": ft.Icons.MOVIE,
    "tv_show": ft.Icons.TV,
    "youtube": ft.Icons.PLAY_CIRCLE,
    "book": ft.Icons.MENU_BOOK,
}

STATUS_COLORS = {
    "want_to_watch": ft.Colors.BLUE_300,
    "watching": ft.Colors.AMBER_400,
    "completed": ft.Colors.GREEN_400,
    "dropped": ft.Colors.RED_300,
}


STATUS_FILTERS = [
    (None, "All"),
    ("watching", "Watching"),
    ("want_to_watch", "Want to watch"),
    ("completed", "Completed"),
    ("dropped", "Dropped"),
]


def library_view(page: ft.Page, api: ApiClient) -> ft.View:
    selected_type: list[str | None] = [None]  # mutable holder for closures
    selected_status: list[str | None] = [None]
    favorites_only = [False]
    search_field = ft.TextField(
        hint_text="Search your library…",
        prefix_icon=ft.Icons.SEARCH,
        expand=True,
        border_radius=24,
        dense=True,
        on_submit=lambda e: refresh(),
    )
    items_column = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)

    def show_error(msg: str):
        page.open(ft.SnackBar(ft.Text(msg), bgcolor=ft.Colors.RED_400))

    def refresh():
        try:
            items = api.list_media(
                media_type=selected_type[0],
                status_filter=selected_status[0],
                search=search_field.value or None,
            )
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
            show_error(err.detail)
            return
        except Exception:
            show_error("Cannot reach server")
            return

        if favorites_only[0]:
            items = [it for it in items if it.get("is_favorite")]
        api.prefetch_posters([it.get("poster_url") for it in items])
        items_column.controls.clear()
        if not items:
            items_column.controls.append(
                ft.Container(
                    content=ft.Text("Nothing here yet — add something!", size=16),
                    alignment=ft.alignment.center,
                    padding=40,
                )
            )
        else:
            for item in items:
                items_column.controls.append(media_card(item))
        page.update()

    def watch_next_episode(item: dict):
        eps = (item.get("episodes_watched") or 0) + 1
        payload = {"episodes_watched": eps}
        if item.get("status") == "want_to_watch":
            payload["status"] = "watching"
        # finished the show? mark completed
        if item.get("total_episodes") and eps >= item["total_episodes"]:
            payload["status"] = "completed"
        try:
            api.update_media(item["id"], payload)
        except ApiError as err:
            show_error(err.detail)
            return
        refresh()

    def media_card(item: dict) -> ft.Card:
        info_parts = []
        if item.get("year"):
            info_parts.append(str(item["year"]))
        if item["media_type"] == "tv_show":
            eps = item.get("episodes_watched") or 0
            total = item.get("total_episodes")
            info_parts.append(f"{eps}/{total} eps" if total else f"{eps} eps")
        if item.get("rating"):
            info_parts.append(f"★ {item['rating']}/10")

        def toggle_favorite(e, it=item):
            try:
                api.update_media(it["id"], {"is_favorite": not it.get("is_favorite")})
            except ApiError as err:
                show_error(err.detail)
                return
            refresh()

        menu_items = [
            ft.PopupMenuItem(
                icon=ft.Icons.FAVORITE if not item.get("is_favorite") else ft.Icons.HEART_BROKEN,
                text="Unfavorite" if item.get("is_favorite") else "Favorite",
                on_click=toggle_favorite,
            ),
            ft.PopupMenuItem(icon=ft.Icons.EDIT_OUTLINED, text="Edit",
                             on_click=lambda e, it=item: open_edit_dialog(it)),
        ]
        if item.get("url"):
            menu_items.append(
                ft.PopupMenuItem(icon=ft.Icons.OPEN_IN_NEW, text="Open link",
                                 on_click=lambda e, u=item["url"]: page.launch_url(u))
            )
        menu_items.append(
            ft.PopupMenuItem(icon=ft.Icons.DELETE_OUTLINE, text="Delete",
                             on_click=lambda e, it=item: confirm_delete(it))
        )

        trailing_controls = []
        if item["media_type"] == "tv_show" and item.get("status") not in ("completed", "dropped"):
            trailing_controls.append(
                ft.IconButton(ft.Icons.PLUS_ONE, tooltip="Watched next episode",
                              icon_color=ft.Colors.PRIMARY,
                              on_click=lambda e, it=item: watch_next_episode(it))
            )
        trailing_controls.append(ft.PopupMenuButton(items=menu_items))

        poster_b64 = api.poster_b64(item.get("poster_url"))
        leading = (
            ft.Image(src_base64=poster_b64, width=44, height=66,
                     fit=ft.ImageFit.COVER, border_radius=6)
            if poster_b64
            else ft.Container(
                width=44, height=66, border_radius=6,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                content=ft.Icon(TYPE_ICONS.get(item["media_type"], ft.Icons.APPS),
                                size=20),
                alignment=ft.alignment.center,
            )
        )

        def open_detail(e, it=item):
            page.session.set("title_ctx", {"item_id": it["id"], "back": "/library"})
            page.go("/title")

        status_color = STATUS_COLORS.get(item["status"], ft.Colors.ON_SURFACE_VARIANT)
        title_row = ft.Row(
            [
                ft.Text(item["title"], weight=ft.FontWeight.W_500, expand=True,
                        max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                ft.Icon(ft.Icons.FAVORITE, size=14, color=ft.Colors.RED_400)
                if item.get("is_favorite") else ft.Container(),
            ],
            spacing=6,
        )
        subtitle_controls = [
            ft.Row(
                [
                    ft.Container(width=8, height=8, border_radius=4,
                                 bgcolor=status_color),
                    ft.Text(status_label(item["media_type"], item["status"]),
                            size=12, color=status_color),
                    ft.Text(" · ".join(info_parts), size=12,
                            color=ft.Colors.ON_SURFACE_VARIANT),
                ],
                spacing=6,
            ),
        ]
        if item["media_type"] == "tv_show" and item.get("total_episodes"):
            progress = min(1.0, (item.get("episodes_watched") or 0)
                           / item["total_episodes"])
            subtitle_controls.append(
                ft.Container(
                    content=ft.ProgressBar(value=progress,
                                           color=status_color,
                                           bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST),
                    height=5, border_radius=3,
                    padding=ft.padding.only(top=2),
                )
            )
        return ft.Card(
            content=ft.ListTile(
                leading=leading,
                title=title_row,
                subtitle=ft.Column(subtitle_controls, spacing=3),
                trailing=ft.Row(trailing_controls, tight=True),
                on_click=open_detail,
            )
        )

    def confirm_delete(item: dict):
        def do_delete(e):
            page.close(dialog)
            try:
                api.delete_media(item["id"])
            except ApiError as err:
                show_error(err.detail)
                return
            refresh()

        dialog = ft.AlertDialog(
            title=ft.Text(f'Delete "{item["title"]}"?'),
            actions=[
                ft.TextButton("Cancel", on_click=lambda e: page.close(dialog)),
                ft.TextButton("Delete", on_click=do_delete),
            ],
        )
        page.open(dialog)

    # ---------- add / edit dialog ----------

    def open_edit_dialog(item: dict | None):
        is_new = item is None
        item = item or {}
        # catalog metadata filled by picking a search result (TMDB for films/shows, Open Library for books)
        meta = {
            "poster_url": item.get("poster_url"),
            "tmdb_id": item.get("tmdb_id"),
            "runtime_minutes": item.get("runtime_minutes"),
            "total_episodes": item.get("total_episodes"),
            "genres": item.get("genres"),
            "author": item.get("author"),
            "page_count": item.get("page_count"),
        }

        def on_type_change(e=None):
            tmdb_row.visible = type_dd.value in ("film", "tv_show", "book")
            yt_row.visible = type_dd.value == "youtube"
            tmdb_results.visible = False
            status_dd.options = [
                ft.dropdown.Option(v, lbl)
                for v, lbl in status_options(type_dd.value)
            ]
            page.update()

        type_dd = ft.Dropdown(
            label="Type",
            value=item.get("media_type", "film"),
            options=[
                ft.dropdown.Option("film", "Film"),
                ft.dropdown.Option("tv_show", "TV Show"),
                ft.dropdown.Option("book", "Book"),
                ft.dropdown.Option("youtube", "YouTube video"),
            ],
            disabled=not is_new,
            on_change=on_type_change,
        )
        title_tf = ft.TextField(label="Title", value=item.get("title", ""))

        # ----- catalog auto-fill -----
        tmdb_query = ft.TextField(
            label="Search the catalog",
            hint_text="Type a title, pick a result to auto-fill",
            expand=True,
            on_submit=lambda e: run_tmdb_search(),
        )
        tmdb_results = ft.Column(spacing=0, visible=False, scroll=ft.ScrollMode.AUTO, height=180)

        def pick_result(r: dict):
            title_tf.value = r["title"]
            if r.get("year"):
                year_tf.value = str(r["year"])
            meta["poster_url"] = r.get("poster_url")
            meta["tmdb_id"] = r.get("tmdb_id")
            meta["author"] = r.get("author")
            meta["page_count"] = r.get("pages")
            if r.get("tmdb_id"):
                try:
                    details = api.tmdb_details(type_dd.value, r["tmdb_id"])
                    meta["runtime_minutes"] = details.get("runtime_minutes")
                    meta["total_episodes"] = details.get("total_episodes")
                    meta["genres"] = details.get("genres")
                except Exception:
                    pass  # metadata is optional; keep whatever we have
            tmdb_results.visible = False
            page.update()

        def run_tmdb_search():
            query = (tmdb_query.value or "").strip() or (title_tf.value or "").strip()
            if not query:
                return
            try:
                if type_dd.value == "book":
                    results = api.books_search(query)
                else:
                    results = api.tmdb_search(query, type_dd.value)
            except ApiError as err:
                error_text.value = err.detail
                error_text.visible = True
                page.update()
                return
            error_text.visible = False
            api.prefetch_posters([r.get("poster_url") for r in results])
            tmdb_results.controls = [
                ft.ListTile(
                    dense=True,
                    leading=ft.Image(src_base64=api.poster_b64(r["poster_url"]),
                                     width=32, height=48, fit=ft.ImageFit.COVER)
                    if r.get("poster_url") and api.poster_b64(r["poster_url"])
                    else ft.Icon(ft.Icons.IMAGE_NOT_SUPPORTED),
                    title=ft.Text(f"{r['title']}" + (f" ({r['year']})" if r.get("year") else "")),
                    subtitle=ft.Text(r.get("author") or r.get("overview") or "",
                                     max_lines=2),
                    on_click=lambda e, res=r: pick_result(res),
                )
                for r in results
            ] or [ft.ListTile(title=ft.Text("No results"))]
            tmdb_results.visible = True
            page.update()

        tmdb_row = ft.Row(
            [tmdb_query, ft.IconButton(ft.Icons.TRAVEL_EXPLORE, tooltip="Search the catalog",
                                       on_click=lambda e: run_tmdb_search())],
            visible=item.get("media_type", "film") in ("film", "tv_show", "book"),
        )

        # ----- youtube auto-fill -----
        def fetch_youtube(e=None):
            url = (url_tf.value or "").strip()
            if not url:
                error_text.value = "Paste a YouTube URL first"
                error_text.visible = True
                page.update()
                return
            try:
                info = api.youtube_resolve(url)
            except ApiError as err:
                error_text.value = err.detail
                error_text.visible = True
                page.update()
                return
            error_text.visible = False
            title_tf.value = info["title"]
            url_tf.value = info["url"]
            meta["poster_url"] = info.get("thumbnail_url")
            if info.get("channel"):
                meta["author"] = info["channel"]
            page.update()

        yt_row = ft.Row(
            [ft.FilledTonalButton("Fetch video info", icon=ft.Icons.SMART_DISPLAY,
                                  on_click=fetch_youtube)],
            visible=item.get("media_type") == "youtube",
        )

        year_tf = ft.TextField(
            label="Year", value=str(item.get("year") or ""), width=120,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        url_tf = ft.TextField(label="URL (YouTube link etc.)", value=item.get("url") or "")
        status_dd = ft.Dropdown(
            label="Status",
            value=item.get("status", "want_to_watch"),
            options=[
                ft.dropdown.Option(v, lbl)
                for v, lbl in status_options(item.get("media_type", "film"))
            ],
        )
        rating_dd = ft.Dropdown(
            label="Rating",
            value=str(item["rating"]) if item.get("rating") else None,
            options=[ft.dropdown.Option(str(i), f"{i}/10") for i in range(1, 11)],
            width=120,
        )
        episodes_tf = ft.TextField(
            label="Episodes watched", value=str(item.get("episodes_watched") or ""),
            width=160, keyboard_type=ft.KeyboardType.NUMBER,
        )
        notes_tf = ft.TextField(label="Notes", value=item.get("notes") or "", multiline=True)
        error_text = ft.Text(color=ft.Colors.RED_400, visible=False)

        def parse_int(tf: ft.TextField) -> int | None:
            value = (tf.value or "").strip()
            return int(value) if value.isdigit() else None

        def save(e):
            if not (title_tf.value or "").strip():
                error_text.value = "Title is required"
                error_text.visible = True
                page.update()
                return
            payload = {
                "title": title_tf.value.strip(),
                "year": parse_int(year_tf),
                "url": (url_tf.value or "").strip() or None,
                "status": status_dd.value,
                "rating": int(rating_dd.value) if rating_dd.value else None,
                "notes": (notes_tf.value or "").strip() or None,
                "episodes_watched": parse_int(episodes_tf) or 0,
                **meta,
            }
            try:
                if is_new:
                    payload["media_type"] = type_dd.value
                    api.create_media(payload)
                else:
                    api.update_media(item["id"], payload)
            except ApiError as err:
                error_text.value = err.detail
                error_text.visible = True
                page.update()
                return
            page.close(dialog)
            refresh()

        dialog = ft.AlertDialog(
            title=ft.Text("Add media" if is_new else "Edit media"),
            content=ft.Column(
                [
                    type_dd,
                    tmdb_row,
                    tmdb_results,
                    title_tf,
                    ft.Row([year_tf, rating_dd]),
                    url_tf,
                    yt_row,
                    status_dd,
                    episodes_tf,
                    notes_tf,
                    error_text,
                ],
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                width=420,
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda e: page.close(dialog)),
                ft.FilledButton("Save", on_click=save),
            ],
        )
        page.open(dialog)

    # ---------- layout ----------

    def on_tab_change(e: ft.ControlEvent):
        selected_type[0] = MEDIA_TYPES[e.control.selected_index][0]
        refresh()

    tabs = ft.Tabs(
        selected_index=0,
        on_change=on_tab_change,
        tabs=[ft.Tab(text=label, icon=icon) for _, label, icon in MEDIA_TYPES],
    )

    # ---------- status filter chips ----------

    def build_status_chips() -> ft.Row:
        chips = []
        for value, label in STATUS_FILTERS:
            selected = selected_status[0] == value

            def on_chip(e, v=value):
                selected_status[0] = v
                status_chips_holder.content = build_status_chips()
                page.run_thread(refresh)
                page.update()

            chips.append(
                ft.Container(
                    content=ft.Text(
                        label, size=12,
                        color=ft.Colors.ON_PRIMARY if selected else None,
                        weight=ft.FontWeight.W_600 if selected else None,
                    ),
                    padding=ft.padding.symmetric(horizontal=14, vertical=7),
                    border_radius=18,
                    bgcolor=ft.Colors.PRIMARY if selected
                    else ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    on_click=on_chip,
                    ink=True,
                )
            )
        return ft.Row(chips, spacing=6, scroll=ft.ScrollMode.AUTO)

    status_chips_holder = ft.Container(padding=ft.padding.symmetric(horizontal=4))
    status_chips_holder.content = build_status_chips()

    bell_btn = ft.IconButton(
        ft.Icons.NOTIFICATIONS_NONE, tooltip="Notifications",
        on_click=lambda e: page.go("/notifications"),
    )

    def update_bell():
        try:
            count = api.unread_count()
        except Exception:
            return
        bell_btn.icon = (
            ft.Icons.NOTIFICATIONS_ACTIVE if count else ft.Icons.NOTIFICATIONS_NONE
        )
        bell_btn.icon_color = ft.Colors.AMBER_400 if count else None
        bell_btn.badge = str(count) if count else None
        page.update()

    fav_filter_btn = ft.IconButton(
        ft.Icons.FAVORITE_BORDER, tooltip="Show favorites only"
    )

    def toggle_fav_filter(e):
        favorites_only[0] = not favorites_only[0]
        fav_filter_btn.icon = (
            ft.Icons.FAVORITE if favorites_only[0] else ft.Icons.FAVORITE_BORDER
        )
        fav_filter_btn.icon_color = ft.Colors.RED_400 if favorites_only[0] else None
        refresh()

    fav_filter_btn.on_click = toggle_fav_filter

    view = ft.View(
        route="/library",
        appbar=ft.AppBar(
            leading=ft.Container(
                content=logo(28),
                padding=ft.padding.only(left=12),
            ),
            title=ft.Text("Xoutaim"),
            actions=[bell_btn, fav_filter_btn],
        ),
        navigation_bar=build_navbar(page, 0),
        floating_action_button=ft.FloatingActionButton(
            icon=ft.Icons.ADD, on_click=lambda e: open_edit_dialog(None)
        ),
        controls=[
            ft.Row([search_field, ft.IconButton(ft.Icons.REFRESH, on_click=lambda e: refresh())]),
            tabs,
            status_chips_holder,
            items_column,
        ],
    )

    items_column.controls = [
        ft.Row([ft.ProgressRing()], alignment=ft.MainAxisAlignment.CENTER)
    ]
    page.run_thread(refresh)
    page.run_thread(update_bell)
    return view
