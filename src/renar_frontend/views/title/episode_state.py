#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:23:57.748186
Revised: 2026/12/14 03:44:10.380394

The plain records the episode screen passes between its modules: the show it was opened for, an episode's position,
what one build of the screen was drawn for, and the facts the share button reads. No flet and no network here.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import NamedTuple, Protocol

import flet as ft

from api_client import ApiClient


class Position(NamedTuple):
    """A (season, episode) pair. It compares equal to the plain tuple, so it can index the watch dicts directly."""

    season: int
    episode: int


def watched_index(rows: Iterable[dict]) -> dict[Position, dict]:
    """The server's watch records of one show, keyed by (season, episode). The one place that builds this index: the
    screen, its loads, the history refresh and the episode grid all read it through here."""
    return {Position(w["season"], w["episode"]): w for w in rows}


@dataclass(frozen=True)
class ShowRef:
    """The show the episode screen was opened from. `item_id` is None when the show is not in the user's library."""

    title_id: int | None
    item_id: int | None
    title: str
    poster_url: str | None
    status: tuple[str, bool] | None


@dataclass(frozen=True)
class EpisodeRef:
    """Where the episode screen starts: the show, the episode it opens on, and the route the back button returns to."""

    show: ShowRef
    position: Position
    back_route: str


@dataclass(frozen=True)
class EpisodeSnapshot:
    """What one build of the screen was drawn for. Its handlers act on this episode, never on whichever one is on
    screen by the time they run."""

    here: Position
    ep: dict
    watch: dict | None
    comments: object


@dataclass(frozen=True)
class ShareFacts:
    """The values the share button passes on, worked out when the screen is built."""

    still_url: str | None
    aired_on: str
    rating: int | float | None
    rating_source: str | None
    status_text: str | None
    status_kind: str | None


class ScreenPort(Protocol):
    """What the episode screen's helper modules need from the screen. They take this rather than the screen class,
    so the screen can import them without a cycle."""

    page: ft.Page
    api: ApiClient
    show: ShowRef
    state: dict
    cached: dict
    body: ft.Column
    share_button: ft.IconButton
    notify: Callable[..., None]
    season: int
    episode: int

    def set_watch(self, where: tuple[int, int], watch: dict | None) -> None: ...

    def apply_watched(self, watched_data: dict) -> None: ...

    def repaint(self) -> None: ...

    def reload(self, e: object = None) -> None: ...

    def refresh_ep_ratings(self, where: Position, *, quiet: bool = False) -> None: ...

    def build(self) -> None: ...
