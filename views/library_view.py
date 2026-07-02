"""Main library view: browse, filter, add, edit and delete saved media."""
import flet as ft

from api_client import ApiClient, ApiError

MEDIA_TYPES = [
    (None, "All", ft.Icons.APPS),
    ("film", "Films", ft.Icons.MOVIE),
    ("tv_show", "TV Shows", ft.Icons.TV),
    ("youtube", "YouTube", ft.Icons.PLAY_CIRCLE),
]

STATUSES = [
    ("want_to_watch", "Want to watch"),
    ("watching", "Watching"),
    ("completed", "Completed"),
    ("dropped", "Dropped"),
]

STATUS_LABELS = dict(STATUSES)

TYPE_ICONS = {
    "film": ft.Icons.MOVIE,
    "tv_show": ft.Icons.TV,
    "youtube": ft.Icons.PLAY_CIRCLE,
}


def library_view(page: ft.Page, api: ApiClient) -> ft.View:
    selected_type: list[str | None] = [None]  # mutable holder for closures
    search_field = ft.TextField(
        label="Search titles",
        prefix_icon=ft.Icons.SEARCH,
        expand=True,
        on_submit=lambda e: refresh(),
    )
    items_column = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)

    def show_error(msg: str):
        page.open(ft.SnackBar(ft.Text(msg), bgcolor=ft.Colors.RED_400))

    def refresh():
        try:
            items = api.list_media(
                media_type=selected_type[0],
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

    def media_card(item: dict) -> ft.Card:
        subtitle_parts = [STATUS_LABELS.get(item["status"], item["status"])]
        if item.get("year"):
            subtitle_parts.append(str(item["year"]))
        if item["media_type"] == "tv_show" and item.get("current_season"):
            subtitle_parts.append(
                f"S{item['current_season']:02d}E{item.get('current_episode') or 0:02d}"
            )
        if item.get("rating"):
            subtitle_parts.append(f"★ {item['rating']}/10")

        trailing_buttons = [
            ft.IconButton(
                ft.Icons.EDIT_OUTLINED,
                tooltip="Edit",
                on_click=lambda e, it=item: open_edit_dialog(it),
            ),
            ft.IconButton(
                ft.Icons.DELETE_OUTLINE,
                tooltip="Delete",
                on_click=lambda e, it=item: confirm_delete(it),
            ),
        ]
        if item.get("url"):
            trailing_buttons.insert(
                0,
                ft.IconButton(
                    ft.Icons.OPEN_IN_NEW,
                    tooltip="Open link",
                    on_click=lambda e, u=item["url"]: page.launch_url(u),
                ),
            )

        return ft.Card(
            content=ft.ListTile(
                leading=ft.Icon(TYPE_ICONS.get(item["media_type"], ft.Icons.APPS)),
                title=ft.Text(item["title"], weight=ft.FontWeight.W_500),
                subtitle=ft.Text(" · ".join(subtitle_parts)),
                trailing=ft.Row(trailing_buttons, tight=True),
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

        type_dd = ft.Dropdown(
            label="Type",
            value=item.get("media_type", "film"),
            options=[
                ft.dropdown.Option("film", "Film"),
                ft.dropdown.Option("tv_show", "TV Show"),
                ft.dropdown.Option("youtube", "YouTube video"),
            ],
            disabled=not is_new,
        )
        title_tf = ft.TextField(label="Title", value=item.get("title", ""))
        year_tf = ft.TextField(
            label="Year", value=str(item.get("year") or ""), width=120,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        url_tf = ft.TextField(label="URL (YouTube link etc.)", value=item.get("url") or "")
        status_dd = ft.Dropdown(
            label="Status",
            value=item.get("status", "want_to_watch"),
            options=[ft.dropdown.Option(v, lbl) for v, lbl in STATUSES],
        )
        rating_dd = ft.Dropdown(
            label="Rating",
            value=str(item["rating"]) if item.get("rating") else None,
            options=[ft.dropdown.Option(str(i), f"{i}/10") for i in range(1, 11)],
            width=120,
        )
        season_tf = ft.TextField(
            label="Season", value=str(item.get("current_season") or ""), width=100,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        episode_tf = ft.TextField(
            label="Episode", value=str(item.get("current_episode") or ""), width=100,
            keyboard_type=ft.KeyboardType.NUMBER,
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
                "current_season": parse_int(season_tf),
                "current_episode": parse_int(episode_tf),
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
                    title_tf,
                    ft.Row([year_tf, rating_dd]),
                    url_tf,
                    status_dd,
                    ft.Row([season_tf, episode_tf]),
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

    def do_logout(e):
        api.logout()
        page.go("/login")

    view = ft.View(
        route="/library",
        appbar=ft.AppBar(
            title=ft.Text("Xoutaim"),
            actions=[
                ft.IconButton(ft.Icons.LOGOUT, tooltip="Log out", on_click=do_logout),
            ],
        ),
        floating_action_button=ft.FloatingActionButton(
            icon=ft.Icons.ADD, on_click=lambda e: open_edit_dialog(None)
        ),
        controls=[
            ft.Row([search_field, ft.IconButton(ft.Icons.REFRESH, on_click=lambda e: refresh())]),
            tabs,
            items_column,
        ],
    )

    refresh()
    return view
