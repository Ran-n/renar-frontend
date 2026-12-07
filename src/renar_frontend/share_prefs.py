#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/14 00:22:44.296307
Revised: 2026/12/07 17:22:55.616087

Which grade a share card's badge shows.

By default a title or episode card carries the app's aggregate grade
(Renar's community average, falling back to TMDB's). A user can instead put
their own rating on the cards they share: a per-account preference kept on
the device, since it only changes what this client draws.
"""

import logging
from enum import Enum

import flet as ft

from api_client import ApiClient

_log = logging.getLogger(__name__)

_KEY = "renar.share.own_rating"
# The badge's source mark for the viewer's own grade: deliberately not one
# the share cards know a glyph for, so the badge shows the number alone. The
# Renar and TMDB marks mean those sources' averages.
OWN_SOURCE = "own"


class RatingChoice(Enum):
    """Which grade a card's badge shows: the app's aggregate, or the viewer's own grade. Stored on the device as the
    boolean "use my own rating", so an existing preference keeps its meaning."""

    APP = "app"
    OWN = "own"


def _key(user_id: int | None) -> str:
    return _KEY + (f".{user_id}" if user_id is not None else "")


async def load_share_rating_choice(api: ApiClient) -> RatingChoice:
    """Which grade this account's share cards show; the app's aggregate when never set or unreadable."""
    try:
        own = bool(await ft.SharedPreferences().get(_key(api.user_id)))
    except Exception:
        _log.warning("could not read the share-card rating preference — using the app's rating", exc_info=True)
        return RatingChoice.APP
    return RatingChoice.OWN if own else RatingChoice.APP


async def save_share_rating_choice(api: ApiClient, choice: RatingChoice) -> bool:
    """Persist the choice; False (and a warning) when the device refused."""
    try:
        await ft.SharedPreferences().set(_key(api.user_id), choice is RatingChoice.OWN)
    except Exception:
        _log.warning("could not save the share-card rating preference", exc_info=True)
        return False
    return True


def pick_share_rating(
    own: int | None,
    aggregate: int | float | None,
    aggregate_source: str | None,
    *,
    choice: RatingChoice,
) -> tuple[int | float | None, str | None]:
    """The (rating, source) pair for a card's badge: the viewer's own grade
    when they chose it and have one, the aggregate otherwise (so an unrated
    title still gets a badge instead of an empty one)."""
    if choice is RatingChoice.OWN and own is not None:
        return own, OWN_SOURCE
    return aggregate, aggregate_source
