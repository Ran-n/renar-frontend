"""Explore view: trending/popular films & shows (TMDB) and books (Open Library), one-tap add."""
import flet as ft

from api_client import ApiClient, ApiError
from views.nav import build_navbar


def explore_view(page: ft.Page, api: ApiClient) -> ft.View:
    state = {"media_type": "film", "feed": "trending"}
    grid = ft.GridView(
        expand=True, max_extent=150, child_aspect_ratio=0.52, spacing=10, run_spacing=10
    )
    loading = ft.ProgressRing(visible=False)
    search_field = ft.TextField(
        hint_text="Search films, shows & books…", prefix_icon=ft.Icons.SEARCH, expand=True,
        border_radius=24, dense=True,
        on_submit=lambda e: page.run_thread(load),
    )

    def notify(msg: str, error: bool = False):
        page.open(ft.SnackBar(
            ft.Text(msg), bgcolor=ft.Colors.RED_400 if error else None
        ))

    def add_item(r: dict):
        payload = {
            "media_type": state["media_type"],
            "title": r["title"],
            "year": r.get("year"),
            "poster_url": r.get("poster_url"),
            "tmdb_id": r.get("tmdb_id"),
            "author": r.get("author"),
            "page_count": r.get("pages"),
            "status": "want_to_watch",
        }
        try:
            if r.get("tmdb_id"):
                details = api.tmdb_details(state["media_type"], r["tmdb_id"])
                payload.update({
                    "runtime_minutes": details.get("runtime_minutes"),
                    "total_episodes": details.get("total_episodes"),
                    "genres": details.get("genres"),
                })
            api.create_media(payload)
            notify(f'Added "{r["title"]}" to your library')
        except ApiError as err:
            notify(err.detail, error=True)
        except Exception:
            notify("Cannot reach server", error=True)

    def result_card(r: dict) -> ft.Container:
        poster_b64 = api.poster_b64(r.get("poster_url"))
        poster = (
            ft.Image(src_base64=poster_b64, fit=ft.ImageFit.COVER,
                     border_radius=8, expand=True)
            if poster_b64
            else ft.Container(
                content=ft.Icon(ft.Icons.IMAGE_NOT_SUPPORTED, size=40),
                alignment=ft.alignment.center,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                border_radius=8,
                expand=True,
            )
        )
        rating_badge = (
            ft.Text(f"★ {r['vote_average']}", size=11, color=ft.Colors.AMBER_400)
            if r.get("vote_average") else ft.Text("", size=11)
        )
        def open_catalog(e, res=r):
            page.session.set("title_ctx", {
                "catalog": res,
                "media_type": state["media_type"],
                "back": "/explore",
            })
            page.go("/title")

        return ft.Container(
            on_click=open_catalog,
            ink=True,
            border_radius=8,
            content=ft.Column(
                [
                    poster,
                    ft.Text(
                        r["title"] + (f" ({r['year']})" if r.get("year") else ""),
                        size=12, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                    ft.Row(
                        [
                            rating_badge,
                            ft.IconButton(
                                ft.Icons.ADD_CIRCLE_OUTLINE,
                                icon_size=20,
                                tooltip="Add to library",
                                on_click=lambda e, res=r: add_item(res),
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                ],
                spacing=2,
            ),
        )

    def load():
        loading.visible = True
        grid.controls.clear()
        page.update()
        try:
            query = (search_field.value or "").strip()
            if state["media_type"] == "book":
                results = api.books_search(query) if query else api.books_trending()
            elif query:
                results = api.tmdb_search(query, state["media_type"])
            elif state["feed"] == "trending":
                results = api.tmdb_trending(state["media_type"])
            else:
                results = api.tmdb_popular(state["media_type"])
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
            loading.visible = False
            notify(err.detail, error=True)
            page.update()
            return
        except Exception:
            loading.visible = False
            notify("Cannot reach server", error=True)
            page.update()
            return
        api.prefetch_posters([r.get("poster_url") for r in results])
        loading.visible = False
        grid.controls = [result_card(r) for r in results]
        page.update()

    def on_type_tab(e: ft.ControlEvent):
        state["media_type"] = ["film", "tv_show", "book"][e.control.selected_index]
        feed_selector.visible = state["media_type"] != "book"
        page.run_thread(load)

    def on_feed_change(e: ft.ControlEvent):
        state["feed"] = "trending" if "trending" in e.control.selected else "popular"
        page.run_thread(load)

    type_tabs = ft.Tabs(
        selected_index=0,
        on_change=on_type_tab,
        tabs=[
            ft.Tab(text="Films", icon=ft.Icons.MOVIE),
            ft.Tab(text="TV Shows", icon=ft.Icons.TV),
            ft.Tab(text="Books", icon=ft.Icons.MENU_BOOK),
        ],
    )
    feed_selector = ft.SegmentedButton(
        selected={"trending"},
        on_change=on_feed_change,
        segments=[
            ft.Segment(value="trending", label=ft.Text("Trending")),
            ft.Segment(value="popular", label=ft.Text("Popular")),
        ],
    )

    view = ft.View(
        route="/explore",
        appbar=ft.AppBar(title=ft.Text("Explore")),
        navigation_bar=build_navbar(page, 1),
        controls=[
            ft.Container(content=search_field, padding=ft.padding.symmetric(horizontal=10)),
            type_tabs,
            ft.Row([feed_selector, loading], alignment=ft.MainAxisAlignment.CENTER),
            grid,
        ],
    )
    page.run_thread(load)
    return view
