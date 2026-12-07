#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:23:57.753472
Revised: 2026/12/07 17:22:57.082580

The top of the episode screen: the still with its air-date line, the community and TMDB score badges, the still
edit button and the share button's facts. Every handler reads the screen's state when it runs, not when it is drawn.
"""

import flet as ft

from branding.themes import accents, format_episode_label
from i18n import tr
from media_labels import episode_air_status_fact, format_air_date, is_future_episode
from share import share_title_card
from share_title_cards import TitleCard
from views.title.episode_state import Position, ScreenPort, ShareFacts
from views.title.episode_still_picker import open_episode_still_picker
from views.title.rating_widget import rating_badges_row
from views.ui import backdrop_banner, corner_edit_button, halo_style


def section_label(label: str) -> ft.Text:
    return ft.Text(label, size=16, weight=ft.FontWeight.W_600)


def header_controls(screen: ScreenPort, here: Position, ep: dict) -> list:  # noqa: PLR0914 until BACKLOG B36 splits it
    """The still (or, without one, the name and air line), the score badges when there are any, and the share button's
    handler."""
    _ = tr(screen.page)
    still_url = screen.state["custom_still_url"] or ep.get("still_url")
    edit_button = still_edit_button(screen, here, ep) if screen.show.item_id else None
    air_text, aired_on = air_date_banner(screen, ep, still_url)
    still = backdrop_banner(
        screen.page,
        screen.api,
        still_url,
        overlay_content=_name_and_air(ep, still_url, air_text),
        edit_button=edit_button,
        size="w300",
        zoom_size="original",
    )
    controls = [c for c in [still] if c is not None]
    if still is None:
        controls += [ft.Text(ep["name"], size=20, weight=ft.FontWeight.BOLD), air_text]
    pairs = score_pairs(ep, screen.state["ep_ratings"], _)
    scores_row = rating_badges_row(screen.page, pairs)
    scores_row.visible = bool(pairs)
    if scores_row.visible:
        controls.append(scores_row)
    rating, source = overall_of(pairs, ep, screen.state["ep_ratings"])
    status_text, status_kind = episode_air_status_fact(ep.get("air_date"), _)
    facts = ShareFacts(still_url, aired_on, rating, source, status_text, status_kind)
    screen.share_button.on_click = share_handler(screen, ep, facts)
    return controls


def _name_and_air(ep: dict, still_url: str | None, air_text: ft.Text) -> ft.Column:
    return ft.Column(
        [
            ft.Text(
                ep["name"],
                size=20,
                weight=ft.FontWeight.BOLD,
                color=ft.Colors.WHITE if still_url else None,
                max_lines=2,
            ),
            air_text,
        ],
        spacing=2,
    )


def still_edit_button(screen: ScreenPort, here: Position, ep: dict) -> ft.Control:
    _ = tr(screen.page)

    def on_still_changed(updated: dict):
        if here != (screen.season, screen.episode):
            return  # the viewer moved on; that episode's load reads its own still
        screen.state["custom_still_url"] = updated["still_url"]
        screen.state["custom_still_source_url"] = updated.get("still_source_url")
        screen.repaint()

    state = screen.state
    return corner_edit_button(
        ft.Icons.IMAGE_OUTLINED,
        _("Change episode still"),
        lambda e: open_episode_still_picker(
            screen.page,
            screen.api,
            screen.show.item_id,
            screen.show.tmdb_id,
            here.season,
            here.episode,
            state["custom_still_url"],
            state["custom_still_source_url"],
            ep.get("still_url"),
            on_still_changed,
        ),
        top=10,
        right=10,
    )


def air_date_banner(screen: ScreenPort, ep: dict, still_url: str | None) -> tuple[ft.Text, str]:
    """The air line under the title: a yellow "Unaired · date" callout for an episode not yet on air (a plain date
    otherwise). The disabled watched-checkmark is a quiet guard, not a label a viewer would notice at a glance, so
    this line is what says it is unaired."""
    _ = tr(screen.page)
    unaired_ep = is_future_episode(ep.get("air_date"))
    aired_on = format_air_date(ep["air_date"], _) if ep.get("air_date") else ""
    muted_color = ft.Colors.WHITE_70 if still_url else ft.Colors.ON_SURFACE_VARIANT
    text = ft.Text(
        f"{_('Unaired')} · {aired_on}" if unaired_ep else aired_on,
        size=13,
        color=accents(screen.page)["yellow"] if unaired_ep else muted_color,
        style=halo_style(accents(screen.page)["yellow"]) if unaired_ep else None,
        weight=ft.FontWeight.W_600 if unaired_ep else None,
    )
    return text, aired_on


def score_pairs(ep: dict, ep_ratings: dict, _) -> list[tuple[str | None, int | float | None, str | None]]:
    """The score badges, in order: the overall blend (only when both sources exist), Renar's community average, and
    TMDB's own vote. Each is (kind, value, tooltip)."""
    tmdb_vote = ep.get("vote_average")
    tmdb_vote_count = ep.get("vote_count") or 0
    renar_avg = ep_ratings.get("average")
    renar_count = ep_ratings.get("count") or 0
    pairs: list[tuple[str | None, int | float | None, str | None]] = []
    if renar_avg and tmdb_vote:
        total_votes = renar_count + tmdb_vote_count
        if total_votes > 0:
            overall = (float(renar_avg) * renar_count + float(tmdb_vote) * tmdb_vote_count) / total_votes
        else:
            overall = (float(renar_avg) + float(tmdb_vote)) / 2
        pairs.append(("overall", round(overall), None))
    if renar_avg:
        renar_tip = _("{count} ratings").format(count=renar_count) if renar_count else None
        pairs.append(("renar", renar_avg, renar_tip))
    if tmdb_vote:
        pairs.append(("tmdb", tmdb_vote, None))
    return pairs


def overall_of(pairs: list, ep: dict, ep_ratings: dict) -> tuple[int | float | None, str | None]:
    """The headline rating for the share card and where it came from."""
    renar_avg = ep_ratings.get("average")
    tmdb_vote = ep.get("vote_average")
    rating = pairs[0][1] if pairs and pairs[0][0] == "overall" else (renar_avg or tmdb_vote)
    if renar_avg and tmdb_vote:
        source = "overall"
    elif renar_avg:
        source = "renar"
    elif tmdb_vote:
        source = "tmdb"
    else:
        source = None
    return rating, source


def share_handler(screen: ScreenPort, ep: dict, facts: ShareFacts):
    """The share button's click: the episode's card, with the viewer's own grade read at tap time."""
    _ = tr(screen.page)

    def share(e):
        share_title_card(
            screen.page,
            screen.api,
            TitleCard(
                title=ep["name"],
                poster_url=screen.show.poster_url,
                backdrop_url=facts.still_url,
                air_date=facts.aired_on or None,
                rating=facts.rating,
                rating_source=facts.rating_source,
                # "TV Show · Episode": episodes only ever belong to a TV show, so the
                # eyebrow leads with the media-type word the title/film card uses.
                kind=f"{_('TV Show')} · {_('Episode')}",
                show_name=screen.show.title,
                show_status=screen.show.status,
                episode_label=format_episode_label(
                    screen.state["episode_style"], screen.season, screen.episode, screen.page
                ),
                # the episode's own aired/unaired fact, separate from show_status (the show's production status)
                extra_meta=[facts.status_text] if facts.status_text else None,
                episode_status_kind=facts.status_kind,
            ),
            # the viewer's own grade for this episode, used instead when they
            # chose to share their own rating; read at tap time
            own_rating=(screen.state["watch"] or {}).get("rating"),
        )

    return share
