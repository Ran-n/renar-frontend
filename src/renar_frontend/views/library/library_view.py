#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.511743
Revised: 2026/12/14 18:43:18.725990

Library view: browse, filter, add, edit and delete saved media.
"""
# File-size reason: over 500 lines until its split, planned in BACKLOG.md B38, lands.

import logging
import threading
import time

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from api_params import MediaQuery
from book_labels import kind_label, library_page_label, progress_fraction
from branding import animated_logo, needs_halo
from branding.text_colors import text_accent, text_error
from branding.themes import DEFAULT_EPISODE_LABEL_STYLE, accents, format_episode_label, themed_view
from i18n import TitleNames, get_lang, get_title_names, tr
from media_labels import STATUS_TRANSITIONS, TYPE_ICONS, allowed_statuses, show_facts, status_label
from share import share_title_card
from share_title_cards import TitleCard
from views.lazy_list import cancel_fill, fill_chunked, replace_row
from views.library.lists_view import open_add_to_list_dialog
from views.library.page_size import DEFAULT_PAGE_SIZE, effective_page_size, load_page_size
from views.load_failure import failure_with_retry
from views.nav import build_navbar
from views.next_episode import is_caught_up, mark_next_episode_watched
from views.status_chips import build_status_chip_bar
from views.ui import (
    api_error_message,
    close_dialog,
    halo_style,
    handle_401,
    home_button,
    make_notifier,
    open_url,
    poster_image,
    run_action,
)

_log = logging.getLogger(__name__)

# persisted across sessions, scoped per account like the language/theme prefs
_TYPE_KEY = "renar.library.filter_type"
_STATUS_KEY = "renar.library.filter_status"
_FAV_KEY = "renar.library.filter_favorites"

# session-only (not SharedPreferences): survives this view being torn down and
# rebuilt when navigating to an item's detail page and back, so the query
# isn't lost — doesn't need to outlive the app process like the filters above
_SEARCH_SESSION_KEY = "library_search_text"


def shown_title(page: ft.Page, item: dict) -> str:
    if get_title_names(page) is TitleNames.ORIGINAL and item.get("original_title"):
        return item["original_title"]
    return item.get("display_title") or item["title"]


def _filter_keys(user_id: int | None) -> tuple[str, str, str]:
    suffix = f".{user_id}" if user_id is not None else ""
    return _TYPE_KEY + suffix, _STATUS_KEY + suffix, _FAV_KEY + suffix


# Size reason: over the limits until BACKLOG B38 splits it.
async def save_library_filters(api: ApiClient, media_type: str | None, status: str | None, favorites: bool) -> None:
    type_key, status_key, fav_key = _filter_keys(api.user_id)
    try:
        prefs = ft.SharedPreferences()
        await prefs.set(type_key, media_type or "")
        await prefs.set(status_key, status or "")
        await prefs.set(fav_key, favorites)
    except Exception:
        # filters still apply this session; they just won't persist
        _log.warning("could not save library filters", exc_info=True)


async def load_library_filters(api: ApiClient) -> tuple[str | None, str | None, bool]:
    type_key, status_key, fav_key = _filter_keys(api.user_id)
    try:
        prefs = ft.SharedPreferences()
        media_type = await prefs.get(type_key) or None
        status = await prefs.get(status_key) or None
        favorites = bool(await prefs.get(fav_key))
    except Exception:
        _log.warning("could not read saved library filters — using defaults", exc_info=True)
        return None, None, False
    return media_type, status, favorites


MEDIA_TYPES = [
    (None, "All", ft.Icons.APPS),
    ("film", "Films", ft.Icons.MOVIE),
    ("tv_show", "TV Shows", ft.Icons.TV),
    ("book", "Books", ft.Icons.MENU_BOOK),
]

# accent role per status; the color comes from the active theme's palette
STATUS_ACCENTS = {
    "want_to_watch": "blue",
    "watching": "yellow",
    "paused": "gray",
    "completed": "green",
    "dropped": "red",
}


def _progress_fraction(item: dict) -> float | None:
    """The bar under a library card: a show's episodes watched or a book's pages read."""
    if item["media_type"] == "book":
        return progress_fraction(item)
    if (
        item["media_type"] == "tv_show"
        and item.get("total_episodes")
        and item.get("status") not in ("want_to_watch", "completed")
    ):
        return min(1.0, (item.get("episodes_watched") or 0) / item["total_episodes"])
    return None


def season_episode_label(item: dict, style: str, page: ft.Page) -> str | None:
    """Season/episode label in the given (already premium-gated) format —
    None when the show has no season/episode position yet (want_to_watch,
    or watched only through the coarse +1 flow before any Episode catalog
    data existed)."""
    season, episode = item.get("current_season"), item.get("current_episode")
    if season is None or episode is None:
        return None
    return format_episode_label(style, season, episode, page)


# Size reason: over the limits until BACKLOG B38 splits it.
def library_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0914, PLR0915 until BACKLOG B38 splits it
    _ = tr(page)
    # premium-gated display prefs (per-status color overrides, episode label
    # style); defaults until load_premium_prefs() completes, so the first
    # paint of a cold visit uses the free/theme defaults for one frame at most
    status_colors_state: dict[str, object] = {"colors": {}, "episode_style": DEFAULT_EPISODE_LABEL_STYLE}

    def load_premium_prefs() -> None:
        try:
            user = api.me()
            premium = bool(user.get("is_premium"))
            status_colors_state["colors"] = (user.get("status_colors") or {}) if premium else {}
            paging["size"] = effective_page_size(paging["saved"], premium)
            status_colors_state["episode_style"] = (
                user.get("episode_label_style", DEFAULT_EPISODE_LABEL_STYLE) if premium else DEFAULT_EPISODE_LABEL_STYLE
            )
        except Exception:
            log_api_failure(_log, "could not load premium display prefs — using free defaults")

    selected_type: list[str | None] = [None]  # mutable holder for closures
    # "All" by default — the in-progress-first default moved to Home, so
    # landing on Library shows the actual catalog, not a watching queue.
    selected_status: list[str | None] = [None]
    favorites_only = [False]

    # debounced so a fast typist doesn't fire a request per keystroke;
    # each keystroke cancels the previous pending search and reschedules it
    search_debounce = {"timer": None}

    def refresh_if_here() -> None:
        """The debounced search: a timer that fires after the user has left the library does nothing."""
        if page.route == "/library":
            refresh()

    def on_search_change(e):
        value = e.control.value or ""
        page.session.store.set(_SEARCH_SESSION_KEY, value)
        # Only worth offering a clear tap once there's something to clear —
        # previously this button was always visible, even against an empty
        # field with just the hint text showing.
        clear_button.visible = bool(value)
        page.update()
        if search_debounce["timer"] is not None:
            search_debounce["timer"].cancel()
        timer = threading.Timer(0.4, lambda: page.run_thread(refresh_if_here))
        timer.daemon = True  # a pending debounce must never hold the app open on quit
        search_debounce["timer"] = timer
        timer.start()

    def clear_search(e):
        if search_debounce["timer"] is not None:
            search_debounce["timer"].cancel()
        search_field.value = ""
        clear_button.visible = False
        page.session.store.set(_SEARCH_SESSION_KEY, "")
        page.update()
        page.run_thread(refresh)

    _initial_search_value = page.session.store.get(_SEARCH_SESSION_KEY) or ""
    clear_button = ft.IconButton(
        ft.Icons.CLOSE,
        icon_size=18,
        tooltip=_("Clear search"),
        on_click=clear_search,
        visible=bool(_initial_search_value),
    )
    search_field = ft.TextField(
        hint_text=_("Search your library…"),
        value=_initial_search_value,
        prefix_icon=ft.Icons.SEARCH,
        # icon size constraints + suffix_icon (not suffix) — see
        # explore_view.py's search_field for why.
        prefix_icon_size_constraints=ft.BoxConstraints(min_width=0, min_height=0),
        suffix_icon=clear_button,
        suffix_icon_size_constraints=ft.BoxConstraints(min_width=0, min_height=0),
        expand=True,
        border_radius=24,
        dense=True,
        on_change=on_search_change,
        on_submit=lambda e: page.run_thread(refresh),
    )
    # Poster grid instead of a row list: same data as before, but reads as a
    # shelf of covers rather than another "watching" list.
    items_grid = ft.GridView(
        runs_count=3,
        spacing=8,
        run_spacing=8,
        child_aspect_ratio=2 / 3,
        padding=ft.Padding(left=10, right=10, bottom=10),
        expand=True,
    )
    # overlaid rather than inserted as a grid tile, so it centers over the
    # whole viewport instead of being sized/positioned like a single poster
    loading_overlay = ft.Container(
        content=animated_logo(40, page=page),
        alignment=ft.Alignment.CENTER,
        expand=True,
        visible=False,
    )
    # like loading_overlay: overlaid rather than appended into items_grid's
    # controls, because a GridView lays out every child in a runs_count-wide
    # grid cell — a single empty-state control dropped in there gets squeezed
    # to one poster-cell's width instead of spanning the viewport.
    empty_icon = ft.Icon(ft.Icons.VIDEO_LIBRARY_OUTLINED, size=48, color=ft.Colors.ON_SURFACE_VARIANT)
    empty_title = ft.Text(_("Your library is empty"), size=16, weight=ft.FontWeight.BOLD)
    empty_subtitle = ft.Text(
        _("Explore to find movies and shows to track."),
        size=13,
        text_align=ft.TextAlign.CENTER,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )

    def clear_filters(e):
        selected_type[0] = None
        selected_status[0] = None
        favorites_only[0] = False
        search_field.value = ""
        page.session.store.set(_SEARCH_SESSION_KEY, "")
        tabs_control.selected_index = 0
        status_chips_holder.content = status_chips_holder.rerender()
        fav_filter_btn.icon = ft.Icons.FAVORITE_BORDER
        fav_filter_btn.icon_color = None
        persist_filters()
        page.update()
        page.run_thread(refresh)

    empty_action = ft.FilledTonalButton(
        _("Explore"),
        icon=ft.Icons.TRAVEL_EXPLORE,
        on_click=lambda e: page.navigate("/explore"),
    )
    empty_overlay = ft.Container(
        content=ft.Column(
            [empty_icon, empty_title, empty_subtitle, empty_action],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        alignment=ft.Alignment.CENTER,
        padding=40,
        expand=True,
        visible=False,
    )
    library_stack = ft.Stack([items_grid, loading_overlay, empty_overlay], expand=True)

    notify = make_notifier(page)

    # explore fallback: a search offers a trailing prompt to continue the
    # same query on Explore, carrying over the type filter currently active
    last_items: dict[str, list[dict]] = {"data": []}

    # the local API answers a cold library fetch fast enough that the
    # spinner could otherwise be on screen for well under one animation
    # frame — a flash, not visible motion. Pin a minimum time on screen from
    # the moment it's shown so at least a few frames of the spin are visible.
    _MIN_SPINNER_MS = 400
    _spinner_shown_at: dict[str, float | None] = {"t": None}

    def show_spinner() -> None:
        loading_overlay.visible = True
        _spinner_shown_at["t"] = time.monotonic()

    def hide_spinner() -> None:
        shown_at = _spinner_shown_at["t"]
        if shown_at is not None:
            remaining = _MIN_SPINNER_MS / 1000 - (time.monotonic() - shown_at)
            if remaining > 0:
                time.sleep(remaining)
            _spinner_shown_at["t"] = None
        loading_overlay.visible = False

    def search_text() -> str:
        """The search as the library uses it everywhere (query, cache key, render): stripped, so a space-only search
        is no search and "Dune " finds what "Dune" does."""
        return (search_field.value or "").strip()

    def cache_key() -> str:
        return f"library:{selected_type[0]}:{selected_status[0]}:{favorites_only[0]}:{search_text()}"

    def render(items: list[dict], token: object | None = None, load_more=None) -> None:
        if token is not None and latest["token"] is not token:
            return  # a newer filter/tab change superseded this render
        hide_spinner()
        last_items["data"] = items
        query = search_text()
        # a search with zero library matches still shows its "look elsewhere"
        # prompt tile in the grid, so the big empty-state overlay stays hidden
        empty_overlay.visible = not items and not query
        if empty_overlay.visible:
            filtered = bool(selected_type[0]) or bool(selected_status[0]) or favorites_only[0]
            if filtered:
                empty_icon.icon = ft.Icons.FILTER_ALT_OFF
                empty_title.value = _("No matches for this filter")
                empty_subtitle.value = _("Try a different tab, or clear the filters to see your whole library.")
                empty_action.content = _("Clear filters")
                empty_action.icon = ft.Icons.FILTER_ALT_OFF
                empty_action.on_click = clear_filters
            else:
                empty_icon.icon = ft.Icons.VIDEO_LIBRARY_OUTLINED
                empty_title.value = _("Your library is empty")
                empty_subtitle.value = _("Explore to find movies and shows to track.")
                empty_action.content = _("Explore")
                empty_action.icon = ft.Icons.TRAVEL_EXPLORE
                empty_action.on_click = lambda e: page.navigate("/explore")

        suffix = [explore_prompt_card(query)] if query else None

        fill_chunked(
            page,
            items_grid,
            items,
            media_tile,
            suffix=suffix,
            load_more=load_more,
        )

    def retry_refresh() -> None:
        cancel_fill(items_grid)  # a superseded fill must not append rows under the spinner
        items_grid.controls = []
        show_spinner()
        page.update()
        page.run_thread(refresh)

    def show_error(msg: str, cached) -> None:
        # with a cached list on screen a snackbar is enough; on a cold filter
        # the spinner must not stay behind — replace it with the error inline
        hide_spinner()
        if cached is None:
            items_grid.controls = [failure_with_retry(page, msg, retry_refresh)]
            page.update()
        elif page.route == "/library":  # the reader may have left Library while the refresh ran: no toast there
            notify(msg, error=True)

    # newest refresh wins: rapid filter/tab clicks fire overlapping fetches,
    # and without this a slow stale response would repaint over a newer one
    latest = {"token": None}

    # the fetch_more closure bound to the currently-rendered page, so a local
    # patch (apply_local_update below) can re-render without losing the
    # ability to load further pages — it's only ever (re)built by refresh()
    pagination_state: dict = {"fetch_more": None, "loaded": {"offset": 0}}

    def row_left_list() -> None:
        """One row less on the server's side too: the next page starts one
        row earlier, or a title would be skipped."""
        pagination_state["loaded"]["offset"] -= 1

    # first page paints immediately — no filter (including "All") blocks the
    # first render on the whole matching set anymore. Further pages are only
    # fetched on demand as the user scrolls (fetch_more, built per refresh,
    # guarded by fetch_lock so overlapping scroll callbacks don't double-fetch).
    # premium accounts can change it in Profile (see page_size.py); the
    # saved value is read once, before the first fetch
    paging = {"size": DEFAULT_PAGE_SIZE, "saved": None}

    def fetch_page(offset: int) -> tuple[list[dict], int]:
        """One page and the entries the server allowed on it (its plan cap)."""
        return api.list_media_page(
            MediaQuery(
                media_type=selected_type[0],
                status_filter=selected_status[0],
                search=search_text() or None,
                lang=get_lang(page),
                favorites_only=favorites_only[0],
                limit=paging["size"],
                offset=offset,
            )
        )

    # Size reason: over the limits until BACKLOG B38 splits it.
    def refresh():  # noqa: C901, PLR0915 until BACKLOG B38 splits it
        token = latest["token"] = object()
        key = cache_key()
        cached = api.cache_get(key)
        if cached is not None:
            render(list(cached), token)  # paint the last-known list instantly, then refresh below
        else:
            cancel_fill(items_grid)  # a superseded fill must not append rows under the spinner
            items_grid.controls = []  # nothing to show yet on a cold filter
            empty_overlay.visible = False  # don't show a stale empty-state under the spinner
            show_spinner()  # immediate feedback, centered over the viewport
            page.update()
        try:
            items, allowed = fetch_page(0)
        except ApiError as err:
            if handle_401(page, api, err):
                return
            if latest["token"] is not token:
                return  # a newer click superseded this fetch
            show_error(api_error_message(err, _), cached)
            return
        except Exception as err:
            if latest["token"] is not token:
                return
            show_error(api_error_message(err, _), cached)
            return

        if latest["token"] is not token:
            return  # a newer click superseded this fetch

        api.cache_set_changed(key, list(items))  # a page-1 snapshot for the instant-paint cache

        # "more" is judged against the size the server allowed, not the size
        # asked for: an app that still thinks it's premium asks for 240 and gets
        # 60, and must keep paging instead of hiding the rest of the library
        state = {"offset": len(items), "has_more": len(items) == allowed}
        fetch_lock = threading.Lock()

        def fetch_more() -> list[dict]:
            with fetch_lock:
                if not state["has_more"] or latest["token"] is not token:
                    return []
                try:
                    more, allowed_more = fetch_page(state["offset"])
                except ApiError as err:
                    if handle_401(page, api, err):  # bounces to /login on an expired session
                        return []
                    raise  # transient (server error, etc) — the lazy list logs it and a later scroll retries
                if latest["token"] is not token:
                    return []
                state["offset"] += len(more)
                state["has_more"] = len(more) == allowed_more
                return more

        # `items` is handed to fill_chunked (via render) by reference: fetch_more()
        # extends this same list in place as the user scrolls, so already-rendered
        # rows never get rebuilt — new pages just become available for the next chunk
        pagination_state["fetch_more"] = fetch_more if state["has_more"] else None
        pagination_state["loaded"] = state
        render(items, token, load_more=pagination_state["fetch_more"])

    def matches_active_filters(item: dict) -> bool:
        if selected_type[0] and item.get("media_type") != selected_type[0]:
            return False
        if selected_status[0] and item.get("status") != selected_status[0]:
            return False
        return not (favorites_only[0] and not item.get("is_favorite"))

    def apply_local_update(token: object, updated_item: dict | None) -> None:
        """Patch a single item into the already-rendered list from an
        action's own response, instead of set_status/toggle_favorite/etc.
        re-issuing a full `GET /media` just to repaint — that extra round
        trip (on top of the PATCH itself) is what made a single tap feel
        like it hung for several seconds on a slow mobile connection."""
        if latest["token"] is not token:
            return  # a filter/tab change (or a fresh refresh) already superseded this list
        if not updated_item:
            page.run_thread(refresh)  # no usable item back — fall back to a real refresh
            return
        data = last_items["data"]
        kept_at = None  # index of the item when it stays in this list
        for i, existing in enumerate(data):
            if existing.get("id") == updated_item.get("id"):
                merged = {**existing, **updated_item}
                # e.g. marking an item completed while viewing the "watching"
                # tab — the change makes it stop matching the active filter,
                # so it must drop out of view now rather than lag until the
                # next full refresh
                if matches_active_filters(merged):
                    data[i] = merged
                    kept_at = i
                else:
                    data.pop(i)
                    row_left_list()
                break
        api.cache_set_changed(cache_key(), list(data))
        # One tile changed: swap that tile alone. Re-rendering the grid for it
        # rebuilt every tile on screen and jumped back to the top.
        if kept_at is not None and replace_row(page, items_grid, kept_at, data[kept_at]):
            return
        render(data, token, load_more=pagination_state["fetch_more"])

    def remove_local(token: object, item_id: int) -> None:
        if latest["token"] is not token:
            return
        data = [it for it in last_items["data"] if it.get("id") != item_id]
        if len(data) < len(last_items["data"]):
            row_left_list()
        last_items["data"] = data
        api.cache_set_changed(cache_key(), list(data))
        render(data, token, load_more=pagination_state["fetch_more"])

    def set_status(item: dict, new_status: str):
        token = latest["token"]
        result: dict = {}
        run_action(
            page,
            api,
            lambda: result.update(item=api.update_media(item["id"], {"status": new_status})),
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=lambda: apply_local_update(token, result.get("item")),
        )

    watch_next_pending: set[int] = set()  # the shows whose "watched next episode" request is on its way

    def watch_next_episode(item: dict):
        """One tap sends one request: a tap on a show whose request is still out is dropped, not sent again."""
        if item["id"] in watch_next_pending:
            return
        token = latest["token"]
        result: dict = {}
        watch_next_pending.add(item["id"])

        def request():
            try:
                result.update(item=mark_next_episode_watched(api, item))
            finally:
                watch_next_pending.discard(item["id"])

        def marked():
            apply_local_update(token, result.get("item"))
            if is_caught_up(result.get("item") or {}):
                notify(_("That was the last episode known so far"))

        run_action(
            page,
            api,
            request,
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=marked,
        )

    def go_to_explore(query: str) -> None:
        page.session.store.set(
            "explore_ctx",
            {"query": query, "media_type": selected_type[0] or "all"},
        )
        page.navigate("/explore")

    def explore_prompt_card(query: str) -> ft.Container:
        # sized to sit in a single grid cell rather than spanning the row
        # (GridView tiles are all fixed-size — there's no "wide" cell).
        # Shaped like the poster tiles around it (same radius/bg), but framed
        # with a dashed accent border and a plain icon+caption instead of a
        # poster, so it reads as "look elsewhere" rather than a stray button
        # or a fourth (blank) result.
        gold = accents(page)["yellow"]
        caption = text_accent(page, "yellow")  # the caption is text: readable on the surface, the icon keeps gold
        return ft.Container(
            content=ft.Column(
                [
                    ft.Icon(ft.Icons.TRAVEL_EXPLORE, size=32, color=gold),
                    ft.Text(
                        _('Search Explore for "{query}"').format(query=query),
                        size=12,
                        weight=ft.FontWeight.W_600,
                        color=caption,
                        style=halo_style(caption),
                        text_align=ft.TextAlign.CENTER,
                        max_lines=3,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
                spacing=8,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            alignment=ft.Alignment.CENTER,
            padding=12,
            border_radius=10,
            border=ft.Border.all(1.5, ft.Colors.with_opacity(0.5, gold)),
            bgcolor=ft.Colors.with_opacity(0.06, gold),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            on_click=lambda e, q=query: go_to_explore(q),
            ink=True,
        )

    def open_detail(e, it: dict):
        page.session.store.set("title_ctx", {"item_id": it["id"], "back": "/library", "media_type": it["media_type"]})
        page.navigate("/title")

    # Size reason: over the limits until BACKLOG B38 splits it.
    def media_tile(item: dict) -> ft.Control:  # noqa: PLR0914, PLR0915 until BACKLOG B38 splits it
        def toggle_favorite(e, it=item):
            token = latest["token"]
            result: dict = {}
            run_action(
                page,
                api,
                lambda: result.update(item=api.update_media(it["id"], {"is_favorite": not it.get("is_favorite")})),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=lambda: apply_local_update(token, result.get("item")),
            )

        menu_items = [
            ft.PopupMenuItem(
                icon=ft.Icons.FAVORITE if not item.get("is_favorite") else ft.Icons.HEART_BROKEN,
                content=_("Unfavorite") if item.get("is_favorite") else _("Favorite"),
                on_click=toggle_favorite,
            ),
        ]
        for target_status in allowed_statuses(
            item["media_type"], item.get("show_status"), STATUS_TRANSITIONS.get(item.get("status"), [])
        ):
            menu_items.append(
                ft.PopupMenuItem(
                    icon=ft.Icons.SKIP_NEXT,
                    content=_("Mark as {status}").format(status=_(status_label(target_status, item["media_type"]))),
                    on_click=lambda e, it=item, s=target_status: set_status(it, s),
                )
            )
        if item["media_type"] == "tv_show" and item.get("status") not in ("completed", "dropped"):
            menu_items.append(
                ft.PopupMenuItem(
                    icon=ft.Icons.PLUS_ONE,
                    content=_("Watched next episode"),
                    on_click=lambda e, it=item: watch_next_episode(it),
                )
            )
        if item.get("url"):
            menu_items.append(
                ft.PopupMenuItem(
                    icon=ft.Icons.OPEN_IN_NEW,
                    content=_("Open link"),
                    on_click=lambda e, u=item["url"]: open_url(page, u),
                )
            )

        def share_item(e, it=item):
            # No aggregate (Renar-average / catalog) score is available on
            # this lightweight library row, only it["rating"], the viewer's
            # own rating: the badge shows that when they chose to share
            # their own rating (Profile), and its empty state otherwise.
            facts, status_ended = show_facts(it, _)
            card = TitleCard(
                title=shown_title(page, it),
                poster_url=it.get("poster_url"),
                backdrop_url=it.get("backdrop_url"),
                year=it.get("year"),
                kind=_(kind_label(it["media_type"])),
                extra_meta=facts,
                show_ended=status_ended,
            )
            share_title_card(page, api, card, own_rating=it.get("rating"))

        menu_items.append(
            ft.PopupMenuItem(
                icon=ft.Icons.PLAYLIST_ADD,
                content=_("Add to list…"),
                on_click=lambda e, it=item: open_add_to_list_dialog(
                    page, api, notify, it["media_type"], it.get("title_id"), shown_title(page, it)
                ),
            )
        )
        menu_items.append(
            ft.PopupMenuItem(
                icon=ft.Icons.SHARE_OUTLINED,
                content=_("Share"),
                on_click=share_item,
            )
        )
        menu_items.append(
            ft.PopupMenuItem(
                icon=ft.Icons.DELETE_OUTLINE, content=_("Remove"), on_click=lambda e, it=item: confirm_remove(it)
            )
        )

        accent_key = STATUS_ACCENTS.get(item["status"])
        default_status_color = accents(page)[accent_key] if accent_key else ft.Colors.ON_SURFACE_VARIANT
        status_color = status_colors_state["colors"].get(item["status"]) or default_status_color

        art = poster_image(
            api,
            ((item.get("edition") or {}).get("poster_url") or item.get("poster_url")),
            TYPE_ICONS.get(item["media_type"], ft.Icons.APPS),
            width=None,
            height=None,
            border_radius=0,
            size="w342",
            icon_size=32,
            expand=True,
        )

        # sub-label under the title: season×episode for a TV show mid-watch,
        # otherwise the coarse status word (Planned, Finished, ...)
        se_label = item["media_type"] == "tv_show" and season_episode_label(
            item, status_colors_state["episode_style"], page
        )
        page_label = item["media_type"] == "book" and library_page_label(item, _)
        sub_label = se_label or page_label or _(status_label(item["status"], item["media_type"]))

        bottom_stack: list[ft.Control] = [
            ft.Column(
                [
                    ft.Text(sub_label, size=10, color=ft.Colors.WHITE_70),
                    ft.Text(
                        shown_title(page, item),
                        size=12,
                        weight=ft.FontWeight.W_700,
                        color=ft.Colors.WHITE,
                        max_lines=2,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
                spacing=2,
            ),
        ]
        progress = _progress_fraction(item)
        is_finished = item["status"] == "completed"

        # a scrim behind these icons is needed regardless of the poster
        # underneath — the top-right corner sits above the gradient overlay,
        # so a bright/light poster would otherwise wash out a plain icon
        corner_scrim = lambda control: ft.Container(  # noqa: E731 until BACKLOG B38 splits it
            content=control,
            bgcolor=ft.Colors.with_opacity(0.45, ft.Colors.BLACK),
            border_radius=12,
            padding=2,
        )

        corner_top: list[ft.Control] = []
        if item.get("is_favorite"):
            corner_top.append(ft.Icon(ft.Icons.FAVORITE, size=18, color=ft.Colors.ERROR))
        corner_top.append(ft.Container(expand=True))
        corner_top.append(
            corner_scrim(
                ft.PopupMenuButton(
                    icon=ft.Icons.MORE_VERT,
                    tooltip=_("More options"),
                    icon_color=ft.Colors.WHITE,
                    icon_size=16,
                    padding=0,
                    width=20,
                    height=20,
                    size_constraints=ft.BoxConstraints(min_width=20, min_height=20),
                    items=menu_items,
                )
            )
        )

        return ft.Container(
            content=ft.Stack(
                [
                    ft.Container(content=art, top=0, left=0, right=0, bottom=0),
                    ft.Container(
                        gradient=ft.LinearGradient(
                            begin=ft.Alignment.TOP_CENTER,
                            end=ft.Alignment.BOTTOM_CENTER,
                            colors=[
                                ft.Colors.with_opacity(0, ft.Colors.BLACK),
                                ft.Colors.with_opacity(0.85, ft.Colors.BLACK),
                            ],
                            stops=[0.5, 1.0],
                        ),
                        top=0,
                        left=0,
                        right=0,
                        bottom=0,
                    ),
                    ft.Container(
                        content=ft.Row(corner_top, spacing=4),
                        top=4,
                        left=6,
                        right=4,
                    ),
                    ft.Container(
                        content=ft.Column(bottom_stack, spacing=0, tight=True),
                        left=7,
                        right=7,
                        bottom=12 if (progress is not None or is_finished) else 7,
                    ),
                    ft.Container(
                        bgcolor=status_color,
                        height=3,
                        left=0,
                        right=0,
                        bottom=0,
                        border=ft.Border(top=ft.BorderSide(1, ft.Colors.with_opacity(0.5, ft.Colors.ON_SURFACE)))
                        if needs_halo(status_color)
                        else None,
                    )
                    if is_finished
                    else ft.Container(
                        content=ft.ProgressBar(value=progress, color=status_color, bgcolor=ft.Colors.WHITE_24),
                        height=3,
                        left=0,
                        right=0,
                        bottom=0,
                        border=ft.Border(top=ft.BorderSide(1, ft.Colors.with_opacity(0.5, ft.Colors.ON_SURFACE)))
                        if needs_halo(status_color)
                        else None,
                    )
                    if progress is not None
                    else ft.Container(height=3, left=0, right=0, bottom=0),
                ],
                expand=True,
            ),
            border_radius=10,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            on_click=lambda e, it=item: open_detail(e, it),
            ink=True,
        )

    def has_logged_info(item: dict) -> bool:
        # anything beyond the bare "planned" state is something the user
        # would lose for good: a rating, watch progress, or a status other
        # than the initial want_to_watch
        return bool(item.get("rating")) or bool(item.get("episodes_watched")) or item.get("status") != "want_to_watch"

    def confirm_remove(item: dict):
        remove_btn = ft.IconButton(ft.Icons.DELETE_FOREVER, icon_color=ft.Colors.ERROR, tooltip=_("Remove"))

        def do_remove(e):
            close_dialog(page, dialog)
            token = latest["token"]
            run_action(
                page,
                api,
                lambda: api.delete_media(item["id"]),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=lambda: remove_local(token, item["id"]),
                busy_control=remove_btn,
            )

        remove_btn.on_click = do_remove
        warning = (
            _("This will also erase its logged progress and rating — this can't be undone.")
            if has_logged_info(item)
            else None
        )
        dialog = ft.AlertDialog(
            title=ft.Text(_('Remove "{title}"?').format(title=shown_title(page, item))),
            content=ft.Text(warning, color=text_error()) if warning else None,
            actions=[
                ft.IconButton(ft.Icons.CLOSE, tooltip=_("Cancel"), on_click=lambda e: close_dialog(page, dialog)),
                remove_btn,
            ],
        )
        page.show_dialog(dialog)

    # ---------- layout ----------

    def persist_filters():
        page.run_task(save_library_filters, api, selected_type[0], selected_status[0], favorites_only[0])

    def on_tab_change(e: ft.ControlEvent):
        selected_type[0] = MEDIA_TYPES[e.control.selected_index][0]
        persist_filters()
        page.run_thread(refresh)

    tabs_control = ft.Tabs(
        length=len(MEDIA_TYPES),
        selected_index=0,
        on_change=on_tab_change,
        content=ft.TabBar(tabs=[ft.Tab(label=_(label), icon=icon) for _value, label, icon in MEDIA_TYPES]),
    )
    tabs = ft.Container(content=tabs_control, clip_behavior=ft.ClipBehavior.HARD_EDGE)

    # ---------- status filter chips ----------

    def on_status_change(v: str | None) -> None:
        persist_filters()
        page.run_thread(refresh)

    status_chips_holder = build_status_chip_bar(page, selected_status, on_status_change)

    bell_btn = ft.IconButton(
        ft.Icons.NOTIFICATIONS_NONE,
        tooltip=_("Notifications"),
        on_click=lambda e: page.navigate("/notifications"),
    )

    def update_bell():
        try:
            count = api.unread_count()
        except Exception:
            # the bell just keeps its previous state
            log_api_failure(_log, "could not fetch unread count")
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
        persist_filters()
        # favorites is now filtered/paginated server-side (matches the other
        # filters), so a full page-1 round-trip is needed — still instant in
        # practice since that's a small, fast fetch
        page.run_thread(refresh)

    fav_filter_btn.on_click = toggle_fav_filter

    view = themed_view(
        page,
        route="/library",
        appbar=ft.AppBar(
            leading=home_button(page, tooltip=_("Home")),
            title=ft.Text("Renar"),
            actions=[bell_btn, fav_filter_btn],
        ),
        navigation_bar=build_navbar(page, 0),
        controls=[
            ft.Row([
                search_field,
                ft.IconButton(ft.Icons.REFRESH, tooltip=_("Refresh"), on_click=lambda e: page.run_thread(refresh)),
            ]),
            tabs,
            ft.Container(height=4),
            status_chips_holder,
            library_stack,
        ],
    )

    async def load_and_apply_filters():
        # restore the last filters used on this account, then run the first
        # fetch — avoids a flash of "All" before the saved filter kicks in
        media_type, status, favorites = await load_library_filters(api)
        paging["saved"] = await load_page_size(api)
        if media_type not in {v for v, _l, _i in MEDIA_TYPES}:
            media_type = None
        selected_type[0] = media_type
        selected_status[0] = status
        favorites_only[0] = favorites
        tabs_control.selected_index = next(i for i, (v, _l, _i) in enumerate(MEDIA_TYPES) if v == media_type)
        status_chips_holder.content = status_chips_holder.rerender()
        fav_filter_btn.icon = ft.Icons.FAVORITE if favorites else ft.Icons.FAVORITE_BORDER
        fav_filter_btn.icon_color = ft.Colors.ERROR if favorites else None
        page.update()

        def load_colors_then_refresh():
            load_premium_prefs()  # ahead of refresh() so the first paint is already correct
            refresh()

        page.run_thread(load_colors_then_refresh)

    loading_overlay.visible = True
    page.run_task(load_and_apply_filters)
    page.run_thread(update_bell)
    return view
