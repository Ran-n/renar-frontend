#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.242827
Revised: 2026/07/17 23:13:49.174303

Explore view: trending/popular films & shows (TMDB) and books (Open Library), one-tap add.
"""

import logging
import threading
from concurrent.futures import ThreadPoolExecutor

import flet as ft

from api_client import ApiClient, ApiError
from i18n import get_lang, tr
from views.lazy_list import fill_chunked
from views.nav import build_navbar
from views.ui import handle_401, home_button, make_notifier, poster_image

_log = logging.getLogger(__name__)

# book/youtube tabs hidden for now (scope narrowed to tv/movies); keep the
# indices below so the underlying fetch/render logic doesn't need touching
MEDIA_TYPE_TAB_INDEX = {"all": 0, "film": 1, "tv_show": 2, "book": 3, "youtube": 4}


def explore_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    # a search started from Library (via the "Search Explore" prompt) arrives
    # here with a pending query and type filter to pick up where it left off
    explore_ctx = page.session.store.get("explore_ctx") or {}
    page.session.store.set("explore_ctx", None)  # one-shot: consumed here, not replayed on a later visit
    initial_media_type = explore_ctx.get("media_type", "all")
    # youtube is two-stage: search channels, then browse one channel's videos
    state = {
        "media_type": initial_media_type,
        "feed": "trending",
        "library_keys": set(),
        "library_keys_loaded": False,
        "yt_channel": None,
        "yt_next_page": None,
    }
    grid = ft.GridView(expand=True, max_extent=150, child_aspect_ratio=0.52, spacing=10, run_spacing=10)
    loading = ft.ProgressRing(visible=False)
    load_more_row = ft.Row([], alignment=ft.MainAxisAlignment.CENTER, visible=False)
    empty_hint = ft.Container(
        content=ft.Text("", size=14, color=ft.Colors.OUTLINE),
        alignment=ft.Alignment.CENTER,
        padding=40,
        visible=False,
    )

    # debounced so a fast typist doesn't fire a request per keystroke;
    # each keystroke cancels the previous pending search and reschedules it
    search_debounce = {"timer": None}

    def on_search_change(e):
        if search_debounce["timer"] is not None:
            search_debounce["timer"].cancel()
        timer = threading.Timer(0.4, lambda: page.run_thread(load))
        search_debounce["timer"] = timer
        timer.start()

    search_field = ft.TextField(
        hint_text=_("Search YouTube channels…")
        if initial_media_type == "youtube"
        else _("Search films, shows & books…"),
        value=explore_ctx.get("query") or "",
        prefix_icon=ft.Icons.SEARCH,
        expand=True,
        border_radius=24,
        dense=True,
        on_change=on_search_change,
        on_submit=lambda e: page.run_thread(load),
    )
    channel_title_text = ft.Text(
        size=16, weight=ft.FontWeight.BOLD, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, expand=True
    )
    channel_header = ft.Row(
        [
            ft.IconButton(ft.Icons.ARROW_BACK, tooltip=_("Back to channel search")),
            channel_title_text,
        ],
        visible=False,
    )

    notify = make_notifier(page)

    def item_key(r: dict, media_type: str | None = None) -> tuple:
        # tmdb_id uniquely identifies films/shows; youtube videos and books
        # have none, so fall back to a url/title+author heuristic instead.
        mt = media_type or r.get("media_type")
        tmdb_id = r.get("tmdb_id")
        if tmdb_id:
            return (mt, "tmdb", tmdb_id)
        if mt == "youtube":
            return (mt, "url", (r.get("url") or "").strip().lower())
        title = (r.get("title") or "").strip().lower()
        author = (r.get("author") or "").strip().lower()
        return (mt, "title", title, author)

    def video_year(r: dict) -> int | None:
        # youtube results carry publishedAt instead of a plain year field
        published_year = (r.get("published_at") or "")[:4]
        return int(published_year) if published_year.isdigit() else None

    def add_item(r: dict, btn: ft.IconButton | None = None):
        media_type = r.get("media_type", state["media_type"])
        payload = {
            "media_type": media_type,
            "title": r["title"],
            "year": r.get("year") or video_year(r),
            "poster_url": r.get("poster_url") or r.get("thumbnail_url"),
            "tmdb_id": r.get("tmdb_id"),
            "author": r.get("author") or r.get("channel"),
            "page_count": r.get("pages"),
            "url": r.get("url"),
            "status": "want_to_watch",
        }
        try:
            if r.get("tmdb_id"):
                details = api.tmdb_details(media_type, r["tmdb_id"], language=get_lang(page))
                payload.update({
                    "runtime_minutes": details.get("runtime_minutes"),
                    "total_episodes": details.get("total_episodes"),
                    "genres": details.get("genres"),
                })
            api.create_media(payload)
            notify(_('Added "{title}" to your library').format(title=r["title"]))
            state["library_keys"].add(item_key(r, media_type))
            if btn is not None:
                btn.icon = ft.Icons.CHECK_CIRCLE
                btn.icon_color = ft.Colors.PRIMARY
                btn.tooltip = _("Already in your library")
                btn.disabled = True
                btn.on_click = None
                page.update()
        except ApiError as err:
            notify(err.detail, error=True)
        except Exception:
            notify(_("Cannot reach server"), error=True)

    def result_card(r: dict) -> ft.Container:
        poster = poster_image(
            api,
            r.get("poster_url"),
            ft.Icons.IMAGE_NOT_SUPPORTED,
            width=None,
            height=None,
            size="w342",
            border_radius=8,
            icon_size=40,
            expand=True,
        )
        rating_badge = (
            ft.Text(f"★ {r['vote_average']}", size=11, color=ft.Colors.PRIMARY)
            if r.get("vote_average")
            else ft.Text("", size=11)
        )

        media_type = r.get("media_type", state["media_type"])
        already_added = item_key(r, media_type) in state["library_keys"]
        add_button = ft.IconButton(
            ft.Icons.CHECK_CIRCLE if already_added else ft.Icons.ADD_CIRCLE_OUTLINE,
            icon_size=20,
            icon_color=ft.Colors.PRIMARY if already_added else None,
            tooltip=_("Already in your library") if already_added else _("Add to library"),
            disabled=already_added,
        )
        if not already_added:
            add_button.on_click = lambda e, res=r, btn=add_button: page.run_thread(add_item, res, btn)

        def open_catalog(e, res=r):
            page.session.store.set(
                "title_ctx",
                {
                    "catalog": res,
                    "media_type": res.get("media_type", state["media_type"]),
                    "back": "/explore",
                },
            )
            page.navigate("/title")

        return ft.Container(
            on_click=open_catalog,
            ink=True,
            border_radius=8,
            content=ft.Column(
                [
                    poster,
                    ft.Text(
                        r["title"] + (f" ({r['year']})" if r.get("year") else ""),
                        size=12,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                    ft.Row(
                        [
                            rating_badge,
                            add_button,
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                ],
                spacing=2,
            ),
        )

    def select_channel(channel: dict) -> None:
        state["yt_channel"] = channel
        state["yt_next_page"] = None
        page.run_thread(load)

    def channel_card(r: dict) -> ft.Container:
        thumb = poster_image(
            api,
            r.get("thumbnail_url"),
            ft.Icons.PERSON,
            width=None,
            height=None,
            size=None,
            border_radius=8,
            icon_size=40,
            expand=True,
        )
        return ft.Container(
            on_click=lambda e, res=r: select_channel(res),
            ink=True,
            border_radius=8,
            content=ft.Column(
                [
                    thumb,
                    ft.Text(r.get("title") or "", size=12, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                ],
                spacing=2,
            ),
        )

    def video_card(r: dict) -> ft.Container:
        media_type = "youtube"
        already_added = item_key(r, media_type) in state["library_keys"]
        add_button = ft.IconButton(
            ft.Icons.CHECK_CIRCLE if already_added else ft.Icons.ADD_CIRCLE_OUTLINE,
            icon_size=20,
            icon_color=ft.Colors.PRIMARY if already_added else None,
            tooltip=_("Already in your library") if already_added else _("Add to library"),
            disabled=already_added,
        )
        if not already_added:
            add_button.on_click = lambda e, res=r, btn=add_button: page.run_thread(add_item, res, btn)

        def open_video(e, res=r):
            page.session.store.set(
                "title_ctx",
                {
                    "catalog": {
                        **res,
                        "poster_url": res.get("thumbnail_url"),
                        "author": res.get("channel"),
                        "year": video_year(res),
                    },
                    "media_type": media_type,
                    "back": "/explore",
                },
            )
            page.navigate("/title")

        return ft.Container(
            on_click=open_video,
            ink=True,
            border_radius=8,
            content=ft.Column(
                [
                    poster_image(
                        api,
                        r.get("thumbnail_url"),
                        ft.Icons.SMART_DISPLAY,
                        width=None,
                        height=None,
                        size=None,
                        border_radius=8,
                        icon_size=40,
                        expand=True,
                    ),
                    ft.Text(r["title"], size=12, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                    ft.Row([ft.Text("", size=11), add_button], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ],
                spacing=2,
            ),
        )

    def cache_key() -> str:
        query = (search_field.value or "").strip()
        if state["media_type"] == "youtube":
            channel = state["yt_channel"]
            if channel:
                return f"explore:youtube:{channel['channel_id']}"
            return f"explore:youtube:{'search:' + query if query else 'trending'}"
        return f"explore:{state['media_type']}:{state['feed']}:{query}"

    def render(results: list[dict]) -> None:
        loading.visible = False
        if state["media_type"] == "youtube":
            if state["yt_channel"] is None:
                api.prefetch_posters([r.get("thumbnail_url") for r in results])
                grid.controls = [channel_card(r) for r in results]
                query = (search_field.value or "").strip()
                if not results:
                    empty_hint.content.value = (
                        _("Could not load trending channels")
                        if not query
                        else _('No channels found for "{query}"').format(query=query)
                    )
            else:
                api.prefetch_posters([r.get("thumbnail_url") for r in results])
                grid.controls = [video_card(r) for r in results]
                if not results:
                    empty_hint.content.value = _("No videos found on this channel")
            empty_hint.visible = not results
            load_more_row.visible = bool(state["yt_next_page"])
            page.update()
            return
        empty_hint.visible = False
        load_more_row.visible = False
        # progressive: paints the first chunk as soon as its posters are
        # ready instead of blocking on the whole batch (up to 60 for "All")
        fill_chunked(
            page,
            api,
            grid,
            results,
            result_card,
            poster_size="w342",  # match result_card's poster_image size so prefetch actually warms the cache
        )

    def _load_all(query: str) -> list[dict]:
        # "All" mixes the three catalogs client-side (the backend has no
        # combined endpoint), tagging each result with its own media_type
        # since add_item/open_catalog need it per-item, not from state.
        def fetch(media_type: str) -> list[dict]:
            if media_type == "book":
                return api.books_search(query) if query else api.books_trending()
            lang = get_lang(page)
            if query:
                return api.tmdb_search(query, media_type, language=lang)
            if state["feed"] == "trending":
                return api.tmdb_trending(media_type, language=lang)
            return api.tmdb_popular(media_type, language=lang)

        # fan the three catalog calls out in parallel instead of waiting on
        # each in turn — the "All" tab otherwise takes roughly 3x as long
        with ThreadPoolExecutor(max_workers=3) as pool:
            film, tv_show, books = pool.map(fetch, ("film", "tv_show", "book"))

        results = []
        for media_type, items in (("film", film), ("tv_show", tv_show), ("book", books)):
            for item in items:
                item["media_type"] = media_type
            results.extend(items)
        return results

    def _load_youtube(query: str) -> list[dict]:
        channel = state["yt_channel"]
        if channel is None:
            channel_header.visible = False
            search_field.visible = True
            state["yt_next_page"] = None
            if not query:
                return api.youtube_trending_channels()
            return api.youtube_search_channels(query)
        channel_header.visible = True
        channel_title_text.value = channel.get("title") or ""
        search_field.visible = False
        data = api.youtube_channel_videos(channel["channel_id"])
        state["yt_next_page"] = data.get("next_page_token")
        return data.get("videos", [])

    def back_to_channels(e=None):
        state["yt_channel"] = None
        page.run_thread(load)

    channel_header.controls[0].on_click = back_to_channels

    def load_more():
        channel = state["yt_channel"]
        if channel is None or not state["yt_next_page"]:
            return
        try:
            data = api.youtube_channel_videos(channel["channel_id"], page_token=state["yt_next_page"])
        except ApiError as err:
            notify(err.detail, error=True)
            return
        except Exception:
            _log.warning("could not load YouTube channel videos", exc_info=True)
            notify(_("Cannot reach server"), error=True)
            return
        state["yt_next_page"] = data.get("next_page_token")
        new_videos = data.get("videos", [])
        api.prefetch_posters([r.get("thumbnail_url") for r in new_videos])
        grid.controls.extend(video_card(r) for r in new_videos)
        load_more_row.visible = bool(state["yt_next_page"])
        page.update()

    load_more_row.controls = [
        ft.TextButton(_("Load more"), icon=ft.Icons.EXPAND_MORE, on_click=lambda e: page.run_thread(load_more))
    ]

    # newest load wins: rapid tab/feed clicks fire overlapping fetches, and
    # without this a slow stale response would repaint over a newer one
    latest = {"token": None}

    def load():
        token = latest["token"] = object()
        key = cache_key()
        cached = api.cache_get(key)
        if cached is not None:
            render(cached)  # paint the last-known results instantly, then refresh below
        else:
            loading.visible = True
            grid.controls.clear()
            page.update()
        # fetched once per view visit, not on every tab switch/search keystroke —
        # add_item() keeps it in sync afterwards, so re-fetching here would only
        # add a full-library round trip to every interaction for no benefit.
        # Done after the instant-paint above so a cold library-keys fetch
        # doesn't block the cached repaint on every Explore open. Deliberately
        # NOT followed by a repaint: a stale "already added" icon here just
        # means one tap that the backend's uq_user_title constraint rejects
        # harmlessly — not worth a second full grid rebuild (visible flicker,
        # doubles poster prefetch work) to fix a state that self-corrects the
        # moment the real fetch below completes and re-renders anyway.
        if not state["library_keys_loaded"]:
            try:
                state["library_keys"] = {item_key(m) for m in api.list_media_keys()}
                state["library_keys_loaded"] = True
            except Exception:
                _log.warning("could not load library keys for 'already added' icons", exc_info=True)
        try:
            query = (search_field.value or "").strip()
            if state["media_type"] == "youtube":
                results = _load_youtube(query)
            elif state["media_type"] == "all":
                results = _load_all(query)
            elif state["media_type"] == "book":
                results = api.books_search(query) if query else api.books_trending()
            elif query:
                results = api.tmdb_search(query, state["media_type"], language=get_lang(page))
            elif state["feed"] == "trending":
                results = api.tmdb_trending(state["media_type"], language=get_lang(page))
            else:
                results = api.tmdb_popular(state["media_type"], language=get_lang(page))
        except ApiError as err:
            if handle_401(page, api, err):
                return
            if latest["token"] is not token:
                return  # a newer click superseded this fetch
            loading.visible = False
            notify(err.detail, error=True)
            page.update()
            return
        except Exception:
            _log.warning(
                "explore fetch failed for media_type=%r feed=%r", state["media_type"], state["feed"], exc_info=True
            )
            if latest["token"] is not token:
                return
            loading.visible = False
            notify(_("Cannot reach server"), error=True)
            page.update()
            return
        changed = api.cache_set_changed(key, results)
        if latest["token"] is not token:
            return  # a newer click superseded this fetch — its own render wins
        if changed or cached is None:
            # cached is None means we never painted anything for this key yet
            # (grid was cleared to the loading state) — a concurrent duplicate
            # fetch for the same key can win the cache write first and leave
            # `changed` False, which must not skip the first-ever render.
            render(results)
        else:
            loading.visible = False
            page.update()

    def on_type_tab(e: ft.ControlEvent):
        state["media_type"] = ["all", "film", "tv_show"][e.control.selected_index]
        feed_selector.visible = state["media_type"] not in ("book", "youtube")
        search_field.hint_text = (
            _("Search YouTube channels…") if state["media_type"] == "youtube" else _("Search films, shows & books…")
        )
        if state["media_type"] != "youtube":
            state["yt_channel"] = None
            channel_header.visible = False
            search_field.visible = True
        page.run_thread(load)

    def on_feed_change(e: ft.ControlEvent):
        state["feed"] = "trending" if "trending" in e.control.selected else "popular"
        page.run_thread(load)

    type_tabs = ft.Tabs(
        length=3,
        selected_index=MEDIA_TYPE_TAB_INDEX[initial_media_type]
        if initial_media_type in ("all", "film", "tv_show")
        else 0,
        on_change=on_type_tab,
        content=ft.TabBar(
            tabs=[
                ft.Tab(label=_("All"), icon=ft.Icons.APPS),
                ft.Tab(label=_("Films"), icon=ft.Icons.MOVIE),
                ft.Tab(label=_("TV Shows"), icon=ft.Icons.TV),
                # Books/YouTube tabs hidden for now (scope narrowed to tv/movies);
                # fetch/render logic below is left intact for a cheap re-enable.
            ]
        ),
    )
    feed_selector = ft.SegmentedButton(
        selected=["trending"],
        on_change=on_feed_change,
        visible=initial_media_type not in ("book", "youtube"),
        segments=[
            ft.Segment(value="trending", label=ft.Text(_("Trending"))),
            ft.Segment(value="popular", label=ft.Text(_("Popular"))),
        ],
    )

    view = ft.View(
        route="/explore",
        appbar=ft.AppBar(leading=home_button(page, tooltip=_("Home")), title=ft.Text(_("Explore"))),
        navigation_bar=build_navbar(page, 1),
        controls=[
            ft.Container(
                content=ft.Column([search_field, channel_header], spacing=0),
                padding=ft.Padding(left=10, right=10),
            ),
            type_tabs,
            ft.Row([feed_selector, loading], alignment=ft.MainAxisAlignment.CENTER),
            empty_hint,
            grid,
            load_more_row,
        ],
    )
    page.run_thread(load)
    return view
