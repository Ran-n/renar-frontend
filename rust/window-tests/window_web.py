#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/29 20:35:10.643522
Revised: 2026/12/29 20:35:10.643522

The web version in a browser, played by the same readers and journeys as the Windows program. `RENAR_WINDOW_TESTS=web`
chooses it.

A run of the app is a browser profile in `folder`: its storage is all the page keeps. What the page downloads, and the
files it asks the reader for, go through the folders the Windows run uses.
"""

import json
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

from playwright.sync_api import BrowserContext, Dialog, Download, FileChooser, Page, Playwright
from window_proxy import wait_until

RUST = Path(__file__).resolve().parents[1]
PORT = 8550  # the test server allows this origin
ADDRESS = f"http://localhost:{PORT}/"
_VIEW = {"width": 480, "height": 850}  # `FIRST` in crates/app/renar/src/window.rs
_SHARE = "renar-"  # what a shared picture's name begins with (ui/share/src/send.rs)


def build() -> Path:
    """The page, built for a server on this computer, which each run then names in its settings."""
    env = os.environ | {"RENAR_BUILD_API_URL": "http://127.0.0.1:1"}
    env.pop("RENAR_API_URL", None)
    site = RUST / "target" / "window-tests-web"
    command = [sys.executable, str(RUST / "packaging" / "web" / "build.py"), "--trial", "--out", str(site)]
    built = subprocess.run(command, cwd=RUST, env=env, capture_output=True, text=True, encoding="utf-8", check=False)
    if built.returncode:
        raise AssertionError(f"the page didn't build:\n{built.stderr[-3000:]}")
    return site


def serve(site: Path) -> subprocess.Popen[bytes]:
    command = [sys.executable, str(RUST / "packaging" / "web" / "serve.py"), str(site), "--port", str(PORT)]
    return subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class BrowserApp:
    """One person's browser with the page open."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        for name in ("data", "pick", "temp"):
            (folder / name).mkdir(parents=True, exist_ok=True)
        self.server = ""
        self._context: BrowserContext | None = None
        self._page: Page | None = None
        self._pick: Path | None = None

    def start(self, server: str) -> None:
        self.server = server

    def connect(self, playwright: Playwright, register: Callable[[], None]) -> Page:
        settings = json.dumps({"renar.lang": "en", "renar.server": self.server})
        self._context = playwright.chromium.launch_persistent_context(
            str(self.folder / "browser"), viewport=_VIEW, accept_downloads=True, has_touch=False
        )
        self._context.add_init_script(
            "if (location.port === '%d' && !localStorage.getItem('renar.settings'))"
            " localStorage.setItem('renar.settings', %s);" % (PORT, json.dumps(settings))
        )
        register()
        page = self._page = self._context.new_page()
        page.on("download", self._save)
        page.on("filechooser", self._give)
        page.goto(ADDRESS)
        return page

    def _save(self, download: Download) -> None:
        name = download.suggested_filename
        place = self.folder / ("shared" if name.startswith(_SHARE) and name.endswith(".png") else "saved")
        place.mkdir(exist_ok=True)
        download.save_as(place / f"{name}.part")
        (place / f"{name}.part").replace(place / name)

    def _give(self, chooser: FileChooser) -> None:
        if self._pick is None:
            raise AssertionError("the page asked for a file nobody had ready")
        chooser.set_files(self._pick)
        self._pick = None

    def pick(self, name: str, content: bytes) -> None:
        """Have the next file the page asks for be this one."""
        self._pick = self.folder / "pick" / name
        self._pick.write_bytes(content)

    def saved(self) -> Path:
        folder = self.folder / "saved"

        def whole() -> list[Path]:
            return [file for file in folder.glob("*") if file.suffix != ".part"]

        # a download is handed over while the page is asked something
        wait_until(lambda: bool(whole()) or self._page.wait_for_timeout(100), "a file saved")
        return max(whole(), key=lambda file: file.stat().st_mtime)

    def said(self) -> str:
        return ""

    def check(self) -> None:
        """Whether the page is there; what broke in it is heard by the reader."""
        if self._page is None or self._page.is_closed():
            raise AssertionError("the page closed")

    def check_gone(self) -> None:
        self.check()

    def close(self) -> None:
        """Close the tab. While something is on its way the browser asks, and the reader stays until it is there."""
        asked: list[str] = []

        def stay(dialog: Dialog) -> None:
            asked.append(dialog.type)
            dialog.dismiss()

        self._page.on("dialog", stay)
        end = time.monotonic() + 30
        while True:
            asked.clear()
            self._page.close(run_before_unload=True)
            try:
                self._page.wait_for_timeout(500)
            except Exception:  # noqa: BLE001  the page is gone, which is what was waited for
                break
            if self._page.is_closed() or time.monotonic() > end:
                break
            time.sleep(0.5)
        wait_until(self._page.is_closed, "the end of the page")
        self.end()

    def end(self) -> None:
        if self._context:
            try:
                self._context.close()
            except Exception:  # noqa: BLE001  its Playwright was stopped already
                shutil.rmtree(self.folder / "temp", ignore_errors=True)
            self._context = None
