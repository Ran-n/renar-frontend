#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/24 08:38:24.522600
Revised: 2026/11/24 09:15:50.103292

The browser the rendered tests drive, with a time limit on each test.

Playwright's mouse and keyboard calls have no timeout: a page stuck in an
endless loop leaves them waiting forever, and a whole run with them. This
ends the browser instead, so the test holding it fails, and starts another
one for the tests that follow.
"""

import contextlib
import subprocess
import threading
from collections.abc import Callable, Generator

# Longer than any test takes, its servers' start-up on a busy machine included.
PAGE_DEADLINE_S = 600


class WatchedBrowser:
    """A Playwright browser, replaced by a new one once it has been ended."""

    def __init__(self, launch: Callable):
        self._launch = launch
        self._start()

    def _start(self) -> None:
        self._browser = self._launch()
        self._pid = next(process["id"] for process in self.processes() if process["type"] == "browser")

    def processes(self) -> list[dict]:
        """The browser's own processes: id and type of each."""
        session = self._browser.new_browser_cdp_session()
        processes = session.send("SystemInfo.getProcessInfo")["processInfo"]
        session.detach()
        return processes

    def _restart_if_ended(self) -> None:
        if not self._browser.is_connected():
            self._start()

    def new_context(self, **options):
        self._restart_if_ended()
        return self._browser.new_context(**options)

    def close(self) -> None:
        self._browser.close()

    @contextlib.contextmanager
    def deadline(self, seconds: float) -> Generator[threading.Event]:
        """End the browser if the block takes longer than `seconds`; the event
        yielded tells whether that happened."""
        self._restart_if_ended()
        ended = threading.Event()
        pid = self._pid

        def end() -> None:
            ended.set()
            # The whole tree: a page in a loop outlives its browser. Nothing to
            # check: if it is already gone, the block's own calls are failing.
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, check=False)

        timer = threading.Timer(seconds, end)
        timer.daemon = True
        timer.start()
        try:
            yield ended
        finally:
            timer.cancel()
