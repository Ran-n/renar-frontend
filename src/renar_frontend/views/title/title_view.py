#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.369515
Revised: 2026/12/20 17:57:08.195047

Unified title page: identical for every film/show, whether tracked or not.

Only the action area changes: an Add button when the title is not in your
library, your tracking controls (status, grade, episodes, favorite) when it is.
"""
# File-size reason: over 500 lines until its split, planned in BACKLOG.md B36, lands.

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from api_params import BulkEpisodes, EpisodeKey, EpisodeWrite, WatchPlaceKey
from book_labels import kind_label
from branding.text_colors import text_accent, text_primary
from branding.themes import accents, themed_view
from i18n import get_lang, tr
from media_labels import (
    active_status_options,
    episodes_text,
    format_air_date,
    is_future_episode,
    season_option_text,
    season_run_fact,
    show_facts,
    show_status_fact,
    status_options,
    upcoming_fact,
)
from share import share_episode_grid_card, share_season_card, share_title_card
from share_grid_card import GridCard
from share_title_cards import SeasonCard, TitleCard
from views.confirm_dialog import Confirmation, open_confirm_dialog
from views.lazy_list import PROGRESSIVE_FIRST, cancel_fill, fill_progressively, isolate, update_with_row
from views.library.lists_view import open_add_to_list_dialog
from views.load_failure import failure_with_retry
from views.single_action import SingleAction
from views.title.adaptations_row import NO_CATALOG_ENTRY, fill_based_on, link_slot
from views.title.bar_title import bar_title, set_bar_title
from views.title.book_page import book_page_view, is_book_context
from views.title.comments_widget import build_comments
from views.title.episode_grid import SOURCE_OWN, SOURCE_RENAR, SOURCE_TMDB, load_episode_grid
from views.title.episode_state import watched_index
from views.title.image_pickers import open_backdrop_picker, open_poster_picker
from views.title.mark_earlier_dialog import open_mark_earlier_dialog, open_unmark_later_dialog
from views.title.people_row import build_people_row
from views.title.rating_dialog import open_rating_dialog
from views.title.rating_history_dialog import open_rating_history_dialog
from views.title.rating_widget import clamp_rating, make_rating_arc_shapes, rating_badges_row, rating_icon_button
from views.title.relink_dialog import open_relink_dialog
from views.title.reviews_widget import build_reviews
from views.title.rewatch_widget import make_rewatch_arc_shapes, open_rewatch_history_dialog, rewatch_icon_button
from views.title.title_route import on_title_route
from views.title.watch_date import film_watch_date, watch_date_line
from views.title.watch_place import WatchPlaceChip, date_and_place
from views.title.watch_place_marks import place_of
from views.ui import (
    accent_text_style,
    api_error_message,
    back_button,
    backdrop_banner,
    corner_edit_button,
    countdown_pill,
    halo_style,
    handle_401,
    loading_row,
    make_notifier,
    open_url,
    open_zoom_dialog,
    poster_image,
    run_action,
)

_log = logging.getLogger(__name__)

# The catalog's crew job for a show's creators (the backend sends it). A value to
# compare against, never shown: the screen shows the translated "Creator".
_CREATOR_ROLE = "Created by"
_ACTIVITY_TAB_KEY = "renar.title.activity_tab"


_SESSION_ENDED = object()


def _settle(page: ft.Page, api: ApiClient, key: str, *, future) -> tuple[object, bool]:
    """(answer, failed) for one fetch. A failure gives its empty stand-in (None for the film's watch); a 401
    gives _SESSION_ENDED, the reader having been sent to sign in."""
    try:
        return future.result(), False
    except Exception as err:
        log_api_failure(_log, "could not load %s", key)
        if isinstance(err, ApiError) and handle_401(page, api, err):
            return _SESSION_ENDED, True
        return (None if key == "film_watch" else {}), True


def _unless_not_in_catalog(fetch: Callable[[], dict]) -> Callable[[], dict | None]:
    """A catalog fetch (details, credits) where the catalog's 404 is an answer, not a failure: every library entry has
    a Renar title id, also one typed by hand or left unmatched by an import, and the catalog has no entry for those.
    None then, so the page offers "Link to catalog" instead of "Could not load episodes"."""

    def run() -> dict | None:
        try:
            return fetch()
        except ApiError as err:
            if err.status_code != NO_CATALOG_ENTRY:
                raise
            _log.debug("title has no catalog entry: shown from its own fields")
            return None

    return run


def _run_fetches(
    page: ft.Page, api: ApiClient, fetches: dict[str, Callable[[], object]]
) -> tuple[dict, set[str]] | None:
    """Every fetch at once: (answers, names of the failed ones), or None when the session ended."""
    results: dict[str, object] = {}
    failed: set[str] = set()
    with ThreadPoolExecutor(max_workers=len(fetches)) as pool:
        futures = {key: pool.submit(fn) for key, fn in fetches.items()}
        for key, future in futures.items():
            value, did_fail = _settle(page, api, key, future=future)
            if value is _SESSION_ENDED:
                return None
            results[key] = value
            if did_fail:
                failed.add(key)
    return results, failed


def _activity_tab_key(user_id: int | None) -> str:
    """Remembered per account, as the comments sort is: each person on a shared device keeps their own tab."""
    return _ACTIVITY_TAB_KEY + (f".{user_id}" if user_id is not None else "")


async def save_activity_tab(index: int, user_id: int | None) -> None:
    try:
        await ft.SharedPreferences().set(_activity_tab_key(user_id), index)
    except Exception:
        # the tab still switches this session; it just won't be remembered
        _log.warning("could not save the comments or reviews tab", exc_info=True)


def _season_failure_text(watched_value: bool, _: Callable[[str], str]) -> str:
    """The notice for seasons that did not take a whole-show mark (or unmark); the caller fills in `{seasons}`."""
    if watched_value:
        return _("Could not mark season(s) {seasons} — please try again")
    return _("Could not unmark season(s) {seasons} — please try again")


async def load_activity_tab(user_id: int | None) -> int | None:
    try:
        return await ft.SharedPreferences().get(_activity_tab_key(user_id))
    except Exception:
        _log.warning("could not read the saved comments or reviews tab — using the default", exc_info=True)
        return None


# Size reason: over the limits until BACKLOG B36 splits it.
def title_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0914, PLR0915 until BACKLOG B36 splits it
    ctx: dict = page.session.store.get("title_ctx") or {}
    if is_book_context(ctx):
        return book_page_view(page, api)  # a book has no film or series side: it never reaches this screen's loader
    _ = tr(page)
    back_route: str = ctx.get("back", "/library")

    # A round trip through the episode detail screen (grade/ungrade, mark
    # watched, ...) tears this whole view down and rebuilds it from scratch
    # on the way back (view_pop always replays route_change — see main.py) —
    # without this, that meant losing the season the user had open and the
    # scroll position, as if the page had been opened fresh. open_episode()
    # below stashes both just before navigating away; consumed (and cleared)
    # here so a later, unrelated visit to this route never picks up a stale
    # value.
    _return_state = page.session.store.get("title_episode_return")
    page.session.store.set("title_episode_return", None)
    if _return_state is not None:
        _matches_return = (ctx.get("item_id") is not None and _return_state.get("item_id") == ctx.get("item_id")) or (
            ctx.get("item_id") is None
            and (ctx.get("catalog") or {}).get("title_id") is not None
            and _return_state.get("title_id") == (ctx.get("catalog") or {}).get("title_id")
        )
        if not _matches_return:
            _return_state = None

    state: dict = {
        "item": None,  # library row, when owned
        "catalog": ctx.get("catalog") or {},
        "media_type": ctx.get("media_type"),
        "details": {},
        "credits": {},
        "ratings": {},
        "rewatch_count": 0,
        "details_failed": False,
        "not_in_catalog": False,  # the catalog has no entry for this title id (typed by hand, or never matched)
        "film_watch": None,  # a completed film's newest watch: date and place (watch_date.film_watch_date)
    }

    body = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=18)
    # build() replaces body.controls wholesale (new widget instances) on every
    # refresh — e.g. an episode toggle's refresh_item_status() — which resets
    # the scroll offset back to the top. Track the last pixel offset here and
    # restore it after such a rebuild so marking episodes watched doesn't
    # visibly move the screen (same technique as upcoming_view.py's history
    # scroll restore).
    scroll_state: dict = {"pixels": (_return_state or {}).get("scroll") or 0.0}
    body.on_scroll = lambda e: scroll_state.__setitem__("pixels", e.pixels)
    summary_text = ft.Text(size=13, color=text_primary())
    episodes_section = ft.Column(spacing=6)
    fav_button = ft.IconButton(ft.Icons.FAVORITE_BORDER, tooltip=_("Favorite"), visible=False)
    share_button = ft.IconButton(ft.Icons.SHARE_OUTLINED, tooltip=_("Share"))
    add_to_list_button = ft.IconButton(ft.Icons.PLAYLIST_ADD, tooltip=_("Add to list"))
    title_text = bar_title(_("Details"))

    notify = make_notifier(page)

    def section(label: str) -> ft.Text:
        return ft.Text(label, size=16, weight=ft.FontWeight.W_600)

    # ---------- shared field helpers ----------

    def canonical_title() -> str:
        """Original (untranslated) title — the one stored on add and used to
        match ratings providers; never the localized display copy."""
        return (state["item"] or state["catalog"]).get("title", "?")

    def display_title() -> str:
        # localized title from the catalog (fetched in the user's app language),
        # falling back to the canonical one until details load or for
        # a manually-entered item with no catalog match
        return state["details"].get("title") or canonical_title()

    def title_id():
        return (state["item"] or {}).get("title_id") or state["catalog"].get("title_id")

    def media_type() -> str:
        if state["item"]:
            return state["item"]["media_type"]
        return state["media_type"] or "film"

    # Built once and reused across build() calls: rebuilding the comments
    # widget would refetch the thread and discard a half-typed draft; the
    # cast row never changes after load.
    cached: dict = {"comments": None, "cast_row": None, "reviews": None, "activity_tabs": None}

    # ---------- ratings summary ----------

    def apply_summary(s: dict):
        # overall_rating and rewatch_count aren't repeated here anymore —
        # they're shown as labels right under grade_btn/rewatch_show_btn.
        state["rewatch_count"] = s.get("rewatch_count") or 0
        parts = []
        if s.get("episode_avg"):
            parts.append(_("Episodes {avg}/100 ({n} rated)").format(avg=s["episode_avg"], n=s["rated_episodes"]))
        if s.get("combined_score"):
            parts.append(_("Combined: {score}").format(score=s["combined_score"]))
        summary_text.value = " · ".join(parts) if parts else ""
        summary_text.visible = bool(parts)

    def refresh_summary():
        if not state["item"]:
            return
        try:
            apply_summary(api.list_episodes(state["item"]["id"]))
        except Exception:
            # the score line just stays as it was
            log_api_failure(_log, "could not refresh episode summary")

    def refresh_ratings():
        # state["ratings"] (Renar community average + the "overall" badge
        # blending it with the catalog's) is only ever fetched once in load() —
        # a rating change shifts this title's Renar average, so without this
        # the scores_row badges kept showing the pre-grade numbers until the
        # next full page visit even though the user's own grade_btn updated
        # immediately via build().
        try:
            state["ratings"] = api.title_ratings(media_type(), title_id(), canonical_title())
        except Exception:
            log_api_failure(_log, "could not refresh title ratings")

    def refresh_item_status():
        # the backend auto-promotes want_to_watch -> watching (and -> completed)
        # as episodes are watched, but episode toggles don't return the item —
        # pull it so the status dropdown/progress bar reflect that without a
        # page revisit. Used by the multi-call bulk-mark flows (mark_all,
        # mark_whole_show, the earlier/later-gap dialogs), which touch several
        # seasons at once and don't have one single response to read the new
        # status from — apply_item_status below covers the common single-episode
        # case without this extra round trip.
        if not state["item"]:
            return
        try:
            state["item"] = api.get_media(state["item"]["id"])
        except Exception:
            log_api_failure(_log, "could not refresh item status")
        # a watch happened, which can move this item's last_watched_at —
        # without this, Home's "watch next" row keeps showing its last
        # cached order until some other screen happens to invalidate it.
        api.cache_invalidate("home")
        build()

    def apply_item_status(summary: dict):
        # a single set_episode/rewatch call's own response already carries
        # the item's post-_sync_progress status/progress fields — no need
        # for refresh_item_status()'s extra GET just to pick those up.
        if not state["item"]:
            return
        state["item"] = {
            **state["item"],
            "status": summary.get("item_status", state["item"].get("status")),
            "episodes_watched": summary.get("item_episodes_watched", state["item"].get("episodes_watched")),
            "current_season": summary.get("item_current_season", state["item"].get("current_season")),
            "current_episode": summary.get("item_current_episode", state["item"].get("current_episode")),
        }
        # see refresh_item_status()'s matching comment — same reorder gap.
        api.cache_invalidate("home")
        build()

    def refresh_film_date():
        """A completed film's watch date and place, read again after anything that can move them. Off the UI loop."""
        state["film_watch"] = film_watch_date(api, state["item"])

    def film_watch_controls() -> list[ft.Control]:
        """The date line under a completed film's controls, with its place chip once it has a watch."""
        watch = state["film_watch"]
        if watch is None:
            return []

        def saved():
            refresh_film_date()
            build()

        item_id = state["item"]["id"]
        line = watch_date_line(page, api, watch.date, lambda moment: api.set_watch_date(item_id, moment), saved)
        where = place_of(watch.newest)

        def save_place(new: WatchPlaceKey) -> None:
            api.set_watch_place(item_id, new)
            refresh_film_date()

        chip = None
        if line is not None and where is not None:
            chip = WatchPlaceChip(page, api, where, save=save_place)
        return date_and_place(line, chip)

    def patch_item(payload: dict, needs_summary: bool = False, busy_control: ft.Control | None = None):
        # api.update_media already returns the full updated item, so a plain
        # field patch (favorite, status) needs nothing further — only a
        # rating change shifts combined_score, which lives in the separate
        # episode-ratings summary and does need a fresh refresh_summary().
        def do_patch():
            state["item"] = api.update_media(state["item"]["id"], payload)

        def on_patched():
            if needs_summary:
                refresh_summary()
                refresh_ratings()
            if "rating" in payload and cached["comments"] is not None:
                cached["comments"].refresh_my_rating(payload["rating"])
            # mirrors the backend's own last_watched_at condition
            # (routers/media.py's update_media) — a status flip to watching/
            # completed stamps it there too, so Home's order needs the same
            # invalidate the episode/rewatch paths already get.
            if payload.get("status") in ("watching", "completed"):
                api.cache_invalidate("home")
            if "status" in payload:
                refresh_film_date()
            build()

        def on_refused(msg: str):
            notify(msg, error=True)
            build()  # the controls go back to what is stored

        run_action(
            page,
            api,
            do_patch,
            on_error=on_refused,
            unreachable_msg=_("Cannot reach server"),
            on_success=on_patched,
            busy_control=busy_control,
        )

    def rewatch_show(e):
        holder: dict = {}

        def on_rewatched():
            apply_summary(holder["s"])
            refresh_film_date()
            apply_item_status(holder["s"])
            notify(_('Marked "{title}" as rewatched').format(title=display_title()))
            page.update()

        # the button is disabled while its rewatch is on its way: a second tap must not log a second rewatch
        run_action(
            page,
            api,
            lambda: holder.__setitem__("s", api.rewatch(state["item"]["id"])),
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=on_rewatched,
            busy_control=e.control,
        )

    def rewatch_history_show(e):
        # Long-press counterpart to rewatch_show: opens the full history
        # instead of blindly undoing the latest, so a specific rewatch can
        # be removed rather than only ever the most recent one.
        def on_changed(summary: dict):
            apply_summary(summary)
            refresh_film_date()
            apply_item_status(summary)
            page.update()

        open_rewatch_history_dialog(page, api, state["item"]["id"], display_title(), None, None, on_changed)

    def rating_history_show(e):
        # Long-press on the personal rating arc button: opens the per-rewatch
        # rating history so the user can rate or re-rate individual
        # watch-throughs rather than only the most recent one.
        def on_changed(summary: dict):
            apply_summary(summary)
            apply_item_status(summary)
            # editing the latest watch-through's rating in the history dialog
            # changes the headline score, which grade_btn's own on_click path
            # (patch_item) picks up from a fresh api.update_media() response —
            # this path needs the same, since apply_summary/apply_item_status
            # deliberately don't touch item["rating"] (see apply_summary's
            # comment). overall_rating is _ratings_summary's mirror of the
            # cache column grade_btn reads, so it's already the right value —
            # just needs a full build() (not page.update()) to actually
            # re-render grade_btn with it.
            if state["item"] is not None:
                state["item"]["rating"] = summary.get("overall_rating")
            refresh_film_date()
            refresh_summary()
            refresh_ratings()
            build()

        open_rating_history_dialog(page, api, state["item"]["id"], display_title(), None, None, on_changed)

    # ---------- episodes (TV shows — browsable even when not tracked) ----------

    def open_episode(ep: dict):
        # picked back up at the top of the next title_view() build, so
        # returning from the episode screen (grade, mark watched, ...)
        # reopens on the same season and scroll position instead of resetting.
        page.session.store.set(
            "title_episode_return",
            {
                "item_id": (state["item"] or {}).get("id"),
                "title_id": title_id(),
                "season": ep["season"],
                "scroll": scroll_state["pixels"],
            },
        )
        item, cat, details = state["item"], state["catalog"], state["details"]
        source = item or cat
        show_status_raw = details.get("show_status") or source.get("show_status")
        show_status_text, show_status_ended = show_status_fact({**details, "show_status": show_status_raw}, _)
        # the show's own airing/ended status, carried through to the episode
        # share card's subtitle — same computation share_season above uses
        # for the season card's own show-status suffix
        show_status = (show_status_text, show_status_ended) if show_status_text else None
        page.session.store.set(
            "episode_ctx",
            {
                "title_id": title_id(),
                "item_id": (state["item"] or {}).get("id"),
                # canonical, not the localized display_title(): this seeds
                # comment threads / new Title rows via post_comment when the
                # show has no tracked Title row yet — must stay language-stable
                "show_title": canonical_title(),
                "show_poster_url": (state["item"] or state["catalog"]).get("poster_url")
                or state["details"].get("poster_url"),
                "show_status": show_status,
                "season": ep["season"],
                "episode": ep["episode"],
                "back": "/title",
            },
        )
        page.navigate("/episode")

    # Size reason: over the limits until BACKLOG B36 splits it.
    def build_episodes(*, initial: bool = False):  # noqa: C901, PLR0914, PLR0915 until BACKLOG B36 splits it
        episodes_section.controls = []
        if media_type() != "tv_show":
            return
        if not title_id() or state["not_in_catalog"]:
            controls = [
                section(_("Episodes")),
                ft.Text(
                    _("This show isn't linked to the catalog, so episodes and poster are unavailable."),
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
            ]
            if state["item"]:

                def relink(e):
                    open_relink_dialog(
                        page,
                        api,
                        item_id=state["item"]["id"],
                        media_type=media_type(),
                        initial_query=canonical_title(),
                        on_relinked=lambda: page.run_thread(load),
                    )

                controls.append(
                    ft.OutlinedButton(_("Link to catalog"), icon=ft.Icons.LINK, on_click=relink),
                )
            episodes_section.controls = controls
            return
        seasons = state["details"].get("seasons") or []
        if not seasons:
            if state["details_failed"]:
                episodes_section.controls = [
                    section(_("Episodes")),
                    failure_with_retry(page, _("Could not load episodes"), reload),
                ]
            return

        def pick_default_season() -> int:
            item = state["item"]
            if not item:
                return seasons[0]["season"]
            try:
                watched_data = api.list_episodes(item["id"])
            except Exception:
                log_api_failure(_log, "could not determine last-watched season")
                return seasons[0]["season"]
            watched_list = watched_data.get("watched") or []
            if not watched_list:
                return seasons[0]["season"]
            last = max(watched_list, key=lambda w: (w["season"], w["episode"]))
            season_num = last["season"]
            season_info = next((s for s in seasons if s["season"] == season_num), None)
            if season_info and last["episode"] >= season_info.get("episode_count", 0):
                # last-watched episode was the season finale — jump to the next season
                next_season = next((s["season"] for s in seasons if s["season"] > season_num), None)
                if next_season is not None:
                    season_num = next_season
            return season_num if any(s["season"] == season_num for s in seasons) else seasons[0]["season"]

        season_dd = ft.Dropdown(
            label=_("Season"),
            width=230,
            dense=True,
            value=str(seasons[0]["season"]),
            options=[
                ft.dropdown.Option(str(s["season"]), season_option_text(s["name"], s["episode_count"], _))
                for s in seasons
            ],
            on_select=lambda e: load_season(int(e.control.value)),
        )
        # not-yet-released badge for the season currently selected — visible
        # only while the season hasn't started airing yet (kind == "unaired"
        # in season_run_fact); an already-aired/airing season needs no
        # callout here, same "only badge the unreleased state" rule as the
        # title header's upcoming_badge above.
        season_status_text = ft.Text(size=12, visible=False)
        episode_list = ft.Column(spacing=0)
        # one-shot: only the build that a scroll restore follows (see load_season_work)
        restore_pending = [initial and scroll_state["pixels"] > 0]
        # Both need a real `icon` from construction, not just from
        # render_mark_all()/render_mark_show() below: render_mark_show()
        # returns early (before ever setting `.icon`) whenever the item has
        # no total_episodes yet (e.g. a just-added show the catalog hasn't finished
        # syncing), and an invisible IconButton still has to satisfy
        # Flutter's "must have either icon or content" invariant even while
        # hidden — an icon-less one crashed the whole title page with a red
        # error banner the first time this was hit live.
        mark_all_btn = ft.IconButton(ft.Icons.CHECK_CIRCLE_OUTLINE, visible=False)
        mark_show_btn = ft.IconButton(ft.Icons.DONE_ALL, visible=False)

        season_share_btn = ft.IconButton(ft.Icons.SHARE_OUTLINED, tooltip=_("Share season"))

        def share_grid(source: str, source_label: str):
            def handler(e):
                item, cat, details = state["item"], state["catalog"], state["details"]
                card_source = item or cat
                id_, lang = title_id(), get_lang(page)
                item_id = item["id"] if item else None
                share_episode_grid_card(
                    page,
                    api,
                    GridCard(
                        show_title=display_title(),
                        kind=_("TV Show · Episode grades"),
                        source_label=source_label,
                        poster_url=card_source.get("poster_url") or details.get("poster_url"),
                        backdrop_url=card_source.get("backdrop_url") or details.get("backdrop_url"),
                    ),
                    load_seasons=lambda: load_episode_grid(
                        api,
                        title_id=id_,
                        item_id=item_id,
                        season_numbers=[s["season"] for s in seasons],
                        source=source,
                        lang=lang,
                    ),
                )

            return handler

        # Whole-show grade grid: the grade source is picked here, at share
        # time. "My grades" only exists for a show in the user's library.
        grid_sources = [
            (SOURCE_RENAR, _("Renar average"), ft.Icons.GROUPS_OUTLINED),
            (SOURCE_TMDB, _("TMDB average"), ft.Icons.PUBLIC),
        ]
        if state["item"]:
            grid_sources.insert(0, (SOURCE_OWN, _("My grades"), ft.Icons.PERSON_OUTLINE))
        grid_share_btn = ft.PopupMenuButton(
            icon=ft.Icons.GRID_ON,
            # same tone as the IconButtons beside it (a PopupMenuButton's
            # default icon is brighter)
            icon_color=ft.Colors.ON_SURFACE_VARIANT,
            tooltip=_("Share episode grades"),
            items=[
                ft.PopupMenuItem(content=label, icon=icon, on_click=share_grid(source, label))
                for source, label, icon in grid_sources
            ],
        )

        # The user's own season grades and the seasons they may grade right
        # now (every aired episode watched), as the server last reported
        # them (list_episodes) and as kept current by the writes below.
        season_grades: dict[str, object] = {"ratings": {}, "completed": set()}
        season_rate_holder = ft.Container(visible=False)

        def render_season_rate():
            """Show the season's rate button only while that season is fully
            watched; a grade given earlier stays stored but can't be changed
            while the season isn't complete."""
            season_num = int(season_dd.value)
            rateable = bool(state["item"]) and season_num in season_grades["completed"]
            season_rate_holder.visible = rateable
            if rateable:
                grade = season_grades["ratings"].get(season_num)
                season_rate_holder.content = rating_icon_button(
                    grade,
                    on_click=rate_season,
                    tooltip=_("Season rating: {n}").format(n=grade) if grade is not None else _("Rate season"),
                )

        def rate_season(e):
            season_num = int(season_dd.value)
            item = state["item"]
            info = next((s for s in seasons if s["season"] == season_num), None)

            def save(value: int | None):
                def action():
                    if value is None:
                        api.clear_season_rating(item["id"], season_num)
                    else:
                        api.set_season_rating(item["id"], season_num, value)

                def on_saved():
                    if value is None:
                        season_grades["ratings"].pop(season_num, None)
                    else:
                        season_grades["ratings"][season_num] = value
                    render_season_rate()
                    page.update()

                run_action(
                    page,
                    api,
                    action,
                    on_error=lambda msg: notify(msg, error=True),
                    unreachable_msg=_("Cannot reach server"),
                    on_success=on_saved,
                )

            # Opens on the stored season grade, or empty when there is none:
            # never on an episode's grade, which would bias the season's
            # score toward whatever the finale happened to be.
            open_rating_dialog(
                page,
                _("Rate {name}").format(name=info["name"] if info else _("Season")),
                clamp_rating(season_grades["ratings"].get(season_num)),
                on_save=save,
            )

        def note_episode_write(summary: dict, season_num: int, *, unwatched_aired: bool = False):
            """Keep the rateable-season set current after an episode write:
            the server flags the write that completed a season, and
            unwatching an aired episode always un-completes its season."""
            if summary.get("season_completed"):
                season_grades["completed"].add(season_num)
                if season_num not in season_grades["ratings"] and on_title_route(page):
                    notify(_("Season finished — you can rate it now"))  # not over another screen once the reader left
            elif unwatched_aired:
                season_grades["completed"].discard(season_num)
            render_season_rate()

        def share_season(e):  # noqa: PLR0914 until BACKLOG B36 splits it
            season_num = int(season_dd.value)
            info = next((s for s in seasons if s["season"] == season_num), None)
            if info is None:
                return
            item, cat, details = state["item"], state["catalog"], state["details"]
            source = item or cat
            show_status_raw = details.get("show_status") or source.get("show_status")
            show_data = {**details, "show_status": show_status_raw}
            # the show's own status rides next to the show title (the
            # eyebrow), colored the show's own binary green/red — separate
            # from the season's own unaired/airing/aired status below, which
            # the season's own episode dates decide independently of it
            show_status_text, show_status_ended = show_status_fact(show_data, _)
            show_status = (show_status_text, show_status_ended) if show_status_text else None
            show_title = display_title()
            id_ = title_id()
            lang = get_lang(page)
            season_grade = season_grades["ratings"].get(season_num)

            def work():
                try:
                    eps = api.catalog_season(id_, season_num, language=lang)
                except Exception:
                    log_api_failure(_log, "could not load season %d episodes for share card", season_num)
                    # the card's dates and status both come from these episodes: a card without them would be wrong,
                    # so none is shared and the reader is told to try again
                    if on_title_route(page):  # the reader has left the title: the toast would show over another screen
                        notify(_("Could not load episodes"), error=True)
                    return
                date_range, season_status_text, season_status_kind = season_run_fact(eps, _)
                share_season_card(
                    page,
                    api,
                    SeasonCard(
                        # "TV Show · Season" — same reasoning as the episode
                        # card's own eyebrow (episode_view.py): seasons only
                        # ever belong to a TV show, so the media-type word leads.
                        season_label=_("TV Show · Season"),
                        show_title=show_title,
                        show_status=show_status,
                        season_title=info["name"],
                        meta=episodes_text(info.get("episode_count") or 0, _),
                        backdrop_url=source.get("backdrop_url") or details.get("backdrop_url"),
                        poster_url=source.get("poster_url") or details.get("poster_url"),
                        extra_meta=[bit for bit in (date_range, season_status_text) if bit],
                        season_status_kind=season_status_kind,
                        rating=season_grade,
                    ),
                )

            page.run_thread(work)

        season_share_btn.on_click = share_season

        latest_season: dict = {"token": None}

        def load_season(season_num: int, *, sync: bool = False):
            item = state["item"]
            # latest pick wins: an earlier season still loading is dropped
            token = latest_season["token"] = object()
            if sync:
                # called from load()'s own background thread during the
                # initial page build — run inline so build() (called right
                # after build_episodes() returns) can't race this season's
                # fetch with its own page.update(): two threads mutating
                # overlapping parts of `body` and updating concurrently is
                # how the page ends up with the header/overview/comments
                # block rendered twice.
                load_season_work(item, season_num, token)
                return
            cancel_fill(episode_list)
            episode_list.controls = [loading_row(page)]
            page.update()
            page.run_thread(lambda: load_season_work(item, season_num, token))

        def reload_season():
            """The season on screen by now, not the one a write was started from."""
            load_season(int(season_dd.value))

        # Size reason: over the limits until BACKLOG B36 splits it.
        def load_season_work(item, season_num: int, token: object):  # noqa: C901, PLR0912, PLR0915 until BACKLOG B36 splits it
            try:
                eps = api.catalog_season(title_id(), season_num, language=get_lang(page))
            except Exception as err:
                log_api_failure(_log, "could not load season %d episodes", season_num)
                if isinstance(err, ApiError) and handle_401(page, api, err):
                    return
                if latest_season["token"] is not token:
                    return
                cancel_fill(episode_list)
                episode_list.controls = [failure_with_retry(page, _("Could not load episodes"), reload_season)]
                page.update()
                return
            watched_data = {}
            history_known = True
            if item:
                try:
                    watched_data = api.list_episodes(item["id"])
                except Exception as err:
                    log_api_failure(_log, "could not load watched episodes")
                    if isinstance(err, ApiError) and handle_401(page, api, err):
                        return
                    # No watch buttons without it: everything would look
                    # unwatched, and marking an episode again wipes its rating.
                    history_known = False
                    if on_title_route(page):  # the reader has left the title: the toast would show over another screen
                        notify(_("Could not load what you have watched"), error=True)
            if latest_season["token"] is not token:
                return
            can_mark = bool(item) and history_known
            date_range, _season_status_label, season_status_kind = season_run_fact(eps, _)
            if season_status_kind == "unaired":
                season_status_text.value = f"{_('Unaired')} · {date_range}" if date_range else _("Unaired")
                season_status_text.color = text_accent(page, "yellow")
                season_status_text.style = halo_style(season_status_text.color)
                season_status_text.visible = True
            else:
                season_status_text.visible = False
            watched = watched_index(watched_data.get("watched") or [])
            if can_mark:
                apply_summary(watched_data)
                season_grades["ratings"] = {r["season"]: r["rating"] for r in watched_data.get("season_ratings") or []}
                season_grades["completed"] = set(watched_data.get("completed_seasons") or [])

            # Size reason: over the limits until BACKLOG B36 splits it.
            def episode_row(ep: dict) -> ft.Container:  # noqa: C901, PLR0915 until BACKLOG B36 splits it
                key = (ep["season"], ep["episode"])
                row_state = {"w": watched.get(key)}

                # Long-pressing the checkmark once watched also logs a
                # rewatch (badge shows the count) — a leftover shortcut kept
                # for muscle memory; rewatch_btn below is the discoverable
                # entry point, mirroring the title page's own rewatch button.
                check_btn = ft.IconButton(icon_size=24, visible=can_mark, tooltip=_("Mark watched"))
                rate_btn = rating_icon_button(None, visible=can_mark, tooltip=_("Rate"))
                rewatch_btn = rewatch_icon_button(0, visible=can_mark, tooltip=_("Rewatch"))
                # a second tap must not undo two rewatches or ask twice
                saving = SingleAction(page, api, lambda msg: notify(msg, error=True))
                # Plain episode number, no "E" prefix — the badge itself
                # already reads as "this is the episode index" from its
                # shape/position, so the letter was redundant. Doubles (with
                # row_container below) as an at-a-glance watched marker down
                # the whole season list, not just a per-row icon.
                number_badge = ft.Container(
                    content=ft.Text(str(ep["episode"]), size=12, weight=ft.FontWeight.W_600),
                    width=28,
                    height=28,
                    border_radius=8,
                    alignment=ft.Alignment.CENTER,
                )
                row_container = ft.Container(border_radius=8, padding=ft.Padding(top=6, bottom=6, left=6, right=6))

                def push():
                    # The row is isolated (a season is up to hundreds of rows,
                    # and each page update re-checked all of them), so its own
                    # changes need its own update; the page's covers the rest.
                    update_with_row(page, row_container)

                # Size reason: over the limits until BACKLOG B36 splits it.
                def render():  # noqa: PLR0915 until BACKLOG B36 splits it
                    w = row_state["w"]
                    rw = (w or {}).get("rewatch_count") or 0
                    unaired = w is None and is_future_episode(ep.get("air_date"))
                    check_btn.icon = ft.Icons.CHECK_CIRCLE if w else ft.Icons.RADIO_BUTTON_UNCHECKED
                    # A flat icon_color renders unchanged in the DISABLED
                    # state too (same gotcha branding.py's primary_button
                    # documents) — without the per-state style below, an
                    # unaired episode's greyed-out checkmark looked pixel-
                    # identical to a normal unwatched one, defeating the
                    # point of disabling it.
                    check_btn.icon_color = None
                    check_btn.style = ft.ButtonStyle(
                        color={
                            ft.ControlState.DISABLED: ft.Colors.with_opacity(0.38, ft.Colors.ON_SURFACE),
                            ft.ControlState.DEFAULT: ft.Colors.PRIMARY if w else ft.Colors.ON_SURFACE_VARIANT,
                        }
                    )
                    check_btn.disabled = unaired
                    if unaired:
                        check_btn.tooltip = _("Airs on {date}").format(date=format_air_date(ep["air_date"], _))
                    elif w is None:
                        check_btn.tooltip = _("Mark watched")
                    elif rw > 0:
                        check_btn.tooltip = _("Tap to undo last rewatch · long-press to log another")
                    else:
                        check_btn.tooltip = _("Tap to unmark · long-press to log a rewatch")
                    check_btn.badge = str(rw) if rw else None
                    rating = clamp_rating((w or {}).get("rating"))
                    rate_btn.content.shapes = make_rating_arc_shapes(rating)
                    rate_btn.tooltip = _("Your rating: {rating}/100").format(rating=rating) if rating else _("Rate")
                    rate_btn.disabled = w is None
                    rate_btn.opacity = 1.0 if w else 0.4
                    # Enable per-rewatch rating history on long-press once the
                    # episode has been rewatched (at least 2 watch-throughs).
                    # open_ep_rating_history is defined later in episode_row but
                    # resolved at call time via closure, so the forward reference
                    # is safe as long as render() is called after that definition.
                    rate_btn.on_long_press = open_ep_rating_history if rw > 0 else None
                    # A rewatch is by definition a repeat watch — can't log
                    # one before the episode has ever been marked watched
                    # (the backend rejects this too, see routers/media.py's
                    # rewatch()). open_ep_rewatch_history is defined later in
                    # episode_row, same forward-reference note as above.
                    rewatch_btn.content.shapes = make_rewatch_arc_shapes(rw)
                    rewatch_btn.tooltip = (
                        _("Tap to log a rewatch · long-press to see/remove past rewatches")
                        if w
                        else _("Watch this episode before rewatching it")
                    )
                    rewatch_btn.on_click = do_rewatch if w else None
                    rewatch_btn.on_long_press = open_ep_rewatch_history if w else None
                    rewatch_btn.disabled = w is None
                    rewatch_btn.opacity = 1.0 if w else 0.4
                    number_badge.bgcolor = (
                        ft.Colors.with_opacity(0.16, ft.Colors.PRIMARY) if w else ft.Colors.SURFACE_CONTAINER_HIGHEST
                    )
                    number_badge.content.color = text_primary() if w else ft.Colors.ON_SURFACE_VARIANT
                    row_container.bgcolor = ft.Colors.with_opacity(0.05, ft.Colors.PRIMARY) if w else None

                # Size reason: over the limits until BACKLOG B36 splits it.
                def mark_earlier_gap():  # noqa: C901, PLR0915 until BACKLOG B36 splits it
                    # Offer to catch up any unwatched episodes before this
                    # one — within the currently loaded season, and in every
                    # earlier season too (fetched fresh here since only the
                    # current season's episode list is loaded), so skipping
                    # ahead into a new season doesn't leave gaps behind.
                    current_gap = [
                        prev
                        for prev in eps
                        if prev["episode"] < ep["episode"]
                        and (ep["season"], prev["episode"]) not in watched
                        and not is_future_episode(prev.get("air_date"))
                    ]

                    earlier_gap: dict[int, list[int]] = {}
                    unreadable: list[int] = []
                    if ep["season"] > 1:  # noqa: PLR1702 until BACKLOG B36 splits it
                        with ThreadPoolExecutor(max_workers=4) as pool:
                            futures = {
                                s: pool.submit(api.catalog_season, title_id(), s, get_lang(page))
                                for s in range(1, ep["season"])
                            }
                            for s, fut in futures.items():
                                try:
                                    season_eps = fut.result()
                                except Exception:
                                    log_api_failure(_log, "could not load season %d while checking earlier gaps", s)
                                    unreadable.append(s)
                                    continue
                                missing = [
                                    e["episode"]
                                    for e in season_eps
                                    if (s, e["episode"]) not in watched and not is_future_episode(e.get("air_date"))
                                ]
                                if missing:
                                    earlier_gap[s] = missing
                    if unreadable:
                        # a season that didn't load would silently drop out of the
                        # count offered below: refuse instead of under-counting
                        notify(
                            _("Could not load seasons {seasons} to check earlier episodes. Try again.").format(
                                seasons=", ".join(str(s) for s in sorted(unreadable))
                            ),
                            error=True,
                        )
                        return

                    total_gap = len(current_gap) + sum(len(v) for v in earlier_gap.values())
                    if total_gap == 0:
                        return

                    def on_confirm():
                        errors: list[int] = []

                        def mark_all_gaps():
                            for s, episodes in earlier_gap.items():
                                try:
                                    api.bulk_episodes(BulkEpisodes(item["id"], s, episodes, watched=True))
                                except Exception:
                                    log_api_failure(_log, "could not bulk-mark season %d", s)
                                    errors.append(s)
                            if current_gap:
                                try:
                                    api.bulk_episodes(
                                        BulkEpisodes(
                                            item["id"],
                                            ep["season"],
                                            [prev["episode"] for prev in current_gap],
                                            watched=True,
                                        )
                                    )
                                except Exception:
                                    log_api_failure(_log, "could not bulk-mark season %d", ep["season"])
                                    errors.append(ep["season"])

                        def on_done():
                            refresh_summary()
                            reload_season()
                            refresh_item_status()
                            if errors:
                                notify(_("Could not mark all earlier episodes — please try again"), error=True)

                        run_action(
                            page,
                            api,
                            mark_all_gaps,
                            on_error=lambda msg: notify(msg, error=True),
                            unreachable_msg=_("Cannot reach server"),
                            on_success=on_done,
                        )

                    open_mark_earlier_dialog(page, total_gap, on_confirm)

                def mark_later_gap():
                    # Any episode already marked watched that comes after
                    # this one — same season or any later season. No extra
                    # fetch needed: `watched` already spans the whole show
                    # (api.list_episodes isn't scoped to one season), unlike
                    # the earlier-gap case which needs each season's full
                    # episode list to know what's unwatched.
                    later = [
                        (s, e)
                        for (s, e) in watched
                        if (s, e) != (ep["season"], ep["episode"])
                        and (s > ep["season"] or (s == ep["season"] and e > ep["episode"]))
                    ]
                    if not later:
                        return

                    def on_confirm():
                        errors: list[int] = []

                        def unmark_all_later():
                            by_season: dict[int, list[int]] = {}
                            for s, e in later:
                                by_season.setdefault(s, []).append(e)
                            for s, episodes in by_season.items():
                                try:
                                    api.bulk_episodes(BulkEpisodes(item["id"], s, episodes, watched=False))
                                except Exception:
                                    log_api_failure(_log, "could not bulk-unmark season %d", s)
                                    errors.append(s)

                        def on_done():
                            refresh_summary()
                            reload_season()
                            refresh_item_status()
                            if errors:
                                notify(_("Could not unmark all later episodes — please try again"), error=True)

                        run_action(
                            page,
                            api,
                            unmark_all_later,
                            on_error=lambda msg: notify(msg, error=True),
                            unreachable_msg=_("Cannot reach server"),
                            on_success=on_done,
                        )

                    open_unmark_later_dialog(page, len(later), on_confirm)

                # Size reason: over the limits until BACKLOG B36 splits it.
                def toggle(e):  # noqa: PLR0915 until BACKLOG B36 splits it
                    w = row_state["w"]
                    rw = (w or {}).get("rewatch_count") or 0

                    if w is not None and rw > 0:
                        # Already rewatched at least once — step down one
                        # rewatch instead of jumping straight to fully
                        # unwatched, so "unmark" can't silently erase a
                        # rewatch count in one tap. The backend also clears
                        # any rating on this same tap (see undo_rewatch's
                        # docstring) so it never survives an "unmark" the
                        # user thought was complete.
                        holder: dict = {}

                        def on_undone():
                            row_state["w"] = {**w, "rewatch_count": rw - 1, "rating": None}
                            watched[key] = row_state["w"]
                            apply_summary(holder["s"])
                            render()
                            push()
                            if holder["s"].get("rating_cleared") and on_title_route(page):
                                notify(_("Rating removed"))

                        saving.run(
                            lambda: holder.__setitem__("s", api.undo_rewatch(item["id"], ep["season"], ep["episode"])),
                            on_undone,
                        )
                        return

                    now_watched = w is None
                    if now_watched and is_future_episode(ep.get("air_date")):
                        # Belt-and-braces: check_btn is already disabled for
                        # an unaired episode, but toggle() guards
                        # independently too in case it's ever reachable
                        # another way.
                        return
                    holder: dict = {}

                    def on_toggled():
                        row_state["w"] = (
                            {"season": ep["season"], "episode": ep["episode"], "rating": None, "rewatch_count": 0}
                            if now_watched
                            else None
                        )
                        # keep the season-level button in sync with row toggles
                        if row_state["w"] is None:
                            watched.pop(key, None)
                        else:
                            watched[key] = row_state["w"]
                        render_mark_all()
                        apply_summary(holder["s"])
                        note_episode_write(
                            holder["s"],
                            ep["season"],
                            # an undated or future episode never counted
                            # toward the season being complete
                            unwatched_aired=not now_watched
                            and bool(ep.get("air_date"))
                            and not is_future_episode(ep.get("air_date")),
                        )
                        render()
                        push()
                        apply_item_status(holder["s"])
                        render_mark_show()
                        if not on_title_route(page):
                            return  # the reader has left the title: the gap offer would open over another screen
                        if now_watched:
                            mark_earlier_gap()
                        else:
                            mark_later_gap()

                    saving.run(
                        lambda: holder.__setitem__(
                            "s",
                            api.set_episode(
                                EpisodeKey(item["id"], ep["season"], ep["episode"]), EpisodeWrite(watched=now_watched)
                            ),
                        ),
                        on_toggled,
                    )

                def rate(e):
                    def save(value: int | None):
                        holder: dict = {}

                        def on_rated():
                            row_state["w"] = {
                                **(row_state["w"] or {}),
                                "season": ep["season"],
                                "episode": ep["episode"],
                                "rating": value,
                            }
                            apply_summary(holder["s"])
                            render()
                            push()
                            apply_item_status(holder["s"])

                        run_action(
                            page,
                            api,
                            lambda: holder.__setitem__(
                                "s",
                                api.set_episode(
                                    EpisodeKey(item["id"], ep["season"], ep["episode"]),
                                    EpisodeWrite(watched=True, rating=value),
                                ),
                            ),
                            on_error=lambda msg: notify(msg, error=True),
                            unreachable_msg=_("Cannot reach server"),
                            on_success=on_rated,
                        )

                    open_rating_dialog(
                        page,
                        _("Rate {name}").format(name=f"{ep['episode']}. {ep['name']}"),
                        clamp_rating((row_state["w"] or {}).get("rating")),
                        on_save=save,
                    )

                def do_rewatch(e):
                    holder: dict = {}

                    def on_rewatched():
                        w = row_state["w"] or {"season": ep["season"], "episode": ep["episode"], "rating": None}
                        w["rewatch_count"] = (w.get("rewatch_count") or 0) + 1
                        row_state["w"] = w
                        apply_summary(holder["s"])
                        render()
                        push()
                        apply_item_status(holder["s"])

                    saving.run(
                        lambda: holder.__setitem__("s", api.rewatch(item["id"], ep["season"], ep["episode"])),
                        on_rewatched,
                    )

                def on_check_long_press(e):
                    if row_state["w"] is not None:
                        do_rewatch(e)

                def open_ep_rating_history(e):
                    # Long-press on the episode arc button: per-rewatch rating
                    # history for this specific episode.
                    def on_changed(summary: dict):
                        apply_summary(summary)
                        apply_item_status(summary)
                        # unlike the title-level rating, an episode's headline
                        # grade isn't in _ratings_summary (it's title-scoped,
                        # not per-episode) — refetch this episode's own row so
                        # rate_btn picks up whichever watch-through is now
                        # latest, the same EpisodeWatch.rating cache column
                        # the backend just mirrored the edit onto.
                        try:
                            episodes_data = api.list_episodes(item["id"])
                            row_state["w"] = next(
                                (
                                    w
                                    for w in episodes_data.get("watched", [])
                                    if w["season"] == ep["season"] and w["episode"] == ep["episode"]
                                ),
                                None,
                            )
                        except Exception:
                            log_api_failure(_log, "could not refresh episode rating after history edit")
                        render()
                        push()

                    open_rating_history_dialog(
                        page,
                        api,
                        item["id"],
                        f"{ep['episode']}. {ep['name']}",
                        ep["season"],
                        ep["episode"],
                        on_changed,
                    )

                def open_ep_rewatch_history(e):
                    # Long-press on the episode rewatch button: mirrors
                    # rewatch_history_show at the title level.
                    def on_changed(summary: dict):
                        apply_summary(summary)
                        apply_item_status(summary)
                        try:
                            episodes_data = api.list_episodes(item["id"])
                            row_state["w"] = next(
                                (
                                    w
                                    for w in episodes_data.get("watched", [])
                                    if w["season"] == ep["season"] and w["episode"] == ep["episode"]
                                ),
                                None,
                            )
                        except Exception:
                            log_api_failure(_log, "could not refresh episode after rewatch history change")
                        render()
                        push()

                    open_rewatch_history_dialog(
                        page,
                        api,
                        item["id"],
                        f"{ep['episode']}. {ep['name']}",
                        ep["season"],
                        ep["episode"],
                        on_changed,
                    )

                check_btn.on_click = toggle
                check_btn.on_long_press = on_check_long_press
                rate_btn.on_click = rate
                render()
                # visible "Unaired" callout in place of the plain date — the
                # disabled check_btn above is a quiet guard, not a label a
                # user would notice at a glance (see TODO.md's
                # "Not-yet-released content" item).
                air_date_text = (
                    ft.Text(
                        f"{_('Unaired')} · {format_air_date(ep['air_date'], _)}",
                        size=11,
                        color=text_accent(page, "yellow"),
                        style=halo_style(text_accent(page, "yellow")),
                        weight=ft.FontWeight.W_600,
                    )
                    if is_future_episode(ep.get("air_date"))
                    else ft.Text(
                        format_air_date(ep["air_date"], _) if ep.get("air_date") else "",
                        size=11,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    )
                )
                row_container.content = ft.Row(
                    [
                        check_btn,
                        number_badge,
                        ft.GestureDetector(
                            content=ft.Column(
                                [
                                    ft.Text(
                                        ep["name"],
                                        max_lines=1,
                                        overflow=ft.TextOverflow.ELLIPSIS,
                                    ),
                                    air_date_text,
                                ],
                                spacing=0,
                            ),
                            expand=True,
                            on_tap=lambda e, ep=ep: open_episode(ep),
                            mouse_cursor=ft.MouseCursor.CLICK,
                        ),
                        rate_btn,
                        rewatch_btn,
                    ],
                    spacing=8,
                )
                return isolate(row_container)

            def render_mark_all():
                all_watched = bool(eps) and all((ep["season"], ep["episode"]) in watched for ep in eps)
                mark_all_btn.icon = ft.Icons.CHECK_CIRCLE if all_watched else ft.Icons.CHECK_CIRCLE_OUTLINE
                mark_all_btn.tooltip = _("Unmark season as watched") if all_watched else _("Mark season watched")
                mark_all_btn.on_click = lambda e: ask_unmark_season() if all_watched else mark_all(True)

            def ask_unmark_season():
                words = Confirmation(
                    _("Unmark the whole season?"),
                    _("Its episodes lose their watch dates, ratings and rewatches."),
                    _("Unmark"),
                )
                open_confirm_dialog(page, words, lambda: mark_all(False))

            def mark_all(watched_value: bool):
                holder: dict = {}
                # Marking watched skips unaired episodes (never markable);
                # unmarking has no such restriction — an episode that was
                # somehow marked watched before its air date still needs to
                # be unmarkable.
                episode_numbers = [
                    ep["episode"] for ep in eps if not watched_value or not is_future_episode(ep.get("air_date"))
                ]
                if not episode_numbers:
                    return

                def on_marked():
                    apply_summary(holder["s"])
                    note_episode_write(holder["s"], season_num)
                    reload_season()
                    refresh_item_status()

                def on_mark_error(msg: str):
                    notify(msg, error=True)
                    reload_season()

                run_action(
                    page,
                    api,
                    lambda: holder.__setitem__(
                        "s",
                        api.bulk_episodes(BulkEpisodes(item["id"], season_num, episode_numbers, watched=watched_value)),
                    ),
                    on_error=on_mark_error,
                    unreachable_msg=_("Cannot reach server"),
                    on_success=on_marked,
                    busy_control=mark_all_btn,
                )

            def render_mark_show():
                # Whole-show toggle state comes from the item's own counters
                # (already fetched, no extra request) rather than from every
                # season's watched set, which isn't loaded at once anywhere.
                # Read at render time: `item` is this season's load-time
                # snapshot, and episode toggles update state["item"]'s counters.
                current = state["item"]
                total = current.get("total_episodes") if current else None
                mark_show_btn.visible = bool(current) and bool(total)
                if not mark_show_btn.visible:
                    return
                all_watched = (current.get("episodes_watched") or 0) >= total
                mark_show_btn.icon = ft.Icons.DONE_ALL
                mark_show_btn.icon_color = ft.Colors.PRIMARY if all_watched else ft.Colors.ON_SURFACE_VARIANT
                mark_show_btn.tooltip = (
                    _("Unmark whole show as watched") if all_watched else _("Mark whole show watched")
                )
                mark_show_btn.on_click = lambda e: ask_unmark_show() if all_watched else mark_whole_show(True)

            def ask_unmark_show():
                words = Confirmation(
                    _("Unmark the whole show?"),
                    _("Its episodes lose their watch dates, ratings and rewatches."),
                    _("Unmark"),
                )
                open_confirm_dialog(page, words, lambda: mark_whole_show(False))

            # Size reason: over the limits until BACKLOG B36 splits it.
            def mark_whole_show(watched_value: bool):  # noqa: PLR0915 until BACKLOG B36 splits it
                seasons_now = state["details"].get("seasons") or []
                failed_seasons: list[int] = []

                def do_mark():
                    # One catalog_season fetch + one bulk_episodes call per season,
                    # in parallel — the seasons aren't cached anywhere except
                    # the one currently on screen, so every other season's
                    # episode list has to be fetched fresh to know what to mark.
                    # Each season's bulk_episodes call is independently
                    # try/excepted so one season failing doesn't stop the rest
                    # from being attempted (previously an unguarded exception
                    # here aborted the whole loop, silently skipping every
                    # season still pending in iteration order).
                    with ThreadPoolExecutor(max_workers=4) as pool:
                        futures = {
                            s["season"]: pool.submit(api.catalog_season, title_id(), s["season"], get_lang(page))
                            for s in seasons_now
                        }
                        for season_num_, fut in futures.items():
                            try:
                                season_eps = fut.result()
                            except Exception:
                                log_api_failure(_log, "could not load season %d while marking whole show", season_num_)
                                failed_seasons.append(season_num_)
                                continue
                            if not season_eps:
                                continue
                            # Marking watched skips unaired episodes; unmarking
                            # (watched_value False) has no such restriction.
                            episode_numbers = [
                                e["episode"]
                                for e in season_eps
                                if not watched_value or not is_future_episode(e.get("air_date"))
                            ]
                            if not episode_numbers:
                                continue
                            try:
                                api.bulk_episodes(
                                    BulkEpisodes(item["id"], season_num_, episode_numbers, watched=watched_value)
                                )
                            except Exception:
                                log_api_failure(_log, "could not bulk-mark season %d for whole show", season_num_)
                                failed_seasons.append(season_num_)

                def on_marked():
                    refresh_summary()
                    # refresh_item_status() must run first: it updates
                    # state["item"]'s episodes_watched/total counters, and
                    # load_season() snapshots state["item"] into the season
                    # reload — reversed, mark_show_btn would render one step
                    # stale until the next season switch.
                    refresh_item_status()
                    reload_season()
                    if failed_seasons:
                        seasons_str = ", ".join(str(s) for s in sorted(failed_seasons))
                        notify(_season_failure_text(watched_value, _).format(seasons=seasons_str), error=True)

                def on_mark_error(msg: str):
                    notify(msg, error=True)
                    refresh_item_status()
                    reload_season()

                run_action(
                    page,
                    api,
                    do_mark,
                    on_error=on_mark_error,
                    unreachable_msg=_("Cannot reach server"),
                    on_success=on_marked,
                    busy_control=mark_show_btn,
                )

            mark_all_btn.visible = can_mark
            mark_show_btn.visible = False
            render_season_rate()
            if can_mark:
                render_mark_all()
                render_mark_show()
            # Coming back from an episode restores the scroll offset right
            # after this build, which needs every row in place; any other
            # load shows the first rows and lets the rest follow.
            everything_now = restore_pending[0]
            restore_pending[0] = False
            fill_progressively(
                page, episode_list, eps, episode_row, first=len(eps) if everything_now else PROGRESSIVE_FIRST
            )
            page.update()

        episodes_section.controls = [
            section(_("Episodes")),
            ft.Row(
                [season_dd, mark_all_btn, mark_show_btn, season_rate_holder, season_share_btn, grid_share_btn],
                wrap=True,
            ),
            season_status_text,
            episode_list,
        ]

        def start_episodes():
            return_season = (_return_state or {}).get("season")
            default_season = (
                return_season
                if return_season is not None and any(s["season"] == return_season for s in seasons)
                else pick_default_season()
            )
            season_dd.value = str(default_season)
            load_season(default_season, sync=initial)

        # load() already runs build_episodes(initial=True) on its own
        # background thread and calls build() right after — running this
        # inline there (instead of hopping to yet another thread) keeps the
        # two from racing each other over `body`'s controls. Other callers
        # (on_added, the season dropdown) are already on their own thread
        # or the UI thread respectively, so they keep the async dispatch.
        if initial:
            start_episodes()
        else:
            page.run_thread(start_episodes)

    # ---------- header + actions ----------

    def toggle_favorite(e):
        patch_item({"is_favorite": not state["item"]["is_favorite"]}, busy_control=e.control)

    def open_poster_zoom(e):
        src = (state["item"] or state["catalog"]).get("poster_url") or state["details"].get("poster_url")
        open_zoom_dialog(page, api, src, 430, size="w780")

    # Size reason: over the limits until BACKLOG B36 splits it.
    def build():  # noqa: C901, PLR0912, PLR0914, PLR0915 until BACKLOG B36 splits it
        item, cat, details = state["item"], state["catalog"], state["details"]
        source = item or cat
        set_bar_title(title_text, display_title())

        fav_button.visible = item is not None
        if item:
            fav_button.icon = ft.Icons.FAVORITE if item["is_favorite"] else ft.Icons.FAVORITE_BORDER
            fav_button.icon_color = ft.Colors.ERROR if item["is_favorite"] else None
            fav_button.on_click = toggle_favorite

        backdrop_url = source.get("backdrop_url") or details.get("backdrop_url")
        # a banner still shows (as an "add backdrop" placeholder) for owned
        # items even without a backdrop_url, so the poster/title only fall
        # back to their own row for unowned catalog titles, which have no
        # way to set a backdrop at all.
        show_banner = bool(backdrop_url) or item is not None
        # poster shrinks when a banner is shown: it then sits inside the
        # hero banner (overlapping the art) instead of taking its own row, so
        # the banner's height replaces the old header row rather than adding
        # to it.
        poster_w, poster_h = (92, 138) if show_banner else (120, 180)
        poster_content = poster_image(
            api,
            source.get("poster_url") or details.get("poster_url"),
            ft.Icons.MOVIE,
            width=poster_w,
            height=poster_h,
            size=None,
            border_radius=10,
            icon_size=40,
        )
        poster = ft.GestureDetector(content=poster_content, on_tap=open_poster_zoom, mouse_cursor=ft.MouseCursor.CLICK)
        if item:

            def on_poster_changed(updated: dict):
                state["item"] = updated
                build()

            poster = ft.Stack(
                [
                    poster,
                    corner_edit_button(
                        ft.Icons.IMAGE_OUTLINED,
                        _("Change poster"),
                        lambda e: open_poster_picker(page, api, state["item"], on_poster_changed),
                        bottom=4,
                        right=4,
                    ),
                ],
                width=poster_w,
                height=poster_h,
            )

        year = source.get("year") or details.get("year")

        # not-yet-released badge: details.get("release_date") is the catalog's raw
        # release/first-air date (film or show alike — see the backend's catalog details
        # _map_details), preferred over source's own release_date since it's
        # only ever populated for linked films (Title.release_date is
        # "film-only" per models.py, tv release timing lives in
        # next_episode_air_date instead).
        theme_accents = accents(page)
        release_date_raw = details.get("release_date") or source.get("release_date")
        upcoming_label, upcoming_date = upcoming_fact(release_date_raw, _)
        upcoming_badge = (
            countdown_pill(f"{upcoming_label} · {upcoming_date}", theme_accents["yellow"]) if upcoming_label else None
        )

        show_status = details.get("show_status") or source.get("show_status")
        # Same facts a TV show's own info section shows (season/episode
        # count, ongoing/ended status + end year) — computed here, ahead of
        # facts_text below, so the share card can carry the identical list
        # instead of a second copy of this logic. total_seasons/
        # total_episodes/last_air_year never live on the lightweight
        # catalog/library row, only in `details`. status_ended is None
        # unless a status fact was actually appended (a film, or a show
        # with no recognized show_status, has none).
        facts, status_ended = show_facts({**details, "show_status": show_status}, _)

        # Grade badge is Renar's community average, falling back to TMDB;
        # share_title_card swaps in the viewer's own rating (own_rating
        # below) when they turned that on in Profile. state["ratings"] is
        # only populated once load() has fetched it; the share button
        # simply shows the badge's empty state until then.
        share_ratings = state["ratings"]
        share_rating: int | float | None = share_ratings.get("average")
        share_rating_source = "renar" if share_rating else None
        if not share_rating:
            share_rating = details.get("vote_average") or cat.get("vote_average")
            share_rating_source = "tmdb" if share_rating else None
        share_button.on_click = lambda e: share_title_card(
            page,
            api,
            TitleCard(
                title=display_title(),
                poster_url=source.get("poster_url") or details.get("poster_url"),
                backdrop_url=backdrop_url,
                year=year,
                rating=share_rating,
                rating_source=share_rating_source,
                kind=_(kind_label(media_type())),
                extra_meta=facts,
                show_ended=status_ended,
            ),
            # read at tap time: the user may have rated since this was built,
            own_rating=clamp_rating((state["item"] or {}).get("rating")),
        )
        add_to_list_button.on_click = lambda e: open_add_to_list_dialog(
            page, api, notify, media_type(), title_id(), canonical_title()
        )
        title_line = ft.Text(
            display_title() + (f" ({year})" if year else ""),
            size=20,
            weight=ft.FontWeight.BOLD,
            max_lines=4,
            overflow=ft.TextOverflow.ELLIPSIS,
            # takes the width left beside the poster: without it a long name ran off the banner on one line
            expand=True,
            color=ft.Colors.WHITE if backdrop_url else None,
        )

        # the poster + title reuse the banner's own space instead of sitting
        # in a second row beneath it
        backdrop_overlay = ft.Row(
            [poster, title_line],
            spacing=14,
            vertical_alignment=ft.CrossAxisAlignment.END,
        )

        backdrop_edit_button = None
        if item:

            def on_backdrop_changed(updated: dict):
                state["item"] = updated
                build()

            backdrop_edit_button = corner_edit_button(
                ft.Icons.IMAGE_OUTLINED,
                _("Change backdrop"),
                lambda e: open_backdrop_picker(page, api, state["item"], on_backdrop_changed),
                top=10,
                right=10,
            )

        backdrop = backdrop_banner(
            page, api, backdrop_url, overlay_content=backdrop_overlay, edit_button=backdrop_edit_button
        )

        # ---------- info: what the title itself is ----------
        # Genres first — the fastest "what kind of thing is this" scan —
        # then the compact facts line, then ratings last, since a score is
        # an opinion about the thing, not a fact describing it. All three
        # stay outside the tracking card below: this is about the title,
        # not about what the viewer has done with it.
        genres = details.get("genres") or source.get("genres") or []
        genre_chips = ft.Row(
            [
                ft.Container(
                    content=ft.Text(g, size=12),
                    padding=ft.Padding(left=10, right=10, top=4, bottom=4),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=14,
                )
                for g in genres
            ],
            scroll=ft.ScrollMode.AUTO,
            spacing=6,
        )

        # Runtime is shown on its own, right before the overview, rather than
        # folded into facts_text with the rest — see body.controls below.
        runtime = details.get("runtime_minutes") or source.get("runtime_minutes")
        runtime_text = ft.Text(
            (_("{n} min") if media_type() == "film" else _("~{n} min/ep")).format(n=runtime) if runtime else "",
            size=13,
            color=ft.Colors.ON_SURFACE_VARIANT,
            visible=bool(runtime),
        )

        # show_facts() always appends the ongoing/ended fact last, when
        # there is one — colored green/red like the share cards' own
        # cards already do, rather than blending into the same dim color as
        # the season/episode-count facts around it.
        if status_ended is not None and facts:
            # the lifted text shade, so the span reads on the surface and its halo matches the colour
            status_color = text_accent(page, "red") if status_ended else text_accent(page, "green")
            lead = " · ".join(facts[:-1])
            spans = []
            if lead:
                spans.append(ft.TextSpan(lead + " · ", style=ft.TextStyle(color=ft.Colors.ON_SURFACE_VARIANT)))
            spans.append(ft.TextSpan(facts[-1], style=accent_text_style(status_color)))
            facts_text = ft.Text(spans=spans, size=13, visible=bool(facts))
        else:
            facts_text = ft.Text(" · ".join(facts), size=13, color=ft.Colors.ON_SURFACE_VARIANT, visible=bool(facts))

        vote = details.get("vote_average") or cat.get("vote_average")
        vote_count = details.get("vote_count") or cat.get("vote_count") or 0
        ratings = state["ratings"]
        renar_avg = ratings.get("average")
        renar_count = ratings.get("count") or 0
        # Build (source, value) pairs in display order: Overall, Renar, TMDB.
        # A future source is just another pair appended here — no other change.
        badge_pairs: list[tuple[str | None, int | float | None, str | None]] = []
        if renar_avg and vote:
            # Weighted by how many votes actually back each source, so a
            # score from 5000 TMDB voters isn't diluted 50/50 against
            # Renar's average from a handful of users (or vice versa).
            total_votes = renar_count + vote_count
            if total_votes > 0:
                overall = (float(renar_avg) * renar_count + float(vote) * vote_count) / total_votes
            else:
                overall = (float(renar_avg) + float(vote)) / 2
            badge_pairs.append(("overall", round(overall), None))
        if renar_avg:
            # count is context for this specific badge, so it rides as a
            # tooltip on it — a bare "N ratings" floating next to the row
            # had no visible link to which badge it was about.
            renar_tip = (
                _("1 rating" if renar_count == 1 else "{count} ratings").format(count=renar_count)
                if renar_count
                else None
            )
            badge_pairs.append(("renar", renar_avg, renar_tip))
        if vote:
            badge_pairs.append(("tmdb", vote, None))
        scores_row = rating_badges_row(page, badge_pairs)
        scores_row.visible = bool(badge_pairs)

        # ---------- tracking: what the viewer has done with it ----------
        def pick_status(e):
            if getattr(e.control, "_renar_busy", False):
                # a status save is on its way: the second pick is not sent, and the picker goes back to what is stored
                e.control.value = state["item"]["status"]
                page.update()
                return
            patch_item({"status": e.control.value}, busy_control=e.control)

        if item:
            status_dd = ft.Dropdown(
                label=_("Status"),
                value=item["status"],
                width=170,
                dense=True,
                options=[
                    ft.dropdown.Option(v, _(lbl)) for v, lbl in status_options(media_type(), show_status=show_status)
                ],
                on_select=pick_status,
            )

            def rate_show(e):
                open_rating_dialog(
                    page,
                    _("Rate {name}").format(name=display_title()),
                    clamp_rating(item.get("rating")),
                    on_save=lambda v: patch_item({"rating": v}, needs_summary=True),
                )

            rw_count = state.get("rewatch_count") or 0
            item_rating = clamp_rating(item.get("rating"))
            grade_btn = rating_icon_button(
                item_rating,
                tooltip=(_("Your rating: {rating}/100").format(rating=item_rating) if item_rating else _("Rate")),
                on_click=rate_show,
                # Long-press opens per-rewatch rating history once there is more
                # than one watch-through to compare — mirrors rewatch_show_btn's
                # tap/long-press split so both toolbar buttons use the same idiom.
                on_long_press=rating_history_show if rw_count > 0 else None,
                label=str(item_rating) if item_rating else _("Rate"),
            )
            # A rewatch is by definition a repeat watch — logging one before
            # the title has ever been finished would claim a watch-through
            # that never happened (the backend rejects this too, see
            # routers/media.py's rewatch()). Long-press still opens the
            # history unconditionally — harmless with zero rewatches, shows
            # "No rewatches yet".
            title_finished = item.get("status") == "completed"
            rewatch_show_btn = rewatch_icon_button(
                rw_count,
                tooltip=(
                    _("Tap to log a rewatch · long-press to see/remove past rewatches")
                    if title_finished
                    else _("Mark this as finished before rewatching it")
                ),
                on_click=rewatch_show if title_finished else None,
                on_long_press=rewatch_history_show,
                label=_("{n}×").format(n=rw_count) if rw_count else _("Rewatch"),
            )
            rewatch_show_btn.disabled = not title_finished
            rewatch_show_btn.opacity = 1.0 if title_finished else 0.4
            status_box = ft.Container(
                content=status_dd,
                bgcolor=ft.Colors.SURFACE,
                border_radius=10,
                padding=6,
            )
            action_controls = [
                ft.Row(
                    [status_box, grade_btn, rewatch_show_btn],
                    alignment=ft.MainAxisAlignment.START,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=12,
                ),
            ]
            action_controls += film_watch_controls()

            if item["media_type"] == "tv_show" and item.get("total_episodes"):
                eps = item.get("episodes_watched") or 0
                total = item["total_episodes"]
                pr = min(1.0, eps / total)
                action_controls.append(
                    ft.Column(
                        [
                            ft.ProgressBar(
                                value=pr, color=ft.Colors.PRIMARY, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST
                            ),
                            ft.Text(
                                (
                                    _("{eps}/{total} episode · {pct}%")
                                    if total == 1
                                    else _("{eps}/{total} episodes · {pct}%")
                                ).format(eps=eps, total=total, pct=round(pr * 100)),
                                size=11,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            ),
                        ],
                        spacing=3,
                    )
                )
            action_controls.append(summary_text)
            action_area = ft.Column(action_controls, spacing=8)
        else:
            status_dd = ft.Dropdown(
                label=_("Status"),
                value="want_to_watch",
                width=170,
                dense=True,
                options=[
                    ft.dropdown.Option(v, _(lbl))
                    for v, lbl in active_status_options(media_type(), show_status=show_status)
                ],
            )

            add_btn = ft.IconButton(ft.Icons.ADD, tooltip=_("Add to library"), icon_color=ft.Colors.PRIMARY)

            def add(e):
                payload = {
                    "media_type": media_type(),
                    "title": canonical_title(),
                    "year": cat.get("year") or details.get("year"),
                    "poster_url": cat.get("poster_url") or details.get("poster_url"),
                    "title_id": cat.get("title_id"),
                    "url": cat.get("url"),
                    "status": status_dd.value,
                    "runtime_minutes": details.get("runtime_minutes"),
                    "total_episodes": details.get("total_episodes"),
                    "genres": details.get("genres"),
                }

                def do_add():
                    state["item"] = api.create_media(payload)

                def on_added():
                    notify(_('Added "{title}" to your library').format(title=display_title()))
                    # mirrors create_media's own last_watched_at condition —
                    # adding straight in as watching/completed can put it on
                    # Home's watch-next row immediately.
                    if payload.get("status") in ("watching", "completed"):
                        api.cache_invalidate("home")
                    refresh_summary()
                    build_episodes()
                    build()

                run_action(
                    page,
                    api,
                    do_add,
                    on_error=lambda msg: notify(msg, error=True),
                    unreachable_msg=_("Cannot reach server"),
                    on_success=on_added,
                    busy_control=add_btn,
                )

            add_btn.on_click = add
            action_area = ft.Row(
                [
                    status_dd,
                    add_btn,
                ],
                alignment=ft.MainAxisAlignment.START,
                spacing=8,
            )

        if source.get("url"):
            action_area.controls.append(
                ft.IconButton(
                    ft.Icons.OPEN_IN_NEW,
                    tooltip=_("Open link"),
                    on_click=lambda e, u=source["url"]: open_url(page, u),
                )
            )

        # No outer card here: status/grade/rewatch each carry their own box
        # now, so a second enclosing card behind all three just looked like
        # a box unifying boxes — action_area is used as-is.
        tracking_area = action_area

        info_column = ([upcoming_badge] if upcoming_badge else []) + [
            genre_chips,
            facts_text,
            tracking_area,
            ft.Container(height=10, visible=bool(genre_chips.controls or facts_text.visible or scores_row.visible)),
            scores_row,
        ]
        if backdrop:
            # poster + title already live inside the banner above; this block
            # is just the rest of the facts, so the banner's space isn't
            # duplicated by a second poster/title row underneath it
            header = ft.Column(info_column, spacing=8)
        else:
            header = ft.Row(
                [
                    poster,
                    ft.Column([title_line, *info_column], spacing=8, expand=True),
                ],
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.START,
            )

        overview = details.get("overview") or cat.get("overview")
        tagline = details.get("tagline") or source.get("tagline")
        cast = state["credits"].get("cast") or []
        directors = state["credits"].get("directors") or []
        body.controls = ([backdrop] if backdrop else []) + [header]
        if runtime_text.visible:
            body.controls += [runtime_text]
        if overview:
            body.controls += [section(_("Overview"))]
            if tagline:
                body.controls += [ft.Text(tagline, size=13, italic=True, color=ft.Colors.ON_SURFACE_VARIANT)]
            body.controls += [ft.Text(overview, size=14)]
        if cast or directors:
            cast_controls = [section(_("Cast & crew"))]
            if cached["cast_row"] is None:
                is_creator = state["credits"].get("director_role") == _CREATOR_ROLE
                director_role = _("Creator") if is_creator else _("Director")
                people = [{**d, "character": director_role} for d in directors] + cast
                cached["cast_row"] = build_people_row(people, api)
            cast_controls.append(cached["cast_row"])
            body.controls += cast_controls
        body.controls += [episodes_section] if episodes_section.controls else []
        body.controls += [cached.setdefault("based_on", link_slot())]
        if cached["comments"] is None:
            cached["comments"] = build_comments(
                page,
                api,
                notify,
                media_type(),
                title_id(),
                canonical_title(),
                scroll_container=body,
                poster_url=source.get("poster_url") or details.get("poster_url"),
                kind=_(kind_label(media_type())),
            )
        if cached["reviews"] is None:
            cached["reviews"] = build_reviews(
                page,
                api,
                notify,
                media_type(),
                title_id(),
                canonical_title(),
                can_review=bool(state.get("can_review")),
                poster_url=source.get("poster_url") or details.get("poster_url"),
                kind=_(kind_label(media_type())),
            )
        if cached["activity_tabs"] is None:
            # Comments and Reviews used to stack one under the other — two
            # long lists competing for the same scroll. A tab switch instead
            # of a second header: the reader picks one at a time, same idiom
            # as social_view's Feed/Find/Following tabs.
            activity_content = ft.Container(content=cached["comments"])

            tab_touched = {"value": False}  # a tap made while the saved tab is being read is the one that counts

            def on_activity_tab_change(e: ft.ControlEvent):
                tab_touched["value"] = True
                activity_content.content = cached["comments"] if e.control.selected_index == 0 else cached["reviews"]
                page.run_task(save_activity_tab, e.control.selected_index, api.user_id)
                page.update()

            activity_tabs = ft.Tabs(
                length=2,
                selected_index=0,
                on_change=on_activity_tab_change,
                content=ft.TabBar(
                    tabs=[
                        ft.Tab(label=_("Comments"), icon=ft.Icons.CHAT_BUBBLE_OUTLINE),
                        ft.Tab(label=_("Reviews"), icon=ft.Icons.RATE_REVIEW_OUTLINED),
                    ]
                ),
            )
            cached["activity_tabs"] = ft.Column([activity_tabs, activity_content], spacing=10)

            async def restore_activity_tab():
                index = await load_activity_tab(api.user_id)
                if index in (0, 1) and not tab_touched["value"] and index != activity_tabs.selected_index:
                    activity_tabs.selected_index = index
                    activity_content.content = cached["comments"] if index == 0 else cached["reviews"]
                    page.update()

            page.run_task(restore_activity_tab)
        body.controls += [cached["activity_tabs"]]
        page.update()

        if scroll_state["pixels"] > 0:

            async def restore_scroll():
                await body.scroll_to(offset=scroll_state["pixels"], duration=0)

            page.run_task(restore_scroll)

    # ---------- load ----------

    # newest load wins: a reload, a relink or a start over the same page must not be painted over by an older
    # load that answers late, so every load checks it is still the newest before it writes or paints
    latest = {"token": None}

    # Size reason: over the limits until BACKLOG B36 splits it.
    def load():  # noqa: C901, PLR0911, PLR0912, PLR0915 until BACKLOG B36 splits it
        token = latest["token"] = object()
        try:
            if ctx.get("item_id"):
                item = api.get_media(ctx["item_id"])
            elif state["catalog"].get("title_id"):
                item = api.get_media_by_title(state["catalog"]["title_id"])
            else:
                item = state["item"]
        except ApiError as err:
            if handle_401(page, api, err) or latest["token"] is not token:
                return
            body.controls = [failure_with_retry(page, api_error_message(err, _), reload)]
            page.update()
            return
        except Exception:
            log_api_failure(_log, "could not load title source")
            if latest["token"] is not token:
                return
            body.controls = [failure_with_retry(page, _("Could not load this title"), reload)]
            page.update()
            return
        if latest["token"] is not token:
            return
        state["item"] = item

        # details, credits and ratings are independent — fetch them at once so
        # the spinner shows for one round-trip, not three. A manually-entered
        # item with no title_id has neither and falls back to the catalog/item
        # fields already in `source` (see build()).
        fetches = {
            "ratings": lambda: api.title_ratings(media_type(), title_id(), canonical_title()),
            "can_review": lambda: api.me().get("can_review", False),
            "film_watch": lambda: film_watch_date(api, state["item"]),
        }
        if media_type() in ("film", "tv_show") and title_id():
            fetches["details"] = _unless_not_in_catalog(
                lambda: api.catalog_details(title_id(), language=get_lang(page))
            )
            fetches["credits"] = _unless_not_in_catalog(lambda: api.catalog_credits(title_id()))
        fetched = _run_fetches(page, api, fetches)
        if fetched is None or latest["token"] is not token:
            return
        results, failed = fetched
        state.update(results)
        state["details_failed"] = "details" in failed
        state["not_in_catalog"] = "details" in results and state["details"] is None
        for key in ("details", "credits"):
            state[key] = state[key] or {}

        # for tracked shows with seasons, load_season (via build_episodes)
        # fetches the watched list and applies the summary itself — a separate
        # refresh_summary would fetch the exact same data twice
        will_load_season = bool(
            state["item"] and media_type() == "tv_show" and title_id() and state["details"].get("seasons")
        )
        if latest["token"] is not token:
            return
        if not will_load_season:
            refresh_summary()
        if latest["token"] is not token:
            return
        build_episodes(initial=True)
        if latest["token"] is not token:
            return
        build()
        if media_type() in ("film", "tv_show") and title_id():
            page.run_thread(lambda: fill_based_on(page, api, title_id(), slot=cached["based_on"]))

    def reload(e=None):
        body.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    view = themed_view(
        page,
        route="/title",
        appbar=ft.AppBar(
            leading=back_button(page, back_route),
            title=title_text,
            actions=[add_to_list_button, share_button, fav_button],
        ),
        controls=[body],
        padding=16,
    )
    body.controls = [loading_row(page)]
    page.run_thread(load)
    return view
