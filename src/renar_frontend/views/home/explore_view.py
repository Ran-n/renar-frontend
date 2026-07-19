#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.242827
Revised: 2026/07/19 03:43:55.633458

Explore view: trending/popular films & shows (TMDB), one-tap add.
"""

import logging
import threading
from concurrent.futures import ThreadPoolExecutor

import flet as ft

from api_client import ApiClient, ApiError
from branding import animated_logo
from i18n import get_lang, tr
from views.lazy_list import fill_chunked
from views.nav import build_navbar
from views.ui import handle_401, home_button, make_notifier, poster_image

_log = logging.getLogger(__name__)

MEDIA_TYPE_TAB_INDEX = {"all": 0, "film": 1, "tv_show": 2}


def explore_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    # a search started from Library (via the "Search Explore" prompt) arrives
    # here with a pending query and type filter to pick up where it left off
    explore_ctx = page.session.store.get("explore_ctx") or {}
    page.session.store.set("explore_ctx", None)  # one-shot: consumed here, not replayed on a later visit
    initial_media_type = explore_ctx.get("media_type", "all")
    state = {
        "media_type": initial_media_type,
        "feed": "trending",
        "library_keys": set(),
        "library_keys_loaded": False,
    }
    grid = ft.GridView(expand=True, max_extent=150, child_aspect_ratio=0.52, spacing=10, run_spacing=10)
    loading = animated_logo(24, page=page)
    loading.visible = False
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
        hint_text=_("Search films & shows…"),
        value=explore_ctx.get("query") or "",
        prefix_icon=ft.Icons.SEARCH,
        expand=True,
        border_radius=24,
        dense=True,
        on_change=on_search_change,
        on_submit=lambda e: page.run_thread(load),
    )

    notify = make_notifier(page)

    def item_key(r: dict, media_type: str | None = None) -> tuple:
        # tmdb_id uniquely identifies films/shows; manually-entered items
        # (no tmdb match) fall back to a title heuristic instead.
        mt = media_type or r.get("media_type")
        tmdb_id = r.get("tmdb_id")
        if tmdb_id:
            return (mt, "tmdb", tmdb_id)
        title = (r.get("title") or "").strip().lower()
        return (mt, "title", title)

    def add_item(r: dict, btn: ft.IconButton | None = None):
        media_type = r.get("media_type", state["media_type"])
        payload = {
            "media_type": media_type,
            "title": r["title"],
            "year": r.get("year"),
            "poster_url": r.get("poster_url"),
            "tmdb_id": r.get("tmdb_id"),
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
            # grid cells are ~150px wide (GridView max_extent=150 above);
            # w342 (~40KB) was ~2.3x the pixels ever displayed here, and that
            # excess is paid by every card in the grid on every cold load.
            # w154 (~10KB) is the closest TMDB poster bucket to the actual
            # cell size.
            size="w154",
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
                # without this the Column shrink-wraps each child to its own
                # width, so the poster's width=None Container never gets a
                # tight width constraint and floats at its intrinsic size
                # inside the grid cell instead of filling it
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
        )

    def cache_key() -> str:
        query = (search_field.value or "").strip()
        return f"explore:{state['media_type']}:{state['feed']}:{query}"

    def render(results: list[dict]) -> None:
        loading.visible = False
        empty_hint.visible = False
        # progressive: paints the first chunk instead of blocking on the
        # whole batch (up to 60 for "All")
        fill_chunked(
            page,
            grid,
            results,
            result_card,
        )

    def _load_all(query: str) -> list[dict]:
        # "All" mixes film + tv_show client-side (the backend has no
        # combined endpoint), tagging each result with its own media_type
        # since add_item/open_catalog need it per-item, not from state.
        def fetch(media_type: str) -> list[dict]:
            lang = get_lang(page)
            if query:
                return api.tmdb_search(query, media_type, language=lang)
            if state["feed"] == "trending":
                return api.tmdb_trending(media_type, language=lang)
            return api.tmdb_popular(media_type, language=lang)

        # fan the two catalog calls out in parallel instead of waiting on
        # each in turn — "All" otherwise takes roughly 2x as long
        with ThreadPoolExecutor(max_workers=2) as pool:
            film, tv_show = pool.map(fetch, ("film", "tv_show"))

        results = []
        for media_type, items in (("film", film), ("tv_show", tv_show)):
            for item in items:
                item["media_type"] = media_type
            results.extend(items)
        return results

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
        # Run alongside the catalog fetch below (not before it) — the two
        # calls hit unrelated endpoints, so waiting on one before starting
        # the other only added a full extra round trip to the very first
        # Explore visit of the session.
        key_load_thread = None
        if not state["library_keys_loaded"]:

            def _load_keys() -> None:
                try:
                    state["library_keys"] = {item_key(m) for m in api.list_media_keys()}
                    state["library_keys_loaded"] = True
                except Exception:
                    _log.warning("could not load library keys for 'already added' icons", exc_info=True)

            key_load_thread = threading.Thread(target=_load_keys, daemon=True)
            key_load_thread.start()
        try:
            query = (search_field.value or "").strip()
            if state["media_type"] == "all":
                results = _load_all(query)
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
        if key_load_thread is not None:
            key_load_thread.join()  # so result_card's "already added" check sees it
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
        feed_selector.visible = True
        page.run_thread(load)

    def on_feed_change(e: ft.ControlEvent):
        state["feed"] = "trending" if "trending" in e.control.selected else "popular"
        page.run_thread(load)

    type_tabs = ft.Tabs(
        length=3,
        selected_index=MEDIA_TYPE_TAB_INDEX.get(initial_media_type, 0),
        on_change=on_type_tab,
        content=ft.TabBar(
            tabs=[
                ft.Tab(label=_("All"), icon=ft.Icons.APPS),
                ft.Tab(label=_("Films"), icon=ft.Icons.MOVIE),
                ft.Tab(label=_("TV Shows"), icon=ft.Icons.TV),
            ]
        ),
    )
    feed_selector = ft.SegmentedButton(
        selected=["trending"],
        on_change=on_feed_change,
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
                content=search_field,
                padding=ft.Padding(left=10, right=10),
            ),
            type_tabs,
            ft.Row([feed_selector, loading], alignment=ft.MainAxisAlignment.CENTER),
            empty_hint,
            grid,
        ],
    )
    page.run_thread(load)
    return view
