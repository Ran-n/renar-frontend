#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/14 00:22:44.296307
Revised: 2026/11/14 00:22:44.296307

Which grade a share card's badge shows.

By default a title or episode card carries the app's aggregate grade
(Renar's community average, falling back to TMDB's). A user can instead put
their own rating on the cards they share: a per-account preference kept on
the device, since it only changes what this client draws.
"""

import logging

import flet as ft

from api_client import ApiClient

_log = logging.getLogger(__name__)

_KEY = "renar.share.own_rating"
# The badge's source mark for the viewer's own grade: deliberately not one
# share_image knows a glyph for, so the badge shows the number alone. The
# Renar and TMDB marks mean those sources' averages.
OWN_SOURCE = "own"


def _key(user_id: int | None) -> str:
    return _KEY + (f".{user_id}" if user_id is not None else "")


async def load_share_own_rating(api: ApiClient) -> bool:
    """Whether this account's share cards show the viewer's own rating;
    False when never set or unreadable."""
    try:
        return bool(await ft.SharedPreferences().get(_key(api.user_id)))
    except Exception:
        _log.warning("could not read the share-card rating preference — using the app's rating", exc_info=True)
        return False


async def save_share_own_rating(api: ApiClient, enabled: bool) -> bool:
    """Persist the preference; False (and a warning) when the device refused."""
    try:
        await ft.SharedPreferences().set(_key(api.user_id), enabled)
    except Exception:
        _log.warning("could not save the share-card rating preference", exc_info=True)
        return False
    return True


def pick_share_rating(
    own: int | None,
    aggregate: int | float | None,
    aggregate_source: str | None,
    use_own: bool,
) -> tuple[int | float | None, str | None]:
    """The (rating, source) pair for a card's badge: the viewer's own grade
    when they asked for it and have one, the aggregate otherwise (so an
    unrated title still gets a badge instead of an empty one)."""
    if use_own and own is not None:
        return own, OWN_SOURCE
    return aggregate, aggregate_source
