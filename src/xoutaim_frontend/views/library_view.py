#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.511743
Revised: 2026/07/08 18:07:35.380386

Library view: browse, filter, add, edit and delete saved media.
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError
from branding import logo
from i18n import tr
from media_labels import TYPE_ICONS, status_label, status_options
from themes import accents
from views.lazy_list import fill_chunked
from views.nav import build_navbar
from views.status_chips import build_status_chip_bar
from views.ui import loading_row, make_notifier, poster_image, set_field_error

_log = logging.getLogger(__name__)

MEDIA_TYPES = [
    (None, "All", ft.Icons.APPS),
    ("film", "Films", ft.Icons.MOVIE),
    ("tv_show", "TV Shows", ft.Icons.TV),
    ("book", "Books", ft.Icons.MENU_BOOK),
    ("youtube", "YouTube", ft.Icons.PLAY_CIRCLE),
]

# accent role per status; the color comes from the active theme's palette
STATUS_ACCENTS = {
    "want_to_watch": "blue",
    "watching": "yellow",
    "paused": "gray",
    "completed": "green",
    "dropped": "red",
}


def library_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    selected_type: list[str | None] = [None]  # mutable holder for closures
    selected_status: list[str | None] = ["watching"]
    favorites_only = [False]
    search_field = ft.TextField(
        hint_text=_("Search your library…"),
        prefix_icon=ft.Icons.SEARCH,
        expand=True,
        border_radius=24,
        dense=True,
        on_submit=lambda e: refresh(),
    )
    items_column = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)

    notify = make_notifier(page)

    def cache_key() -> str:
        return f"library:{selected_type[0]}:{selected_status[0]}:{search_field.value or ''}"

    def render(items: list[dict]) -> None:
        if favorites_only[0]:
            items = [it for it in items if it.get("is_favorite")]
        fill_chunked(
            page,
            api,
            items_column,
            items,
            media_card,
            empty_state=ft.Container(
                content=ft.Text(_("Nothing here yet — add something!"), size=16),
                alignment=ft.alignment.center,
                padding=40,
            ),
        )

    def refresh():
        key = cache_key()
        cached = api.cache_get(key)
        if cached is not None:
            render(cached)  # paint the last-known list instantly, then refresh below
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
            notify(err.detail, error=True)
            return
        except Exception:
            notify(_("Cannot reach server"), error=True)
            return

        api.cache_set(key, items)
        render(items)

    def watch_next_episode(item: dict):
        eps = (item.get("episodes_watched") or 0) + 1
        payload = {"episodes_watched": eps}
        if item.get("status") in ("want_to_watch", "paused"):
            payload["status"] = "watching"
        # finished the show? mark completed
        if item.get("total_episodes") and eps >= item["total_episodes"]:
            payload["status"] = "completed"
        try:
            api.update_media(item["id"], payload)
        except ApiError as err:
            notify(err.detail, error=True)
            return
        refresh()

    def media_card(item: dict) -> ft.Card:
        info_parts = []
        if item.get("year"):
            info_parts.append(str(item["year"]))
        if item["media_type"] == "tv_show":
            eps = item.get("episodes_watched") or 0
            total = item.get("total_episodes")
            info_parts.append(
                _("{eps}/{total} eps").format(eps=eps, total=total) if total else _("{eps} eps").format(eps=eps)
            )
        if item.get("rating"):
            info_parts.append(f"★ {item['rating']}/10")

        def toggle_favorite(e, it=item):
            try:
                api.update_media(it["id"], {"is_favorite": not it.get("is_favorite")})
            except ApiError as err:
                notify(err.detail, error=True)
                return
            refresh()

        menu_items = [
            ft.PopupMenuItem(
                icon=ft.Icons.FAVORITE if not item.get("is_favorite") else ft.Icons.HEART_BROKEN,
                text=_("Unfavorite") if item.get("is_favorite") else _("Favorite"),
                on_click=toggle_favorite,
            ),
            ft.PopupMenuItem(
                icon=ft.Icons.EDIT_OUTLINED, text=_("Edit"), on_click=lambda e, it=item: open_notes_dialog(it)
            ),
        ]
        if item.get("url"):
            menu_items.append(
                ft.PopupMenuItem(
                    icon=ft.Icons.OPEN_IN_NEW, text=_("Open link"), on_click=lambda e, u=item["url"]: page.launch_url(u)
                )
            )
        menu_items.append(
            ft.PopupMenuItem(
                icon=ft.Icons.DELETE_OUTLINE, text=_("Delete"), on_click=lambda e, it=item: confirm_delete(it)
            )
        )

        trailing_controls = []
        if item["media_type"] == "tv_show" and item.get("status") not in ("completed", "dropped"):
            trailing_controls.append(
                ft.IconButton(
                    ft.Icons.PLUS_ONE,
                    tooltip=_("Watched next episode"),
                    icon_color=ft.Colors.PRIMARY,
                    on_click=lambda e, it=item: watch_next_episode(it),
                )
            )
        trailing_controls.append(ft.PopupMenuButton(items=menu_items))

        leading = poster_image(api, item.get("poster_url"), TYPE_ICONS.get(item["media_type"], ft.Icons.APPS))

        def open_detail(e, it=item):
            page.session.set("title_ctx", {"item_id": it["id"], "back": "/library"})
            page.go("/title")

        accent_key = STATUS_ACCENTS.get(item["status"])
        status_color = accents(page)[accent_key] if accent_key else ft.Colors.ON_SURFACE_VARIANT
        title_row = ft.Row(
            [
                ft.Text(
                    item["title"],
                    weight=ft.FontWeight.W_500,
                    expand=True,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                ft.Icon(ft.Icons.FAVORITE, size=14, color=ft.Colors.ERROR)
                if item.get("is_favorite")
                else ft.Container(),
            ],
            spacing=6,
        )
        subtitle_controls = [
            ft.Row(
                [
                    ft.Container(width=8, height=8, border_radius=4, bgcolor=status_color),
                    ft.Text(_(status_label(item["media_type"], item["status"])), size=12, color=status_color),
                    ft.Text(" · ".join(info_parts), size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                ],
                spacing=6,
            ),
        ]
        if item["media_type"] == "tv_show" and item.get("total_episodes"):
            progress = min(1.0, (item.get("episodes_watched") or 0) / item["total_episodes"])
            subtitle_controls.append(
                ft.Container(
                    content=ft.ProgressBar(
                        value=progress, color=status_color, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST
                    ),
                    height=5,
                    border_radius=3,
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
                notify(err.detail, error=True)
                return
            refresh()

        dialog = ft.AlertDialog(
            title=ft.Text(_('Delete "{title}"?').format(title=item["title"])),
            actions=[
                ft.IconButton(ft.Icons.CLOSE, tooltip=_("Cancel"), on_click=lambda e: page.close(dialog)),
                ft.IconButton(
                    ft.Icons.DELETE_FOREVER, icon_color=ft.Colors.ERROR, tooltip=_("Delete"), on_click=do_delete
                ),
            ],
        )
        page.open(dialog)

    # ---------- edit dialog (existing items: only notes + url have no other affordance) ----------

    def open_notes_dialog(item: dict):
        notes_tf = ft.TextField(label=_("Notes"), value=item.get("notes") or "", multiline=True)
        url_tf = ft.TextField(label=_("URL (YouTube link etc.)"), value=item.get("url") or "")
        error_text = ft.Text(color=ft.Colors.ERROR, visible=False)

        def save(e):
            payload = {
                "notes": (notes_tf.value or "").strip() or None,
                "url": (url_tf.value or "").strip() or None,
            }
            try:
                api.update_media(item["id"], payload)
            except ApiError as err:
                set_field_error(page, error_text, err.detail)
                return
            page.close(dialog)
            refresh()

        dialog = ft.AlertDialog(
            title=ft.Text(_('Edit "{title}"').format(title=item["title"])),
            content=ft.Column([notes_tf, url_tf, error_text], tight=True, width=420),
            actions=[
                ft.IconButton(ft.Icons.CLOSE, tooltip=_("Cancel"), on_click=lambda e: page.close(dialog)),
                ft.IconButton(ft.Icons.CHECK, tooltip=_("Save"), on_click=save),
            ],
        )
        page.open(dialog)

    # ---------- add dialog (new items only: title/type/catalog search are set once here) ----------

    def open_add_dialog():
        # catalog metadata filled by picking a search result (TMDB for films/shows, Open Library for books)
        meta = {
            "poster_url": None,
            "tmdb_id": None,
            "runtime_minutes": None,
            "total_episodes": None,
            "genres": None,
            "author": None,
            "page_count": None,
        }

        def on_type_change(e=None):
            tmdb_row.visible = type_dd.value in ("film", "tv_show", "book")
            yt_row.visible = type_dd.value == "youtube"
            tmdb_results.visible = False
            status_dd.options = [ft.dropdown.Option(v, _(lbl)) for v, lbl in status_options(type_dd.value)]
            page.update()

        type_dd = ft.Dropdown(
            label=_("Type"),
            value="film",
            options=[
                ft.dropdown.Option("film", _("Film")),
                ft.dropdown.Option("tv_show", _("TV Show")),
                ft.dropdown.Option("book", _("Book")),
                ft.dropdown.Option("youtube", _("YouTube video")),
            ],
            on_change=on_type_change,
        )
        title_tf = ft.TextField(label=_("Title"), value="")

        # ----- catalog auto-fill -----
        tmdb_query = ft.TextField(
            label=_("Search the catalog"),
            hint_text=_("Type a title, pick a result to auto-fill"),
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
                    # metadata is optional; keep whatever we have
                    _log.warning("could not auto-fill TMDB details", exc_info=True)
            tmdb_results.visible = False
            page.update()

        def run_tmdb_search():
            query = (tmdb_query.value or "").strip() or (title_tf.value or "").strip()
            if not query:
                return
            try:
                results = api.books_search(query) if type_dd.value == "book" else api.tmdb_search(query, type_dd.value)
            except ApiError as err:
                set_field_error(page, error_text, err.detail)
                return
            error_text.visible = False
            api.prefetch_posters([r.get("poster_url") for r in results], size="w92")

            def result_tile(r: dict) -> ft.ListTile:
                return ft.ListTile(
                    dense=True,
                    leading=poster_image(
                        api, r.get("poster_url"), ft.Icons.IMAGE_NOT_SUPPORTED, width=32, height=48, border_radius=4
                    ),
                    title=ft.Text(f"{r['title']}" + (f" ({r['year']})" if r.get("year") else "")),
                    subtitle=ft.Text(r.get("author") or r.get("overview") or "", max_lines=2),
                    on_click=lambda e, res=r: pick_result(res),
                )

            tmdb_results.controls = [result_tile(r) for r in results] or [ft.ListTile(title=ft.Text(_("No results")))]
            tmdb_results.visible = True
            page.update()

        tmdb_row = ft.Row(
            [
                tmdb_query,
                ft.IconButton(
                    ft.Icons.TRAVEL_EXPLORE, tooltip=_("Search the catalog"), on_click=lambda e: run_tmdb_search()
                ),
            ],
            visible=True,
        )

        # ----- youtube auto-fill -----
        def fetch_youtube(e=None):
            url = (url_tf.value or "").strip()
            if not url:
                set_field_error(page, error_text, _("Paste a YouTube URL first"))
                return
            try:
                info = api.youtube_resolve(url)
            except ApiError as err:
                set_field_error(page, error_text, err.detail)
                return
            error_text.visible = False
            title_tf.value = info["title"]
            url_tf.value = info["url"]
            meta["poster_url"] = info.get("thumbnail_url")
            if info.get("channel"):
                meta["author"] = info["channel"]
            page.update()

        yt_row = ft.Row(
            [ft.IconButton(ft.Icons.SMART_DISPLAY, tooltip=_("Fetch video info"), on_click=fetch_youtube)],
            visible=False,
        )

        year_tf = ft.TextField(
            label=_("Year"),
            value="",
            width=120,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        url_tf = ft.TextField(label=_("URL (YouTube link etc.)"), value="")
        status_dd = ft.Dropdown(
            label=_("Status"),
            value="want_to_watch",
            options=[ft.dropdown.Option(v, _(lbl)) for v, lbl in status_options("film")],
        )
        rating_dd = ft.Dropdown(
            label=_("Rating"),
            value=None,
            options=[ft.dropdown.Option(str(i), f"{i}/10") for i in range(1, 11)],
            width=120,
        )
        episodes_tf = ft.TextField(
            label=_("Episodes watched"),
            value="",
            width=160,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        notes_tf = ft.TextField(label=_("Notes"), value="", multiline=True)
        error_text = ft.Text(color=ft.Colors.ERROR, visible=False)

        def parse_int(tf: ft.TextField) -> int | None:
            value = (tf.value or "").strip()
            return int(value) if value.isdigit() else None

        def save(e):
            if not (title_tf.value or "").strip():
                set_field_error(page, error_text, _("Title is required"))
                return
            payload = {
                "media_type": type_dd.value,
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
                api.create_media(payload)
            except ApiError as err:
                set_field_error(page, error_text, err.detail)
                return
            page.close(dialog)
            refresh()

        dialog = ft.AlertDialog(
            title=ft.Text(_("Add media")),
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
                ft.IconButton(ft.Icons.CLOSE, tooltip=_("Cancel"), on_click=lambda e: page.close(dialog)),
                ft.IconButton(ft.Icons.CHECK, tooltip=_("Save"), on_click=save),
            ],
        )
        page.open(dialog)

    # ---------- layout ----------

    def on_tab_change(e: ft.ControlEvent):
        selected_type[0] = MEDIA_TYPES[e.control.selected_index][0]
        refresh()

    tabs = ft.Container(
        content=ft.Tabs(
            selected_index=0,
            on_change=on_tab_change,
            tabs=[ft.Tab(text=_(label), icon=icon) for _value, label, icon in MEDIA_TYPES],
        ),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
    )

    # ---------- status filter chips ----------

    status_chips_holder = build_status_chip_bar(
        page, selected_status, lambda v: page.run_thread(refresh), media_type=selected_type[0]
    )

    bell_btn = ft.IconButton(
        ft.Icons.NOTIFICATIONS_NONE,
        tooltip=_("Notifications"),
        on_click=lambda e: page.go("/notifications"),
    )

    def update_bell():
        try:
            count = api.unread_count()
        except Exception:
            # the bell just keeps its previous state
            _log.warning("could not fetch unread count", exc_info=True)
            return
        bell_btn.icon = ft.Icons.NOTIFICATIONS_ACTIVE if count else ft.Icons.NOTIFICATIONS_NONE
        bell_btn.icon_color = ft.Colors.PRIMARY if count else None
        bell_btn.badge = str(count) if count else None
        page.update()

    fav_filter_btn = ft.IconButton(ft.Icons.FAVORITE_BORDER, tooltip=_("Show favorites only"))

    def toggle_fav_filter(e):
        favorites_only[0] = not favorites_only[0]
        fav_filter_btn.icon = ft.Icons.FAVORITE if favorites_only[0] else ft.Icons.FAVORITE_BORDER
        fav_filter_btn.icon_color = ft.Colors.ERROR if favorites_only[0] else None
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
        floating_action_button=ft.FloatingActionButton(icon=ft.Icons.ADD, on_click=lambda e: open_add_dialog()),
        controls=[
            ft.Row([search_field, ft.IconButton(ft.Icons.REFRESH, on_click=lambda e: refresh())]),
            tabs,
            ft.Container(height=4),
            status_chips_holder,
            items_column,
        ],
    )

    items_column.controls = [loading_row()]
    page.run_thread(refresh)
    page.run_thread(update_bell)
    return view
