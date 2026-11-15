#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/13 15:47:29.504115
Revised: 2026/11/14 16:40:51.173296

Flet-facing half of the Share feature: builds a card via share_image.py off
the UI thread, then hands it to the platform's native share sheet, falling
back to a clipboard image copy where the share sheet isn't available.
"""

import logging

import flet as ft

import share_image
from api_client import ApiClient, log_api_failure
from i18n import tr
from share_prefs import load_share_own_rating, pick_share_rating
from views.ui import make_notifier

_log = logging.getLogger(__name__)


def _do_share(page: ft.Page, path, share_title: str) -> None:
    """Card image already on disk — hand it to the platform. Tries the
    native share sheet first (Android/iOS, and Windows on a recent enough
    Flet/share_plus); if that's unsupported on this platform, falls back to
    putting the image bytes straight on the clipboard (Android/iOS/web —
    see ft.Clipboard.set_image's own platform list). Desktop gets neither
    today; see BACKLOG.md's Share entry."""
    _ = tr(page)
    notify = make_notifier(page)

    async def go():
        try:
            await ft.Share().share_files([ft.ShareFile(path=str(path))], title=share_title)
            return
        except Exception:
            _log.info("native share sheet unavailable, falling back to clipboard", exc_info=True)
        try:
            await ft.Clipboard().set_image(path.read_bytes())
            notify(_("Copied share image to clipboard"))
        except Exception:
            _log.warning("could not share or clipboard-copy the share image", exc_info=True)
            notify(_("Sharing images isn't supported on this device"), error=True)

    page.run_task(go)


def share_title_card(
    page: ft.Page,
    api: ApiClient,
    *,
    title: str,
    poster_url: str | None,
    backdrop_url: str | None = None,
    year: int | str | None = None,
    air_date: str | None = None,
    rating: int | float | None = None,
    rating_source: str | None = None,
    kind: str | None = None,
    show_name: str | None = None,
    show_status: tuple[str, bool] | None = None,
    episode_label: str | None = None,
    extra_meta: list[str] | None = None,
    status_ended: bool | None = None,
    episode_status_kind: str | None = None,
    own_rating: int | None = None,
) -> None:
    """Build and share a title/episode card (backdrop + poster + title, plus
    a grade badge). The badge shows `rating`/`rating_source`, the aggregate
    the caller resolved (Renar community average, falling back to TMDB),
    unless the viewer chose to share their own rating (share_prefs.py) and
    has one: then it shows `own_rating`, the viewer's grade for this title
    or episode. Card generation touches the network (backdrop/poster fetch)
    and Pillow (CPU-bound compose), so it runs off the UI thread — the share
    sheet itself is only opened once the file is ready on disk."""
    _ = tr(page)
    notify = make_notifier(page)

    def work(rating=rating, rating_source=rating_source):
        try:
            path = share_image.build_title_card(
                api,
                title=title,
                poster_url=poster_url,
                backdrop_url=backdrop_url,
                year=year,
                air_date=air_date,
                rating=rating,
                rating_source=rating_source,
                kind=kind,
                show_name=show_name,
                show_status=show_status,
                episode_label=episode_label,
                extra_meta=extra_meta,
                status_ended=status_ended,
                episode_status_kind=episode_status_kind,
            )
        except Exception:
            log_api_failure(_log, "could not build title share card for %r", title)
            notify(_("Could not create share image"), error=True)
            return
        _do_share(page, path, title)

    if own_rating is None:
        page.run_thread(work)  # nothing of the viewer's to show: no preference to read
        return

    async def with_preference():
        use_own = await load_share_own_rating(api)
        page.run_thread(work, *pick_share_rating(own_rating, rating, rating_source, use_own))

    page.run_task(with_preference)


def share_season_card(
    page: ft.Page,
    api: ApiClient,
    *,
    season_label: str,
    show_title: str,
    season_title: str,
    meta: str | None = None,
    backdrop_url: str | None = None,
    poster_url: str | None = None,
    extra_meta: list[str] | None = None,
    season_status_kind: str | None = None,
    show_status: tuple[str, bool] | None = None,
    rating: int | None = None,
) -> None:
    """Build and share a season card (show's backdrop + season/show poster +
    season title, plus the viewer's own season grade as `rating` when they
    have given one). Same off-UI-thread shape as share_title_card above."""
    _ = tr(page)
    notify = make_notifier(page)

    def work():
        try:
            path = share_image.build_season_card(
                api,
                season_label=season_label,
                show_title=show_title,
                season_title=season_title,
                meta=meta,
                backdrop_url=backdrop_url,
                poster_url=poster_url,
                extra_meta=extra_meta,
                season_status_kind=season_status_kind,
                show_status=show_status,
                rating=rating,
            )
        except Exception:
            log_api_failure(_log, "could not build season share card for %r", season_title)
            notify(_("Could not create share image"), error=True)
            return
        _do_share(page, path, season_title)

    page.run_thread(work)


def share_episode_grid_card(
    page: ft.Page,
    api: ApiClient,
    *,
    show_title: str,
    load_seasons,
    kind: str | None = None,
    source_label: str | None = None,
    poster_url: str | None = None,
    backdrop_url: str | None = None,
) -> None:
    """Build and share the whole-show episode-grade grid card.

    `load_seasons()` returns the `(season number, grades)` list
    build_episode_grid_card draws; it is called here, off the UI thread,
    because gathering a whole show's grades means several requests. If it
    raises, or finds no episode at all, the user is told and nothing is
    shared. Same off-UI-thread shape as share_title_card above."""
    _ = tr(page)
    notify = make_notifier(page)

    def work():
        try:
            seasons = load_seasons()
        except Exception:
            log_api_failure(_log, "could not load episode grades for %r", show_title)
            notify(_("Could not load episode grades"), error=True)
            return
        if not any(grades for _number, grades in seasons):
            notify(_("No episodes to show yet"), error=True)
            return
        try:
            path = share_image.build_episode_grid_card(
                api,
                show_title=show_title,
                seasons=seasons,
                kind=kind,
                source_label=source_label,
                poster_url=poster_url,
                backdrop_url=backdrop_url,
            )
        except Exception:
            log_api_failure(_log, "could not build episode grid share card for %r", show_title)
            notify(_("Could not create share image"), error=True)
            return
        _do_share(page, path, show_title)

    page.run_thread(work)


def share_comment_card(
    page: ft.Page,
    api: ApiClient,
    *,
    title: str,
    poster_url: str | None,
    comment_text: str,
    author_name: str,
    author_avatar: str | None = None,
    author_ring_color: str | None = None,
    author_name_color: str | None = None,
    author_badge: str | None = None,
    author_seen: bool = False,
    author_rating: int | None = None,
    created_at: str | None = None,
    likes: int = 0,
    dislikes: int = 0,
    kind: str | None = None,
    show_title: str | None = None,
    episode_label: str | None = None,
) -> None:
    """Build and share a comment card (the quote, author identity, reactions,
    and what it was commented on). `show_title`/`episode_label` are only
    passed for an episode comment (see comments_widget.build_comments) —
    `title` there is just the episode's own name. `author_seen`/
    `author_rating` are the commenter's own watch state and personal grade
    for this title/episode — see comments.py's `_build_watch_info` — never
    another user's or TMDB's. Same off-UI-thread shape as share_title_card
    above."""
    _ = tr(page)
    notify = make_notifier(page)

    def work():
        try:
            path = share_image.build_comment_card(
                api,
                title=title,
                poster_url=poster_url,
                comment_text=comment_text,
                author_name=author_name,
                author_avatar=author_avatar,
                author_ring_color=author_ring_color,
                author_name_color=author_name_color,
                author_badge=author_badge,
                author_seen=author_seen,
                author_rating=author_rating,
                created_at=created_at,
                likes=likes,
                dislikes=dislikes,
                kind=kind,
                show_title=show_title,
                episode_label=episode_label,
            )
        except Exception:
            log_api_failure(_log, "could not build comment share card for %r", title)
            notify(_("Could not create share image"), error=True)
            return
        _do_share(page, path, title)

    page.run_thread(work)
