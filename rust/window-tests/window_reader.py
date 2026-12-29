#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:28.928293
Revised: 2026/12/29 22:10:40.615867

A reader at the app: presses what is on the open screen by the name it has for everybody, types, and looks. After each
step the app must still run, its output must tell of nothing broken, its page of no error, and nothing may have been
asked of another computer. What was saved is then asked of the server itself, never read off the screen.
"""

import json
import re
import shutil
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from playwright.sync_api import ConsoleMessage, Locator, Page, Playwright, expect, sync_playwright
from window_app import App
from window_backend import Account, Backend
from window_proxy import Proxy, wait_until

_PAGE = Path(__file__).with_name("window_page.js")
_NAMED = Path(__file__).with_name("window_named.js")
_PATIENCE_MS = 30_000
_HOLD_MS = 700
_SETTLES_MS = 400  # what a wrong swipe would need to change the page
_SLOW_S = 0.7
_FINGER = 43  # 44, less what is lost where an edge falls between two pixels
_ANSWERS_S = 5
_DRAWING_MS = 60_000
_HERE = {"127.0.0.1", "localhost", "dioxus.index.html", "index.html", ""}
_OPEN = ".layer:not(.under)"
_TABS = {"Home", "Library", "Explore", "Upcoming", "Stats", "Profile"}  # what has the tabs under it


class Reader:
    """Somebody with the app open."""

    def __init__(self, app: App, proxy: Proxy, backend: Backend) -> None:
        self.app, self.proxy, self.backend = app, proxy, backend
        self.screens: set[str] = set()
        self.lost_spaces: set[str] = set()
        self.steps: list[str] = []
        self._wrong: list[str] = []
        self._playwright: Playwright | None = None
        self.page: Page

    def open(self) -> None:
        """Start the app and wait for its first screen."""
        self.app.start(self.proxy.address)
        self._playwright = sync_playwright().start()
        self.page = self.app.connect(
            self._playwright, lambda: self._playwright.selectors.register("named", path=_NAMED)
        )
        self.page.set_default_timeout(_PATIENCE_MS)
        self.page.on("pageerror", lambda error: self._wrong.append(f"the page broke: {error}"))
        self.page.on("console", self._hear)
        self.page.on("request", lambda request: self._watch(request.url))
        self.page.wait_for_selector(_OPEN)
        self.page.evaluate(_PAGE.read_text(encoding="utf-8"))
        self.check()

    def _hear(self, message: ConsoleMessage) -> None:
        # a picture that isn't there yet is asked for again by the app itself (root.rs)
        # a debug build of the web version looks for the server that reloads it, which only `dx serve` is
        if message.type == "error" and not any(
            said in message.text for said in ("Failed to load resource", "/_dioxus?")
        ):
            self._wrong.append(f"the page complained: {message.text}")

    def _watch(self, address: str) -> None:
        parts = urlsplit(address)
        if parts.scheme in {"http", "https", "ws", "wss"} and (parts.hostname or "") not in _HERE:
            self._wrong.append(f"the page asked another computer: {address}")

    def check(self) -> None:
        """Whether the app is well."""
        self.app.check()
        shown = self.page.evaluate(f"[...document.querySelectorAll('{_OPEN}')].map(one => one.dataset.screen)")
        self.screens.update(shown)
        self.lost_spaces.update(self.page.evaluate("() => window.lostSpaces?.() ?? []"))
        if self._wrong:
            raise AssertionError("; ".join(self._wrong))

    @property
    def screen(self) -> str:
        """The name of the open screen (`Screen` in ui/shared/src/nav.rs)."""
        self.check()
        shown = self.page.evaluate(f"document.querySelector('{_OPEN}').dataset.screen")
        self.screens.add(shown)
        return shown

    # --- finding -------------------------------------------------------------------------------------------------

    @property
    def here(self) -> Locator:
        """Where a press can go now: the newest dialog, else everything that is drawn."""
        dialogs = self.page.locator(".dialog:visible")
        return dialogs.last if dialogs.count() else self.page.locator("body")

    def button(self, name: str, *, nth: int = 0) -> Locator:
        """Something to press, by its name (window_named.js); a name that ends in `…` only starts like that."""
        how = "starts" if name.endswith("…") else "is"
        return self._named(how, name.removesuffix("…") if how == "starts" else name).nth(nth)

    def field(self, label: str) -> Locator:
        return self._named("holds", label).first

    def _named(self, how: str, name: str) -> Locator:
        return self.page.locator(f"named={json.dumps({'how': how, 'name': name}, ensure_ascii=False)}")

    # --- doing ---------------------------------------------------------------------------------------------------

    def press(self, name: str, *, nth: int = 0) -> None:
        self.steps.append(name)
        self.press_on(self.button(name, nth=nth))

    def press_on(self, what: Locator) -> None:
        """Press it once the app has its answers and the page has come to rest, as somebody who looks first: what is
        drawn anew under a press takes no press, and a switch that is still saving takes none either."""
        end = time.monotonic() + _ANSWERS_S
        while not self.proxy.slow_s and not self.proxy.is_quiet() and time.monotonic() < end:
            time.sleep(0.02)
        self.page.evaluate("window.atRest()")
        self.press_at_once(what)

    def press_at_once(self, what: Locator) -> None:
        """Press it the moment it can be."""
        what.click()
        self.check()

    def press_text(self, text: str, *, nth: int = 0) -> None:
        """Press what shows `text`, for what has no name of its own."""
        self.press_on(self.here.get_by_text(text, exact=True).locator("visible=true").nth(nth))

    def type(self, label: str, text: str) -> None:
        """Put `text` in the field called `label`, in place of what it holds."""
        self.steps.append(f"type in {label}")
        self.type_in(self.field(label), text)

    def type_in(self, field: Locator, text: str) -> None:
        field.click()
        field.fill(text)
        self.check()

    def hold(self, name: str, *, nth: int = 0) -> None:
        """Press and keep pressing, which does another thing than a press (ui/watch/src/hold.rs)."""
        self.steps.append(f"hold {name}")
        button = self.button(name, nth=nth)
        button.scroll_into_view_if_needed()
        button.hover()
        self.page.mouse.down()
        self.page.wait_for_timeout(_HOLD_MS)
        self.page.mouse.up()
        self.check()

    def _middle(self, text: str) -> tuple[float, float]:
        what = self.here.get_by_text(text, exact=True).locator("visible=true").first
        what.scroll_into_view_if_needed()
        box = what.bounding_box()
        width = self.page.evaluate("innerWidth")
        return width / 2, box["y"] + box["height"] / 2

    def drag(self, text: str, by: int) -> None:
        """Drag the mouse sideways, fast, from the line of `text`."""
        self.steps.append(f"drag {text}")
        x, y = self._middle(text)
        self.page.mouse.move(x, y)
        self.page.mouse.down()
        self.page.mouse.move(x + by, y, steps=3)
        self.page.mouse.up()
        self.page.wait_for_timeout(_SETTLES_MS)
        self.check()

    def slide(self, text: str, by: int) -> None:
        """Slide a finger sideways, fast, from the line of `text`."""
        self.steps.append(f"slide {text}")
        x, y = self._middle(text)
        touch = self.page.context.new_cdp_session(self.page)
        for kind, at in (("touchStart", x), ("touchMove", x + by / 2), ("touchMove", x + by), ("touchEnd", None)):
            points = [] if at is None else [{"x": at, "y": y}]
            touch.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": points})
        touch.detach()
        self.check()

    def choose(self, label: str, option: str) -> None:
        """Pick an option of a list that drops down."""
        named = self.here.locator("label", has=self.page.get_by_text(label, exact=True))
        named.locator("select:visible").first.select_option(label=option)
        self.check()

    def find(self, name: str) -> None:
        """Look a title up in Explore and open its page."""
        self.tab("Explore")
        start = len(self.proxy.asked)
        self.type("Search films, shows & books…", name)
        # until then the title may stand among the trending ones, which make room for what is found
        wait_until(lambda: self.proxy.seen("GET", "/catalog/search", start=start), "what the search found")
        self.press(name)
        self.sees_screen("Title")

    def set_date(self, day: str) -> None:
        """Answer the question for a watch's date with `day` (`2026-11-03`)."""
        self.here.locator("input[type=date]").fill(day)
        self.press("Save")

    def send_shared(self) -> None:
        """Press Share in the sheet, once it has drawn its picture, which takes a debug build a while."""
        send = self.page.locator(".share-send:visible")
        expect(send).to_be_enabled(timeout=_DRAWING_MS)
        self.press_on(send)
        shared = self.app.folder / "shared"
        # a browser hands a download over only while its page is asked something

        def whole() -> bool:
            files = list(shared.glob("*"))
            # a download is under a `.part` name while it is written
            return bool(files) and not any(file.suffix == ".part" for file in files)

        wait_until(lambda: whole() or self.page.wait_for_timeout(100), "what is shared, handed to the system")
        shutil.rmtree(shared)

    def key(self, name: str) -> None:
        self.page.keyboard.press(name)
        self.check()

    def back(self) -> None:
        """Leave the open screen, and wait until it is gone."""
        layers = self.page.locator(".layer")
        before = layers.count()
        self.press("Back")
        wait_until(lambda: layers.count() < before, "the screen before this one")

    def tab(self, name: str) -> None:
        """Open one of the tabs from wherever the reader is."""
        while self.screen not in _TABS:
            self.back()
        self.press_on(self.page.locator("nav.nav:visible button", has_text=name))
        self.sees_screen(name)

    # --- looking -------------------------------------------------------------------------------------------------

    def sees(self, text: str | re.Pattern[str]) -> None:
        """Wait until `text` shows. A dialog may close meanwhile, so where to look is found out again each time."""
        end = time.monotonic() + _PATIENCE_MS / 1000
        while time.monotonic() < end and not self.here.get_by_text(text).locator("visible=true").count():
            time.sleep(0.02)
        expect(self.here.get_by_text(text).locator("visible=true").first).to_be_visible()
        self.check()

    def sees_no_more(self, text: str) -> None:
        """Wait until `text` is nowhere, under a dialog neither."""
        expect(self.page.get_by_text(text).locator("visible=true")).to_have_count(0, timeout=_PATIENCE_MS)
        self.check()

    def sees_screen(self, name: str) -> None:
        wait_until(lambda: self.screen == name, f"the screen {name} (open: {self.screen})")

    def heading(self) -> str:
        """What the open episode's bar says."""
        return self.page.locator(".title-series:visible").inner_text()

    def sees_button(self, name: str) -> None:
        expect(self.button(name)).to_be_visible(timeout=_PATIENCE_MS)
        self.check()

    def sees_field(self, label: str) -> None:
        expect(self.field(label)).to_be_visible(timeout=_PATIENCE_MS)
        self.check()

    def is_there(self, name: str) -> bool:
        return self.button(name).count() > 0

    @contextmanager
    def on_a_phone(self) -> Iterator[None]:
        """The same page as a small phone draws it, whose pointer is a finger."""
        phone = self.page.context.new_cdp_session(self.page)
        size = {"width": 360, "height": 740, "deviceScaleFactor": 1, "mobile": True}
        phone.send("Emulation.setDeviceMetricsOverride", size)
        phone.send("Emulation.setTouchEmulationEnabled", {"enabled": True})
        try:
            wait_until(lambda: self.page.evaluate("matchMedia('(pointer: coarse)').matches"), "a finger for a pointer")
            self.page.evaluate("window.atRest()")
            yield
        finally:
            phone.send("Emulation.setTouchEmulationEnabled", {"enabled": False})
            phone.send("Emulation.clearDeviceMetricsOverride")
            phone.detach()

    def fits_a_finger(self, *selectors: str) -> None:
        """Whether each of these buttons can be pressed in a square of 44 pixels that is all its own."""
        with self.on_a_phone():
            for selector in selectors:
                found = self.page.evaluate("selector => window.reachOf(selector)", selector)
                small = [one for one in found if min(one["width"], one["height"]) < _FINGER]
                if small or not found:
                    raise AssertionError(f"{selector}: {small or 'none on the page'}")
        self.check()

    # --- what came of it -----------------------------------------------------------------------------------------

    def wrote(self, method: str, path: str, do: Callable[[], None]) -> None:
        """Run `do`, then wait until the server took the app's write `method` `path` (`*` for one part of it)."""
        start = len(self.proxy.asked)
        do()
        try:
            wait_until(lambda: self.proxy.seen(method, path, start=start), f"{method} {path}")
        except AssertionError as exc:
            self.check()
            writes = [one for one in self.proxy.asked[start:] if one.method != "GET"]
            raise AssertionError(f"{exc}; written meanwhile: {writes}") from exc
        self.check()

    @contextmanager
    def slow_line(self) -> Iterator[None]:
        """What is written meanwhile gets its answer late, once the reader has gone on."""
        self.proxy.slow_s = _SLOW_S
        try:
            yield
        finally:
            self.proxy.slow_s = 0.0

    def holds(self, is_so: Callable[[], Any], what: str) -> None:
        """Wait until the server itself holds a change."""
        wait_until(lambda: bool(is_so()), f"the server holding {what}")
        self.check()

    def close(self) -> None:
        """Press the window's X."""
        if self.app.closes_by_itself:  # nothing of the test's need hold the window meanwhile
            self._let_go()
            self.app.close()
        else:  # a browser lives as long as whoever started it
            self.app.close()
            self._let_go()

    @staticmethod
    def holds_after(is_so: Callable[[], Any], what: str) -> None:
        """As `holds`, once the app is closed."""
        wait_until(lambda: bool(is_so()), f"the server holding {what} after the app closed")

    def reopen(self) -> None:
        """Close the app and start it again: the same device, the same session."""
        self.close()
        self.open()

    def _let_go(self) -> None:
        if self._playwright:
            self._playwright.stop()
            self._playwright = None

    def end(self) -> None:
        self._let_go()
        self.app.end()

    def sign_in(self, account: Account, password: str) -> None:
        """From the sign-in screen to the library."""
        self.type("Username or email", account.name)
        self.type("Password", password)
        self.press("Log in")
        wait_until(lambda: self.screen in {"Library", "Home"}, "the reader's own screen")
