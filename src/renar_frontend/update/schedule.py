#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:33:06.993535
Revised: 2026/12/13 22:24:07.831955

The automatic checks of the desktop updater: 60 s after start, then on its schedule (`DesktopUpdater.next_delay`).
While "Check for updates automatically" is off nothing is asked; the setting is read again once an hour.

`ServerWatch` is the other trigger: a server answer naming a newer backend version than the newest one seen before (in
any run: it is saved in the choices file) starts a check at once, whatever the setting says. The first answer ever only
sets the baseline, as the first automatic check follows.
"""

import asyncio
import logging
import threading

from app_update_release import is_newer
from update import LOGGER_NAME
from update.controller import FIRST_CHECK_S, DesktopUpdater

_log = logging.getLogger(LOGGER_NAME)

AUTO_OFF_RECHECK_S = 3600.0


class ServerWatch:
    """Keeps the newest server version a server answer named (saved across runs); a newer one starts a check."""

    def __init__(self, updater: DesktopUpdater):
        self._updater = updater
        self._lock = threading.Lock()

    def note(self, version: str) -> None:
        with self._lock:
            previous = self._updater.server_seen()
            if previous is not None and not is_newer(version, previous):
                return
            self._updater.remember_server(version)
        if previous is None:
            _log.info("the server reports %s: the baseline for later answers", version)
            return
        _log.info("the server now reports %s (was %s): checking for updates", version, previous)
        threading.Thread(target=self._updater.check_now, name="renar-update-check", daemon=True).start()


async def automatic_checks(updater: DesktopUpdater) -> None:
    """Run for the life of the app. `check_now` never raises, so one failed check never ends the loop."""
    await asyncio.sleep(FIRST_CHECK_S)
    while True:
        if updater.snapshot().choices.auto:
            await asyncio.to_thread(updater.check_now)
            delay = updater.next_delay()
        else:
            delay = AUTO_OFF_RECHECK_S
        await asyncio.sleep(delay)
