#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:30.096047
Revised: 2026/12/29 17:48:54.728494

One area of the app under test: the real program with a reader at it, and a proxy of its own before the server. Areas
share only the server, so several run at once; whatever happens, nothing of an area stays.
"""

import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

from playwright.sync_api import Error as PageError
from window_app import App
from window_backend import PASSWORD, Account, Backend
from window_proxy import Proxy
from window_reader import Reader
from window_web import BrowserApp

WEB = os.environ.get("RENAR_WINDOW_TESTS") == "web"
_log = logging.getLogger("window_stage")
FAILED = Path(__file__).resolve().parents[1] / "target" / "window-tests"


class Tools(NamedTuple):
    """What every area is made with. They share the server, each with accounts of its own."""

    app: Path
    backend: Backend
    folder: Path


class Stage(NamedTuple):
    """Where an area plays."""

    reader: Reader
    backend: Backend
    proxy: Proxy

    def enter(self, name: str, *hooks: str) -> Account:
        """Make the account `name`, call the server's test `hooks` for it, and sign in as it on the screen."""
        account = self.backend.sign_up(name)
        for hook in hooks:
            self.backend.hook(f"/_itest/{hook}/{name}")
        self.reader.sign_in(account, PASSWORD)
        return account


@contextmanager
def stage(tools: Tools, area: str) -> Iterator[Stage]:
    """An area with the app open on its sign-in screen."""
    folder = tools.folder / f"{tools.folder.name}-{area}"
    proxy = Proxy(tools.backend.address)
    run = BrowserApp(folder) if WEB else App(tools.app, folder)
    reader = Reader(run, proxy, tools.backend)
    try:
        reader.open()
        yield Stage(reader, tools.backend, proxy)
    except Exception as exc:
        _tell(reader, area, exc)
        if "has been closed" in str(exc):  # all the page can say of an app that is gone
            reader.app.check_gone()
        raise
    finally:
        reader.end()
        proxy.stop()


def _tell(reader: Reader, area: str, exc: Exception) -> None:
    """Add to a failure what was pressed before it, and keep the page, as a picture and in words, and the app's log."""
    _log.error("%s failed after: %s", area, " > ".join(reader.steps[-12:]))
    exc.add_note(f"{area}: the last steps were {' > '.join(reader.steps[-12:])}")
    FAILED.mkdir(parents=True, exist_ok=True)
    picture = FAILED / f"{area}.png"
    try:
        (FAILED / f"{area}-app.txt").write_text(reader.app.said(), encoding="utf-8")
        reader.page.screenshot(path=picture, timeout=5000)
        whole = reader.page.locator("body").aria_snapshot(timeout=5000)
        picture.with_suffix(".txt").write_text(whole, encoding="utf-8")
        exc.add_note(f"the page then: {picture}, and all of it in words beside it")
    except (AttributeError, OSError, PageError) as gone:
        _log.warning("no picture of %s: %s", area, gone)
