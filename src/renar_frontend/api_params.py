#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 01:00:00.000000
Revised: 2026/12/20 17:57:07.402587

Parameter objects for the API client's calls that took too many arguments or flags. Each field is one request value;
the client turns them into the same payloads it always sent.
"""

from dataclasses import dataclass, fields
from datetime import date
from enum import Enum


class _Unset:
    """Marks a premium-style field the caller did not pass: it is left out of the request, unlike an explicit None
    which clears the colour."""

    def __repr__(self) -> str:
        return "UNSET"


UNSET = _Unset()


class TurnstileMode(Enum):
    """Which Turnstile widget page to address: the inline one a WebView loads, or the standalone system-browser tab."""

    EMBED = "embed"
    STANDALONE = "standalone"


@dataclass(frozen=True)
class Registration:
    """The sign-up form. `accepts_terms` is the consent box (Terms, Privacy Policy, age 14+); the server refuses the
    account without it."""

    username: str
    email: str
    password: str
    invite_code: str | None = None
    turnstile_token: str | None = None
    accepts_terms: bool = False


@dataclass(frozen=True)
class ProfileUpdate:
    """A partial profile update: every field left at None is not sent."""

    username: str | None = None
    email: str | None = None
    language: str | None = None
    avatar_b64: str | None = None
    background_b64: str | None = None
    avatar_crop: dict | None = None
    background_crop: dict | None = None
    theme: str | None = None
    show_original_titles: bool | None = None
    home_hero_enabled: bool | None = None
    home_on_launch: bool | None = None
    home_progress_style: str | None = None
    episode_label_style: str | None = None
    has_seen_welcome: bool | None = None

    def payload(self) -> dict:
        """The fields that are set, in declaration order."""
        return {f.name: getattr(self, f.name) for f in fields(self) if getattr(self, f.name) is not None}


@dataclass(frozen=True)
class MediaQuery:
    """The filters of a library listing."""

    media_type: str | None = None
    status_filter: str | None = None
    search: str | None = None
    lang: str | None = None
    favorites_only: bool = False
    order_by: str | None = None
    limit: int | None = None
    offset: int = 0


@dataclass(frozen=True)
class DiaryQuery:
    """One page of the watch log. `since`/`until` bound the watch day, both included; the UTC offsets (minutes east
    of UTC) say which local day each bound is, the opening one at `utc_offset` and the closing one at
    `utc_offset_to`."""

    page: int = 1
    page_size: int = 50
    kind: str | None = None
    since: date | None = None
    until: date | None = None
    lang: str | None = None
    utc_offset: int | None = None
    utc_offset_to: int | None = None


@dataclass(frozen=True)
class EpisodeKey:
    """One episode of a title: the title's `item_id` and the episode's `season` and `episode` numbers."""

    item_id: int
    season: int
    episode: int


@dataclass(frozen=True)
class EpisodeWrite:
    """The watch state written to one episode, with an optional rating."""

    watched: bool = True
    rating: int | None = None


@dataclass(frozen=True)
class BulkEpisodes:
    """Several episodes of one season of a title, all set to `watched`."""

    item_id: int
    season: int
    episodes: list[int]
    watched: bool = True


@dataclass(frozen=True)
class ThreadRef:
    """The discussion a comment or review belongs to: a title by its `title_id` (or by `title` when it has none), and
    for an episode thread its `season` and `episode`."""

    media_type: str
    title_id: int | None
    title: str
    season: int | None = None
    episode: int | None = None


@dataclass(frozen=True)
class PremiumStyle:
    """The premium colours to change. A field left at UNSET is not sent; None clears that colour. The dict fields map
    one tier or status to its colour, and a None entry clears that one."""

    ring_color: object = UNSET
    name_color: object = UNSET
    home_season_color: object = UNSET
    home_series_color: object = UNSET
    countdown_colors: object = UNSET
    status_colors: object = UNSET

    def payload(self) -> dict:
        """The fields that were passed, in declaration order."""
        return {f.name: getattr(self, f.name) for f in fields(self) if getattr(self, f.name) is not UNSET}


@dataclass(frozen=True)
class WatchPlaceKey:
    """Where a watch happened (renar-backend item 66), two separate facts, each None when not said: `screen` is what
    it was seen on ("tv", "computer", "tablet", "phone" or "cinema"), `provider_id` the platform it came from."""

    screen: str | None = None
    provider_id: int | None = None


@dataclass(frozen=True)
class StreamingPlatforms:
    """GET /streaming/providers' answer: `services` as `[{id, name, logo_url, own}]`; `complete` is False when the
    catalog was down and the server answered from its stored copy, so the list is not worth keeping."""

    services: list[dict]
    complete: bool = True
