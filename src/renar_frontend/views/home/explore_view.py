#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.242827
Revised: 2026/12/20 00:34:11.364609

Explore view: trending/popular films & shows (the catalog), one-tap add.
"""
# File-size reason: over 500 lines until its split, planned in BACKLOG.md B38, lands.

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from branding import animated_logo
from branding.themes import themed_view
from i18n import get_lang, tr
from views.home.explore_books import (
    BOOK,
    BookFeed,
    add_payload,
    author_line,
    book_feed,
    book_key,
    books_for_all,
    fetch_ratings,
    rating_id,
)
from views.home.isbn_entry import IsbnEntry, barcode_button, open_scanned_book
from views.lazy_list import fill_chunked, update_with_row
from views.load_failure import failure_with_retry
from views.nav import build_navbar
from views.title.rating_widget import compact_rating_chip
from views.ui import api_error_message, handle_401, home_button, make_notifier, poster_image

_log = logging.getLogger(__name__)

MEDIA_TYPE_TAB_INDEX = {"all": 0, "film": 1, "tv_show": 2, BOOK: 3}
_TAB_TYPES = ["all", "film", "tv_show", BOOK]

# persisted across sessions, scoped per account like the library filters
_MEDIA_TYPE_KEY = "renar.explore.filter_media_type"
_FEED_KEY = "renar.explore.filter_feed"

# session-only (not SharedPreferences): survives this view being torn down and
# rebuilt when navigating to an item's detail page and back, so the query
# isn't lost — distinct from explore_ctx below, which is a one-shot explicit
# hand-off from Library's "Search Explore" prompt, not a same-view revisit
_SEARCH_SESSION_KEY = "explore_search_text"


def _filter_keys(user_id: int | None) -> tuple[str, str]:
    suffix = f".{user_id}" if user_id is not None else ""
    return _MEDIA_TYPE_KEY + suffix, _FEED_KEY + suffix


async def save_explore_filters(api: ApiClient, media_type: str, feed: str) -> None:
    type_key, feed_key = _filter_keys(api.user_id)
    try:
        prefs = ft.SharedPreferences()
        await prefs.set(type_key, media_type)
        await prefs.set(feed_key, feed)
    except Exception:
        # filters still apply this session; they just won't persist
        _log.warning("could not save explore filters", exc_info=True)


async def load_explore_filters(api: ApiClient) -> tuple[str | None, str | None]:
    type_key, feed_key = _filter_keys(api.user_id)
    try:
        prefs = ft.SharedPreferences()
        media_type = await prefs.get(type_key) or None
        feed = await prefs.get(feed_key) or None
    except Exception:
        _log.warning("could not read saved explore filters — using defaults", exc_info=True)
        return None, None
    return media_type, feed


@dataclass(frozen=True)
class _Ask:
    """What one Explore load asks for, read once when the load starts: the tab, the feed and the search text. The
    fetch, the cache key and the failure log all use this, never the live screen, which the reader may have moved on
    from by the time the answer comes."""

    media_type: str
    feed: str
    query: str

    @property
    def key(self) -> str:
        return f"explore:{self.media_type}:{self.feed}:{self.query}"


def _explore_context(ask: _Ask) -> str:
    """What a failed Explore fetch was asking for, for its log line: the type and the search or the feed, never the
    typed text (it is user input)."""
    asked = "search" if ask.query else ask.feed
    return f"explore {ask.media_type} {asked}"


# Size reason: over the limits until BACKLOG B38 splits it.
def explore_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0914, PLR0915 until BACKLOG B38 splits it
    _ = tr(page)
    # a search started from Library (via the "Search Explore" prompt) arrives
    # here with a pending query and type filter to pick up where it left off;
    # that explicit hand-off takes priority over the persisted filter below
    explore_ctx = page.session.store.get("explore_ctx") or {}
    page.session.store.set("explore_ctx", None)  # one-shot: consumed here, not replayed on a later visit
    ctx_media_type = explore_ctx.get("media_type")
    initial_media_type = ctx_media_type or "all"
    if explore_ctx.get("query"):
        page.session.store.set(_SEARCH_SESSION_KEY, explore_ctx["query"])
    state = {
        "media_type": initial_media_type,
        "feed": "trending",
        "library_keys": set(),
        "library_keys_loaded": False,
        # {(media_type, title_id): {"average": int, "count": int}} — Renar's
        # own community rating per result, batched once per load() instead
        # of one /media/ratings call per card.
        "renar_ratings": {},
    }
    # 0.46: under a card's picture come about 87 px of title, author and buttons, and what is left of the cell is a
    # 2:3 picture area, on a phone's three 120 px columns as on a desktop's 140 px ones
    grid = ft.GridView(expand=True, max_extent=150, child_aspect_ratio=0.46, spacing=10, run_spacing=10)
    loading = animated_logo(24, page=page)
    loading.visible = False
    empty_hint = ft.Container(
        content=ft.Text("", size=14, color=ft.Colors.ON_SURFACE_VARIANT),
        alignment=ft.Alignment.CENTER,
        padding=40,
        visible=False,
    )

    # debounced so a fast typist doesn't fire a request per keystroke;
    # each keystroke cancels the previous pending search and reschedules it
    search_debounce = {"timer": None}

    def load_if_here() -> None:
        """The debounced search: a timer that fires after the user has left Explore does nothing."""
        if page.route == "/explore":
            load()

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
        timer = threading.Timer(0.4, lambda: page.run_thread(load_if_here))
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
        page.run_thread(load)

    _initial_search_value = explore_ctx.get("query") or page.session.store.get(_SEARCH_SESSION_KEY) or ""
    clear_button = ft.IconButton(
        ft.Icons.CLOSE,
        icon_size=18,
        tooltip=_("Clear search"),
        on_click=clear_search,
        visible=bool(_initial_search_value),
    )
    search_field = ft.TextField(
        hint_text=_("Search films, shows & books…"),
        value=_initial_search_value,
        prefix_icon=ft.Icons.SEARCH,
        # prefix/suffix icon slots default to Material's 48dp minimum
        # tap-target box, which is taller than this dense field's actual
        # text row — the icon centers correctly within *that* box, but the
        # box itself isn't the same height as the text line, so the icon
        # reads as off-center relative to the hint/typed text. Zeroing the
        # min constraints lets each icon's box shrink to its own content
        # instead, so it centers against the text row itself.
        prefix_icon_size_constraints=ft.BoxConstraints(min_width=0, min_height=0),
        # suffix_icon (not suffix) so the clear button is centered in its
        # icon box the same way prefix_icon is — suffix aligns the whole
        # IconButton's box to the input's text baseline instead, and an
        # IconButton has no intrinsic baseline of its own, so Flutter falls
        # back to aligning the box's bottom edge to the baseline, pushing
        # the icon glyph visibly above the hint/typed text.
        suffix_icon=clear_button,
        suffix_icon_size_constraints=ft.BoxConstraints(min_width=0, min_height=0),
        expand=True,
        border_radius=24,
        dense=True,
        on_change=on_search_change,
        on_submit=lambda e: page.run_thread(load),
    )

    notify = make_notifier(page)

    def item_key(r: dict, media_type: str | None = None) -> tuple:
        # title_id uniquely identifies films/shows; manually-entered items
        # (no catalog match) fall back to a title heuristic instead.
        mt = media_type or r.get("media_type")
        if mt == BOOK:
            return book_key(r)
        title_id = r.get("title_id")
        if title_id:
            return (mt, "id", title_id)
        title = (r.get("title") or "").strip().lower()
        return (mt, "title", title)

    def add_item(r: dict, btn: ft.IconButton | None = None):
        media_type = r.get("media_type", state["media_type"])
        payload = add_payload(r, media_type, get_lang(page))
        try:
            if media_type != BOOK and r.get("title_id"):  # a book's add is completed by the backend
                details = api.catalog_details(r["title_id"], language=get_lang(page))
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
                update_with_row(page, btn)
        except Exception as err:
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            notify(api_error_message(err, _), error=True)
            if btn is not None:
                btn.icon = ft.Icons.ADD_CIRCLE_OUTLINE
                btn.disabled = False
                update_with_row(page, btn)

    # Size reason: over the limits until BACKLOG B38 splits it.
    def result_card(r: dict) -> ft.Container:
        media_type = r.get("media_type", state["media_type"])
        is_book = media_type == BOOK
        poster = poster_image(
            api,
            r.get("poster_url"),
            ft.Icons.IMAGE_NOT_SUPPORTED,
            width=None,
            height=None,
            # a cell is up to 150 px wide, which is 360 to 450 real pixels on a phone's screen. Open Library has no
            # cover between 180 px wide and the large one, which w500 asks for.
            size="w500" if is_book else "w342",
            border_radius=8,
            icon_size=40,
            expand=True,
            # covers come in every shape, unlike 2:3 film posters: shown whole, never cropped
            fit=ft.BoxFit.CONTAIN if is_book else ft.BoxFit.COVER,
        )
        renar_rating = state["renar_ratings"].get((media_type, rating_id(r)))
        if renar_rating:
            count = renar_rating.get("count") or 0
            tip = (
                _("Renar · 1 rating" if count == 1 else "Renar · {count} ratings").format(count=count)
                if count
                else None
            )
            rating_badge = compact_rating_chip(page, renar_rating["average"], tooltip=tip)
        else:
            rating_badge = ft.Container()

        already_added = item_key(r, media_type) in state["library_keys"]
        add_button = ft.IconButton(
            ft.Icons.CHECK_CIRCLE if already_added else ft.Icons.ADD_CIRCLE_OUTLINE,
            icon_size=20,
            icon_color=ft.Colors.PRIMARY if already_added else None,
            tooltip=_("Already in your library") if already_added else _("Add to library"),
            disabled=already_added,
        )
        if not already_added:

            def on_add_click(e, res=r, btn=add_button):
                # the button is taken on the click itself: this tap can take two sequential round trips
                # (catalog_details + create_media), and a second tap before the worker starts must not add it twice
                if btn.disabled:
                    return
                btn.disabled = True
                btn.icon = ft.Icons.HOURGLASS_EMPTY
                update_with_row(page, btn)
                page.run_thread(add_item, res, btn)

            add_button.on_click = on_add_click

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

        # a book's card names its first author where a film's card has no line of its own
        byline = (
            [
                ft.Text(
                    author, size=11, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, color=ft.Colors.ON_SURFACE_VARIANT
                )
            ]
            if is_book and (author := author_line(r))
            else []
        )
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
                    *byline,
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

    def show_hint(text: str | None) -> None:
        """What to read where the results would be, when there are none."""
        empty_hint.content = ft.Text(text or "", size=14, color=ft.Colors.ON_SURFACE_VARIANT)
        empty_hint.visible = bool(text)

    def show_failure(message: str) -> None:
        """The error where the results would be, with a "Try again" that loads them once more."""
        empty_hint.content = failure_with_retry(page, message, retry_load)
        empty_hint.visible = True

    def retry_load() -> None:
        loading.visible = True
        show_hint(None)
        grid.controls.clear()
        page.update()
        page.run_thread(load)

    def current_ask() -> _Ask:
        return _Ask(state["media_type"], state["feed"], (search_field.value or "").strip())

    def render(results: list[dict]) -> None:
        loading.visible = False
        show_hint(None if results else _("No matches found"))
        # progressive: paints the first chunk instead of blocking on the
        # whole batch (up to 60 for "All")
        fill_chunked(
            page,
            grid,
            results,
            result_card,
        )

    def _fetch_catalog(media_type: str, ask: _Ask) -> list[dict]:
        lang = get_lang(page)
        if ask.query:
            return api.catalog_search(ask.query, media_type, language=lang)
        if ask.feed == "trending":
            return api.catalog_trending(media_type, language=lang)
        return api.catalog_popular(media_type, language=lang)

    def _fetch_results(ask: _Ask) -> list[dict]:
        """The answer to one load's `ask`, whatever the screen shows by the time it comes."""
        if ask.media_type == "all":
            return _load_all(ask)
        if ask.media_type == BOOK:
            return book_feed(api, BookFeed(ask.query, ask.feed, get_lang(page)))
        return _fetch_catalog(ask.media_type, ask)

    def _load_all(ask: _Ask) -> list[dict]:
        # "All" mixes film + tv_show client-side (the backend has no
        # combined endpoint), tagging each result with its own media_type
        # since add_item/open_catalog need it per-item, not from state.
        def fetch(media_type: str) -> list[dict]:
            return _fetch_catalog(media_type, ask)

        # fan the catalog calls out in parallel instead of waiting on each
        # in turn — "All" otherwise takes roughly 2x as long
        book_spec = BookFeed(ask.query, ask.feed, get_lang(page))
        with ThreadPoolExecutor(max_workers=3) as pool:
            books_future = pool.submit(books_for_all, api, book_spec, notify_book_error)
            film, tv_show = pool.map(fetch, ("film", "tv_show"))
            books = books_future.result()

        results = []
        for media_type, items in (("film", film), ("tv_show", tv_show), (BOOK, books)):
            for item in items:
                item["media_type"] = media_type
            results.extend(items)
        return results

    def notify_book_error(err: Exception) -> None:
        message = api_error_message(err, _, context="explore books")  # logs the failure once
        if page.route == "/explore":  # the books of the "All" tab: no toast once the reader has left Explore
            notify(message, error=True)

    def _load_renar_ratings(results: list[dict], searched_type: str) -> dict:
        """{(media_type, id): {"average", "count"}} for every result that has
        an id (a title_id, a book's work id), one batched request per
        media_type present instead of one /media/ratings call per card."""
        by_type: dict[str, list] = {}
        for r in results:
            media_type = r.get("media_type", searched_type)
            ident = rating_id(r)
            if ident:
                by_type.setdefault(media_type, []).append(ident)
        ratings: dict[tuple[str, object], dict] = {}
        for media_type, idents in by_type.items():
            try:
                ratings.update(fetch_ratings(api, media_type, idents))
            except Exception:
                log_api_failure(_log, "could not load renar ratings for explore results")
        return ratings

    # newest load wins: rapid tab/feed clicks fire overlapping fetches, and
    # without this a slow stale response would repaint over a newer one
    latest = {"token": None}

    # Size reason: over the limits until BACKLOG B38 splits it.
    def load():  # noqa: C901, PLR0912, PLR0914, PLR0915 until BACKLOG B38 splits it
        token = latest["token"] = object()
        ask = current_ask()
        key = ask.key
        searched_type = ask.media_type
        cached = api.cache_get(key)
        # if the keys aren't loaded yet (fresh view, e.g. just navigated back
        # from a title page), this instant-paint necessarily renders every
        # card against an empty state["library_keys"] — every "already added"
        # badge in this paint is wrong, not just possibly stale, so the final
        # render below must not be skipped even if the catalog data itself
        # turns out unchanged.
        keys_stale_at_instant_paint = cached is not None and not state["library_keys_loaded"]
        if cached is not None:
            render(cached)  # paint the last-known results instantly, then refresh below
        else:
            loading.visible = True
            show_hint(None)
            grid.controls.clear()
            page.update()
        # fetched once per view visit, not on every tab switch/search keystroke —
        # add_item() keeps it in sync afterwards, so re-fetching here would only
        # add a full-library round trip to every interaction for no benefit.
        # Done after the instant-paint above so a cold library-keys fetch
        # doesn't block the cached repaint on every Explore open. The instant
        # paint above may have shown wrong "already added" badges (see
        # keys_stale_at_instant_paint) — that's corrected by forcing a repaint
        # below once the keys are in, rather than relying on the catalog data
        # having changed.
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
                    log_api_failure(_log, "could not load library keys for 'already added' icons")

            key_load_thread = threading.Thread(target=_load_keys, daemon=True)
            key_load_thread.start()
        try:
            results = _fetch_results(ask)
        except Exception as err:
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            # The catalog fetch itself failed, but the instant-paint above may
            # still be showing wrong "already added" badges from an empty/
            # stale library_keys — wait for the key fetch and repaint the
            # already-cached results with the corrected keys before giving up,
            # instead of leaving those badges wrong for the rest of this visit.
            message = api_error_message(err, _, context=_explore_context(ask))  # logs it once
            if key_load_thread is not None:
                key_load_thread.join()
            if latest["token"] is not token:
                return  # a newer click superseded this fetch
            loading.visible = False
            if cached is None:
                show_failure(message)  # nothing on screen: the error is the notice, with its retry
            elif page.route == "/explore":
                notify(message, error=True)  # the results on screen stay; no toast once the reader has left Explore
            if keys_stale_at_instant_paint and cached is not None:
                render(cached)
            else:
                page.update()
            return
        ratings: dict = {}
        renar_ratings_thread = threading.Thread(
            target=lambda: ratings.update(_load_renar_ratings(results, searched_type)), daemon=True
        )
        renar_ratings_thread.start()
        if key_load_thread is not None:
            key_load_thread.join()  # so result_card's "already added" check sees it
        renar_ratings_thread.join()  # so result_card's badge picks the Renar rating over the catalog's score
        if latest["token"] is not token:
            return  # a newer click superseded this fetch — its own render wins, and this answer never reaches the cache
        changed = api.cache_set_changed(key, results)
        # merged only now, and never in place of the others': cards still
        # being built on scroll read it, and a superseded search must not
        # take the ratings away from the one on screen
        state["renar_ratings"].update(ratings)
        if changed or cached is None or keys_stale_at_instant_paint:
            # cached is None means we never painted anything for this key yet
            # (grid was cleared to the loading state) — a concurrent duplicate
            # fetch for the same key can win the cache write first and leave
            # `changed` False, which must not skip the first-ever render.
            # keys_stale_at_instant_paint means the instant paint above used
            # an empty/incomplete library_keys — that paint must always be
            # corrected regardless of whether the catalog data changed.
            render(results)
        else:
            loading.visible = False
            page.update()

    def persist_filters():
        page.run_task(save_explore_filters, api, state["media_type"], state["feed"])

    # set by a tab or feed tap: the saved filters, read in the background, must not replace that choice
    filters_touched = {"value": False}

    def on_type_tab(e: ft.ControlEvent):
        filters_touched["value"] = True
        state["media_type"] = _TAB_TYPES[e.control.selected_index]
        feed_selector.visible = True
        isbn_toggle.visible = state["media_type"] == BOOK
        isbn_panel.visible = isbn_panel.visible and isbn_toggle.visible  # its button is gone on the other tabs
        persist_filters()
        page.run_thread(load)

    def on_feed_change(e: ft.ControlEvent):
        filters_touched["value"] = True
        state["feed"] = "trending" if "trending" in e.control.selected else "popular"
        persist_filters()
        page.run_thread(load)

    type_tabs = ft.Tabs(
        length=len(_TAB_TYPES),
        selected_index=MEDIA_TYPE_TAB_INDEX.get(initial_media_type, 0),
        on_change=on_type_tab,
        content=ft.TabBar(
            tabs=[
                ft.Tab(label=_("All"), icon=ft.Icons.APPS),
                ft.Tab(label=_("Films"), icon=ft.Icons.MOVIE),
                ft.Tab(label=_("TV Shows"), icon=ft.Icons.TV),
                ft.Tab(label=_("Books"), icon=ft.Icons.MENU_BOOK),
            ]
        ),
    )
    isbn_entry = IsbnEntry(
        page,
        api,
        on_found=lambda card: open_scanned_book(page, card),
        on_search_title=lambda: page.run_task(search_field.focus),
    )
    isbn_panel = ft.Container(
        content=isbn_entry.control(),
        padding=ft.Padding(left=10, right=10),
        visible=False,
    )
    isbn_toggle = barcode_button(page, isbn_entry, isbn_panel)
    isbn_toggle.visible = state["media_type"] == BOOK
    feed_selector = ft.SegmentedButton(
        selected=["trending"],
        on_change=on_feed_change,
        segments=[
            ft.Segment(value="trending", label=ft.Text(_("Trending"))),
            ft.Segment(value="popular", label=ft.Text(_("Popular"))),
        ],
    )

    view = themed_view(
        page,
        route="/explore",
        appbar=ft.AppBar(leading=home_button(page, tooltip=_("Home")), title=ft.Text(_("Explore"))),
        navigation_bar=build_navbar(page, 1),
        controls=[
            ft.Container(
                content=search_field,
                padding=ft.Padding(left=10, right=10),
            ),
            type_tabs,
            ft.Row([feed_selector, loading, isbn_toggle], alignment=ft.MainAxisAlignment.CENTER),
            isbn_panel,
            empty_hint,
            grid,
        ],
    )

    async def load_and_apply_filters():
        # a query/type hand-off from Library wins outright; otherwise restore
        # the last filters used on this account before the first fetch, to
        # avoid a flash of "All"/"Trending" before the saved filter kicks in
        if ctx_media_type is None:
            media_type, feed = await load_explore_filters(api)
            if filters_touched["value"]:
                return  # the reader's tap already loaded with its own filters
            if media_type not in MEDIA_TYPE_TAB_INDEX:
                media_type = "all"
            if feed not in {"trending", "popular"}:
                feed = "trending"
            state["media_type"] = media_type
            isbn_toggle.visible = media_type == BOOK
            state["feed"] = feed
            type_tabs.selected_index = MEDIA_TYPE_TAB_INDEX[media_type]
            feed_selector.selected = [feed]
            page.update()
        page.run_thread(load)

    page.run_task(load_and_apply_filters)
    return view
