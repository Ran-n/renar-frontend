#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:21:11.590551
Revised: 2026/12/14 18:22:04.314311

Removing a secret from the device's secure storage at sign-out: tried twice. A failed first try is logged as a warning,
a failed second try as an error, and neither is raised: the sign-out goes on. A token that stays on the device is read
again at the next start, which then signs back in, so the error says so.
"""

import logging

import flet_secure_storage as fss

_log = logging.getLogger(__name__)


async def remove_secret(storage: fss.SecureStorage, key: str, what: str) -> bool:
    """Removes `key` from `storage`, tried twice; `what` names the secret in the log. True when it is removed."""
    first = (logging.WARNING, f"could not remove the saved {what} — trying once more")
    if await _try_remove(storage, key, first):
        return True
    last = (logging.ERROR, f"could not remove the saved {what}; it stays on this device and may sign back in")
    return await _try_remove(storage, key, last)


async def _try_remove(storage: fss.SecureStorage, key: str, failure: tuple[int, str]) -> bool:
    """One try; a failure is logged at the level and with the message of `failure`, with its traceback."""
    try:
        await storage.remove(key)
    except Exception:
        _log.log(failure[0], failure[1], exc_info=True)
        return False
    return True
