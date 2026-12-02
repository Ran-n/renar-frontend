#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:12:41.339742
Revised: 2026/11/30 08:43:33.530477

Title and season share cards: what each card says and how its facts are coloured. The layout itself lives in
share_hero.py.
"""

from dataclasses import dataclass
from pathlib import Path

from api_client import ApiClient
from share_badges import Grade
from share_hero import HeroCard, _hero_card
from share_palette import _AQUA, _BLUE, _FG_DIM, _GREEN, _RED


@dataclass(frozen=True)
class TitleCard:
    """What a title or episode card shows. `rating`/`rating_source` are the aggregate the caller resolved (Renar's
    community average, falling back to TMDB), never the viewer's own grade. `extra_meta` are pre-resolved facts; its
    last line is coloured by `show_ended` (a title or library card: green while going, red once ended, none when
    unknown) or by `episode_status_kind` (`"aired"` green, `"unaired"` blue; an episode card). `episode_label` leads
    the title; `show_name` and `show_status` (`(text, ended)`) form the bigger subtitle row of an episode card."""

    title: str
    poster_url: str | None
    backdrop_url: str | None = None
    year: int | str | None = None
    air_date: str | None = None
    rating: int | float | None = None
    rating_source: str | None = None
    kind: str | None = None
    show_name: str | None = None
    show_status: tuple[str, bool] | None = None
    episode_label: str | None = None
    extra_meta: list[str] | None = None
    show_ended: bool | None = None
    episode_status_kind: str | None = None


@dataclass(frozen=True)
class SeasonCard:
    """What a season card shows: the `season_label` eyebrow (already translated), the show's name and optional status
    (`show_status`), the season's own `season_title`, its `meta` (episode count), the `extra_meta` facts and the
    season's own `season_status_kind` (`"unaired"`, `"airing"` or `"aired"`). `rating` is the viewer's own grade for the
    season, the only season-level grade there is; it is left off while the season is ungraded."""

    season_label: str
    show_title: str
    season_title: str
    meta: str | None = None
    backdrop_url: str | None = None
    poster_url: str | None = None
    extra_meta: list[str] | None = None
    season_status_kind: str | None = None
    show_status: tuple[str, bool] | None = None
    rating: int | None = None


def _status_colored_meta(
    lead_lines: list[str], extra: list[str], status_color: tuple[int, int, int] | None
) -> list[tuple[str, tuple[int, int, int]]]:
    """One dim `(fact, color)` pair per `lead_lines` entry, each its own
    line, followed by one per `extra` fact — dim, except the last one when
    `status_color` is given. The status fact is always appended last when
    there is one, so callers resolve it to a colour themselves. Shared by
    build_title_card and build_season_card so the two never drift apart on
    the "one fact per line, status fact last" layout rule."""
    meta_lines: list[tuple[str, tuple[int, int, int]]] = [(line, _FG_DIM) for line in lead_lines if line]
    for i, fact in enumerate(extra):
        is_status_fact = status_color is not None and i == len(extra) - 1
        meta_lines.append((fact, status_color if is_status_fact else _FG_DIM))
    return meta_lines


def _title_status_color(card: TitleCard) -> tuple[int, int, int] | None:
    """The colour of a title or episode card's status fact: a show's run is green while going and red once ended; an
    episode is green once aired and blue while unaired (on the calendar, not bad news)."""
    if card.show_ended is not None:
        return _RED if card.show_ended else _GREEN
    if card.episode_status_kind is not None:
        return _GREEN if card.episode_status_kind == "aired" else _BLUE
    return None


def build_title_card(api: ApiClient, card: TitleCard) -> Path:
    """Title/episode share card — see `_hero_card`. Grade badge is Renar's community average, falling back to TMDB,
    never the viewer's own personal rating. Shared by the title page, the episode page and library cards."""
    lead_lines = [str(bit) for bit in (card.air_date or card.year,) if bit]
    extra = [str(bit) for bit in (card.extra_meta or []) if bit]
    # The episode tag ("3×01") leads the title itself, same line, rather than sitting as its own fact line below.
    display_title = f"{card.episode_label} · {card.title}" if card.episode_label else card.title
    hero = HeroCard(
        backdrop_url=card.backdrop_url,
        poster_url=card.poster_url,
        eyebrow=card.kind,
        subtitle=card.show_name,
        subtitle_status=card.show_status,
        title=display_title,
        meta_lines=_status_colored_meta(lead_lines, extra, _title_status_color(card)),
        badge=Grade(card.rating, card.rating_source),
        out_prefix="title",
    )
    return _hero_card(api, hero)


_SEASON_STATUS_COLORS = {"unaired": _BLUE, "airing": _GREEN, "aired": _AQUA}


def build_season_card(api: ApiClient, card: SeasonCard) -> Path:
    """Season share card — see `_hero_card`. Backdrop is the show's own (seasons have no backdrop of their own), poster
    is the season poster falling back to the show poster (the caller resolves that fallback). Its show status and its
    season status are coloured apart: "airing" green, "unaired" blue and "aired" aqua, so a fully aired season can't be
    mistaken for a still-airing one. The grade badge carries no source mark (it is the viewer's own grade) and is left
    out while the season is ungraded."""
    extra = [str(bit) for bit in (card.extra_meta or []) if bit]
    status_color = _SEASON_STATUS_COLORS.get(card.season_status_kind)
    hero = HeroCard(
        backdrop_url=card.backdrop_url,
        poster_url=card.poster_url,
        eyebrow=card.season_label,
        subtitle=card.show_title,
        subtitle_status=card.show_status,
        title=card.season_title,
        meta_lines=_status_colored_meta([card.meta] if card.meta else [], extra, status_color),
        badge=None if card.rating is None else Grade(card.rating, None),
        out_prefix="season",
    )
    return _hero_card(api, hero)
