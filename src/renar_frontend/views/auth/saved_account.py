#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:51:50.064793
Revised: 2026/12/14 02:43:36.660459

The account answer kept on the device for a start the server can't answer: written under a fingerprint of
the sign-in's token, read back only for that sign-in, removed at sign-out. current_account decides when.
"""

import asyncio
import hashlib
import json
import logging
import threading

import flet as ft
import flet_secure_storage as fss

from session_keys import ACCOUNT_KEY

_log = logging.getLogger(__name__)

# One lock for the kept answer's writes and removals, so a write can never land after the removal of a sign-out. Each
# sign-out counts up on its page; a write scheduled before a sign-out is skipped, even when it starts after the removal.
_saved_lock = asyncio.Lock()
_count_lock = threading.Lock()
_SIGN_OUTS_ATTR = "_saved_sign_outs"


async def read_saved_account(storage: fss.SecureStorage, token: str | None) -> dict | None:
    """The account the server last answered for this sign-in, or None: nothing kept, kept for another sign-in, or
    unreadable. Logged without its content: a failure to read is a warning, the rest is info."""
    try:
        raw = await storage.get(ACCOUNT_KEY)
    except Exception:
        _log.warning("could not read the saved account — starting without it", exc_info=True)
        return None
    if not raw:
        return None
    saved = _parse_saved(raw)
    if saved is None:
        return None
    if token is None or saved["token"] != _digest(token):
        _log.info("the saved account belongs to another sign-in — ignoring it")
        return None
    _log.info("read the saved account for a start without the server")
    return saved["account"]


def keep_for_offline(page: ft.Page, token: str | None, account: dict) -> None:
    """Writes the answer, bound to the token that asked for it. Without a token there is no sign-in to bind it to."""
    if token is None:
        return
    page.run_task(_write_saved, json.dumps({"token": _digest(token), "account": account}), page, _sign_outs(page))


def forget_saved_account(page: ft.Page) -> None:
    """Signed out: the kept answer is removed. The sign-out is counted now, so an earlier write is skipped."""
    with _count_lock:
        setattr(page, _SIGN_OUTS_ATTR, getattr(page, _SIGN_OUTS_ATTR, 0) + 1)
    page.run_task(remove_saved_account)


async def remove_saved_account() -> None:
    """Tried twice: a failed removal is logged as an error, and the answer left behind is never read again, as it
    belongs to a token that is gone (see read_saved_account)."""
    async with _saved_lock:
        if not await _removed("could not remove the saved account — trying once more", logging.WARNING):
            await _removed("could not remove the saved account", logging.ERROR)


async def _removed(failure: str, level: int) -> bool:
    try:
        await fss.SecureStorage().remove(ACCOUNT_KEY)
    except Exception:
        _log.log(level, failure, exc_info=True)
        return False
    _log.info("removed the saved account")
    return True


def _sign_outs(page: ft.Page) -> int:
    with _count_lock:
        return getattr(page, _SIGN_OUTS_ATTR, 0)


def _digest(token: str) -> str:
    """The token's fingerprint: the kept answer names the sign-in it belongs to, without holding the token."""
    return hashlib.sha256(token.encode()).hexdigest()


async def _write_saved(text: str, page: ft.Page, scheduled_after: int) -> None:
    """Writes the kept answer, unless a sign-out came after it was scheduled (`scheduled_after` is the count then)."""
    async with _saved_lock:
        if _sign_outs(page) != scheduled_after:
            _log.info("a sign-out came after the account was kept — not saving it")
            return
        try:
            await fss.SecureStorage().set(ACCOUNT_KEY, text)
        except Exception:
            _log.warning("could not save the account for a start without the server", exc_info=True)
        else:
            _log.info("saved the account for a start without the server")


def _parse_saved(raw: str) -> dict | None:
    """The kept answer as written by keep_for_offline, or None (logged, the content left out) when it isn't one."""
    try:
        saved = json.loads(raw)
    except (TypeError, ValueError):
        saved = None
    if isinstance(saved, dict) and isinstance(saved.get("token"), str) and _is_account(saved.get("account")):
        return saved
    _log.warning("the saved account is unreadable — ignoring it")
    return None


def _is_account(value: object) -> bool:
    """The fields a start without the server needs: an id, and a language to show the screens in."""
    return isinstance(value, dict) and isinstance(value.get("id"), int) and "language" in value
