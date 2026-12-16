#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:08:30.948711
Revised: 2026/12/14 01:35:05.866628

One background download of an offered zip, with its cancel switch and progress. The controller owns what the
result means for the banner; this module only runs the transfer and reports how it ended."""

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from update import LOGGER_NAME
from update.check import Offer
from update.download import DownloadError, Reason, Transfer, default_client, fetch

_log = logging.getLogger(LOGGER_NAME)

CANCEL_WAIT_S = 2.0


@dataclass(frozen=True)
class DownloadPlan:
    """What to fetch, where to put it, and the User-Agent to send."""

    offer: Offer
    dest: Path
    user_agent: str


class DownloadJob:
    def __init__(self, plan: DownloadPlan, clock: Callable[[], float]):
        self._plan = plan
        self._clock = clock
        self._cancel = threading.Event()
        self._thread: threading.Thread | None = None
        self.on_percent: Callable[[int], None] = lambda _percent: None

    def start(self, on_done: Callable[[Reason | None], None]) -> None:
        self._thread = threading.Thread(target=self._run, args=(on_done,), name="renar-update-download", daemon=True)
        self._thread.start()

    def cancel(self) -> None:
        """Ask the transfer to stop at its next chunk. Returns at once; `wait_stopped` joins the thread if needed."""
        self._cancel.set()

    def wait_stopped(self, timeout: float = CANCEL_WAIT_S) -> None:
        """Wait up to `timeout` seconds for the transfer thread to end. Only the app's close calls it, never a click."""
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout)

    def _run(self, on_done: Callable[[Reason | None], None]) -> None:
        transfer = Transfer(
            self._cancel,
            lambda p: self.on_percent(p),
            self._clock,
            lambda: default_client(self._plan.user_agent),
        )
        reason: Reason | None = None
        try:
            fetch(self._plan.offer, self._plan.dest, transfer)
        except DownloadError as exc:
            reason = exc.reason
            _log.error("update %s not downloaded: %s", self._plan.offer.release.version, exc)
        except Exception:
            reason = Reason.FAILED
            _log.exception("update %s download crashed", self._plan.offer.release.version)
        if reason is None:
            _log.info("update %s downloaded and verified at %s", self._plan.offer.release.version, self._plan.dest)
        on_done(reason)
