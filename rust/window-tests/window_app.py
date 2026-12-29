#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:26.875575
Revised: 2026/12/29 21:51:38.687713

The real program, started as a person starts it but out of their sight (`renar_platform_vault::rehearsal`), and closed
as they close it.
"""

import json
import os
import re
import shutil
import struct
import time
from collections.abc import Callable
from pathlib import Path

from playwright.sync_api import Page, Playwright
from window_desktop import Program, is_on_screen, press_close
from window_proxy import wait_until
from window_windows import Leash, forget_credentials

_BROKE = re.compile(r"panicked at|\bcrashed\b|overflowed its stack|stack overflow", re.IGNORECASE)
_START_S = 60
_CLOSE_S = 30
_GONE_S = 5


def with_stack(program: Path, copy: Path, *, part: int) -> None:
    """A copy of the program whose first thread gets one `part`th of the stack it ships with, so work that needs more
    and more of it fails here well before it does for a reader. The size stands in the header of every Windows program
    (PE32+, `SizeOfStackReserve`)."""
    data = bytearray(program.read_bytes())
    header = struct.unpack_from("<I", data, 0x3C)[0] + 24
    if struct.unpack_from("<H", data, header)[0] != 0x20B:
        raise ValueError(f"{program} isn't a 64-bit Windows program")
    shipped = struct.unpack_from("<Q", data, header + 72)[0]
    struct.pack_into("<Q", data, header + 72, shipped // part)
    copy.write_bytes(data)


class App:
    """One run of the program in `folder`, which holds all it keeps; its name tells it from every other copy."""

    closes_by_itself = True

    def __init__(self, program: Path, folder: Path) -> None:
        self.program, self.folder, self._leash = program, folder, Leash()
        for name in ("data", "pick", "temp"):
            (folder / name).mkdir(parents=True, exist_ok=True)
        # the signed-out screens speak the PC's language until somebody picks one
        (folder / "data" / "settings.json").write_text(json.dumps({"renar.lang": "en"}), encoding="utf-8")
        self.output = folder / "app.txt"
        self._told = folder / "webview" / "EBWebView" / "DevToolsActivePort"
        self.port = 0
        self._read, self._said = 0, ""
        self._process: Program | None = None

    def start(self, server: str) -> None:
        own = {
            "RENAR_API_URL": server,
            "RENAR_TEST_FOLDER": str(self.folder),
            "TEMP": str(self.folder / "temp"),
            "TMP": str(self.folder / "temp"),
            "WEBVIEW2_USER_DATA_FOLDER": str(self.folder / "webview"),
            # a window on another desktop counts as covered, and Chromium lets the pages of covered windows rest
            "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS": "--remote-debugging-port=0 "
            "--disable-features=CalculateNativeWinOcclusion --disable-backgrounding-occluded-windows "
            "--disable-renderer-backgrounding --disable-background-timer-throttling",
        }
        self.port = 0
        self._told.unlink(missing_ok=True)
        self._process = Program(self.program, os.environ | own, self.output)
        self._leash.hold(self._process.handle)
        wait_until(self._is_listening, "the app's page", seconds=_START_S)

    def connect(self, playwright: Playwright, register: Callable[[], None]) -> Page:
        """The page of the window that is open."""
        browser = playwright.chromium.connect_over_cdp(f"http://127.0.0.1:{self.port}")
        register()  # after connecting, or this page never gets it
        return browser.contexts[0].pages[0]

    def _is_listening(self) -> bool:
        """The browser of the page picks a free port and writes down which."""
        self.check()
        try:
            said = self._told.read_text(encoding="utf-8").split()
        except (FileNotFoundError, PermissionError):  # not there yet, or being written, which Windows lets nobody read
            return False
        if said:
            self.port = int(said[0])
        return bool(self.port)

    def said(self) -> str:
        """All it wrote so far."""
        with self.output.open("rb") as output:
            output.seek(self._read)
            new = output.read()
        self._read += len(new)
        self._said += new.decode("utf-8", errors="replace")
        return self._said

    def check(self) -> None:
        """Fail when the program ended by itself, wrote that something in it broke, or came on the screen."""
        said = self.said()
        if (ended := self._process.ended()) is not None:
            raise AssertionError(f"the app closed by itself ({ended:#x}):\n{said[-3000:]}")
        if _BROKE.search(said):
            raise AssertionError(f"something in the app broke:\n{said[-3000:]}")
        if is_on_screen(self._process.pid):
            raise AssertionError("the app's window came on the screen of the person at this PC")

    def check_gone(self) -> None:
        """Fail as `check` does for a page that went away: the program may still be on its way out."""
        end = time.monotonic() + _GONE_S
        while self._process.ended() is None and time.monotonic() < end:
            time.sleep(0.05)
        self.check()

    def close(self) -> None:
        """Press the window's X, and wait for the program to end well."""
        self.check()
        press_close(self._process.pid)
        wait_until(lambda: self._process.ended() is not None, "the end of the app", seconds=_CLOSE_S)
        said = self.said()
        if self._process.ended() or _BROKE.search(said):
            raise AssertionError(f"the app didn't close well ({self._process.ended():#x}):\n{said[-3000:]}")

    def end(self) -> None:
        """Leave nothing running, the browser of its page included, and no session."""
        self._leash.drop()
        if self._process:
            wait_until(lambda: self._process.ended() is not None, "the end of the app", seconds=_CLOSE_S)
        forget_credentials(f"{self.folder.name}/")

    def saved(self) -> Path:
        """The file the app saved last with a "save as" dialog, once it is written whole."""
        folder = self.folder / "saved"

        def whole() -> list[Path]:
            return [file for file in folder.glob("*") if file.suffix != ".part"]

        wait_until(lambda: bool(whole()), "a file saved")
        return whole()[-1]

    def pick(self, name: str, content: bytes) -> None:
        """The file the next open dialog gets."""
        shutil.rmtree(self.folder / "pick")
        (self.folder / "pick").mkdir()
        (self.folder / "pick" / name).write_bytes(content)
