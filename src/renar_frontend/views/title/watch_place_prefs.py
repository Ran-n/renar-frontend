#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/01 10:45:13.749147
Revised: 2026/12/01 11:00:37.555760

The streaming services this device has used as a watch place (item 53), most
recent first, remembered between runs per account in SharedPreferences under
`renar.watch_places.<user id>`, so the place picker lists them first.
"""

import json
import logging

import flet as ft

from api_client import ApiClient

_log = logging.getLogger(__name__)

_KEY = "renar.watch_places"
# enough for anyone's services; the rest follow in the server's order
MAX_REMEMBERED = 12


def _key(api: ApiClient) -> str:
    return f"{_KEY}.{api.user_id}" if api.user_id is not None else _KEY


def parse_remembered(raw) -> list[int]:
    """The ids in a stored value; anything unreadable gives none."""
    try:
        ids = json.loads(raw) if raw else []
    except (TypeError, ValueError):
        _log.warning("unreadable remembered watch places: starting afresh")
        return []
    if not isinstance(ids, list):
        _log.warning("remembered watch places are not a list: starting afresh")
        return []
    return [i for i in ids if isinstance(i, int) and not isinstance(i, bool)][:MAX_REMEMBERED]


async def load_remembered(api: ApiClient) -> list[int]:
    """The services used before on this device by this account, most recent first."""
    try:
        raw = await ft.SharedPreferences().get(_key(api))
    except Exception:
        _log.warning("could not read the remembered watch places", exc_info=True)
        return []
    return parse_remembered(raw)


async def remember(api: ApiClient, provider_id: int) -> None:
    """Put `provider_id` first among the remembered services."""
    ids = [provider_id, *(i for i in await load_remembered(api) if i != provider_id)][:MAX_REMEMBERED]
    try:
        await ft.SharedPreferences().set(_key(api), json.dumps(ids))
    except Exception:
        # the order still applies this session; it just won't persist
        _log.warning("could not save the remembered watch places", exc_info=True)
