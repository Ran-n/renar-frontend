#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/13 15:47:29.504115
Revised: 2026/12/08 21:31:36.552640

Flet-facing half of the Share feature: builds a card via the share_*.py modules off
the UI thread, then hands it to the platform's native share sheet, falling
back to a clipboard image copy where the share sheet isn't available.
"""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import replace

import flet as ft

import share_comment
import share_grid_card
import share_title_cards
from api_client import ApiClient, log_api_failure
from i18n import tr
from share_comment_layout import CommentCard
from share_grid_card import GridCard
from share_prefs import load_share_rating_choice, pick_share_rating
from share_title_cards import SeasonCard, TitleCard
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
        # The card is not deleted here: the receiving app may still be reading it once share_files returns.
        # share_files sweeps cards past their maximum age when it makes the next one.
        try:
            await ft.Share().share_files([ft.ShareFile(path=str(path))], title=share_title)
            return
        except Exception:
            _log.info("native share sheet unavailable, falling back to clipboard", exc_info=True)
        try:
            # the card is read off the UI loop: an image is megabytes of disk I/O
            await ft.Clipboard().set_image(await asyncio.to_thread(path.read_bytes))
            notify(_("Copied share image to clipboard"))
        except Exception:
            _log.warning("could not share or clipboard-copy the share image", exc_info=True)
            notify(_("Sharing images isn't supported on this device"), error=True)

    page.run_task(go)


def share_title_card(page: ft.Page, api: ApiClient, card: TitleCard, *, own_rating: int | None = None) -> None:
    """Build and share a title/episode card (backdrop + poster + title, plus a grade badge). The badge shows the
    `card.rating`/`card.rating_source` the caller resolved (Renar community average, falling back to TMDB), unless the
    viewer chose to share their own rating (share_prefs.py) and has one: then it shows `own_rating`, the viewer's grade
    for this title or episode. Card generation touches the network and Pillow, so it runs off the UI thread — the share
    sheet itself is only opened once the file is ready on disk."""
    _ = tr(page)
    notify = make_notifier(page)

    def work(rating=card.rating, rating_source=card.rating_source):
        try:
            path = share_title_cards.build_title_card(api, replace(card, rating=rating, rating_source=rating_source))
        except Exception:
            log_api_failure(_log, "could not build title share card for %r", card.title)
            notify(_("Could not create share image"), error=True)
            return
        _do_share(page, path, card.title)

    if own_rating is None:
        page.run_thread(work)  # nothing of the viewer's to show: no preference to read
        return

    async def with_preference():
        choice = await load_share_rating_choice(api)
        page.run_thread(work, *pick_share_rating(own_rating, card.rating, card.rating_source, choice=choice))

    page.run_task(with_preference)


def share_season_card(page: ft.Page, api: ApiClient, card: SeasonCard) -> None:
    """Build and share a season card (show's backdrop + season/show poster + season title, plus the viewer's own
    season grade when they have given one). Same off-UI-thread shape as share_title_card above."""
    _ = tr(page)
    notify = make_notifier(page)

    def work():
        try:
            path = share_title_cards.build_season_card(api, card)
        except Exception:
            log_api_failure(_log, "could not build season share card for %r", card.season_title)
            notify(_("Could not create share image"), error=True)
            return
        _do_share(page, path, card.season_title)

    page.run_thread(work)


def share_episode_grid_card(page: ft.Page, api: ApiClient, card: GridCard, *, load_seasons: Callable[[], list]) -> None:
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
            log_api_failure(_log, "could not load episode grades for %r", card.show_title)
            notify(_("Could not load episode grades"), error=True)
            return
        if not any(grades for _number, grades in seasons):
            notify(_("No episodes to show yet"), error=True)
            return
        try:
            path = share_grid_card.build_episode_grid_card(api, card, seasons)
        except Exception:
            log_api_failure(_log, "could not build episode grid share card for %r", card.show_title)
            notify(_("Could not create share image"), error=True)
            return
        _do_share(page, path, card.show_title)

    page.run_thread(work)


def share_comment_card(page: ft.Page, api: ApiClient, card: CommentCard) -> None:
    """Build and share a comment card: the quote, its author, the reactions, and what it was commented on (see
    `CommentCard`). `show_title`/`episode_label` are only set for an episode comment (see
    comments_widget.build_comments), and then `title` is just the episode's own name. `author_seen`/`author_rating` are
    the commenter's own watch state and personal grade, never another user's or TMDB's. Same off-UI-thread shape as
    share_title_card above."""
    _ = tr(page)
    notify = make_notifier(page)

    def work():
        try:
            path = share_comment.build_comment_card(api, card)
        except Exception:
            log_api_failure(_log, "could not build comment share card for %r", card.title)
            notify(_("Could not create share image"), error=True)
            return
        _do_share(page, path, card.title)

    page.run_thread(work)
