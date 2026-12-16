#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/14 00:22:44.403069
Revised: 2026/12/14 01:38:35.296686

Library page size: how many items the Library loads per request.

A premium display preference, kept on the device (SharedPreferences, per
account) rather than on the server: it only tunes how this client pages
through GET /media. Free accounts always use the default; a size saved
while premium is kept but ignored once premium lapses.
"""

import logging

import flet as ft

from api_client import ApiClient

_log = logging.getLogger(__name__)

DEFAULT_PAGE_SIZE = 60
# Offered sizes. The top one stays well under the backend's limit (2000)
# and under what a phone can lay out in one go without a visible stall.
PAGE_SIZES = (30, 60, 120, 240)
_KEY = "renar.library.page_size"


def _key(user_id: int | None) -> str:
    return _KEY + (f".{user_id}" if user_id is not None else "")


def effective_page_size(saved: int | None, premium: bool) -> int:
    """The size to page with: the saved one for a premium account when it
    is one of the offered sizes, the default otherwise."""
    return saved if premium and saved in PAGE_SIZES else DEFAULT_PAGE_SIZE


async def load_page_size(api: ApiClient) -> int | None:
    """The saved size, or None when nothing (or junk) was saved."""
    try:
        raw = await ft.SharedPreferences().get(_key(api.user_id))
    except Exception:
        _log.warning("could not read the saved library page size — using the default", exc_info=True)
        return None
    if not raw:
        return None  # nothing saved yet
    try:
        size = int(raw)
    except (TypeError, ValueError):
        _log.warning("saved library page size is not a number — using the default")
        return None
    if size not in PAGE_SIZES:
        _log.warning("saved library page size is not one of the offered sizes — using the default")
        return None
    return size


async def save_page_size(api: ApiClient, size: int) -> bool:
    """Persist `size`; False (and a warning) when the device refused it."""
    try:
        await ft.SharedPreferences().set(_key(api.user_id), str(size))
    except Exception:
        _log.warning("could not save the library page size", exc_info=True)
        return False
    return True
