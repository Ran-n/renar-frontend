#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 12:40:46.813313
Revised: 2026/12/13 22:29:26.264521

Commands the driver sends to the app under test, run on the page's own event loop (the in-app equivalent of posted
messages: nothing touches the real mouse or keyboard). Each command returns a dict for the driver's reply.

The commands change the forges' answers, run the real updater's check and download, scroll the Profile screen, switch
the theme and leave the app. Nothing here is production logic: it only drives the screens the app already has.
"""

import asyncio
from pathlib import Path

import flet as ft
from fake_forge import FakeForges

import update.runtime as runtime
from branding.themes import show_theme
from update.controller import Phase
from update.registration import OldCopy
from views.update_desktop_banner import BANNER_KEY

WAIT_S = 15.0
POLL_S = 0.1
THEME_REPAINT_S = 1.0
NUDGE_S = 0.4
UPDATES_TEXT = "Updates"
SCROLL_TO_END = 1_000_000  # past the end: the scroll view stops at its last position


class Harness:
    """The app's page and the fake forges, shared by every command of one app process."""

    def __init__(self, page: ft.Page, forges: FakeForges):
        self.page = page
        self.forges = forges

    def updater(self):
        return runtime.desktop()

    def banner_controls(self) -> list:
        return [c for c in self.page.overlay if getattr(c, "data", None) == BANNER_KEY]


async def _wait_for(predicate, what: str) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + WAIT_S
    while not predicate():
        if loop.time() > deadline:
            raise TimeoutError(f"timed out waiting for {what}")
        await asyncio.sleep(POLL_S)


def _children(control) -> list:
    kids = list(getattr(control, "controls", None) or [])
    content = getattr(control, "content", None)
    if isinstance(content, ft.Control):
        kids.append(content)
    return kids


def _path_to(control, matches) -> list | None:
    """The chain of controls from `control` down to the first one `matches`, or None when none does."""
    if matches(control):
        return [control]
    for child in _children(control):
        rest = _path_to(child, matches)
        if rest is not None:
            return [control, *rest]
    return None


def _find_text(control, value: str):
    path = _path_to(control, lambda c: isinstance(c, ft.Text) and c.value == value)
    return path[-1] if path else None


def _scroller_of(root, target):
    """The nearest scrolling control above `target` on the screen `root`: the Profile's own scroll view."""
    path = _path_to(root, lambda c: c is target) or []
    scrollers = [c for c in path[:-1] if getattr(c, "scroll", None) is not None]
    if not scrollers:
        raise RuntimeError("the Updates heading has no scrolling parent")
    return scrollers[-1]


def _profile_scroller(h: Harness):
    heading = _find_text(h.page.views[-1], UPDATES_TEXT)
    if heading is None:
        raise RuntimeError("the Updates heading is not on the current screen")
    return heading, _scroller_of(h.page.views[-1], heading)


async def _route_to(h: Harness, route: str) -> None:
    h.page.navigate(route)
    await _wait_for(lambda: h.page.route == route, f"route {route}")


async def open_profile(h: Harness, _cmd: dict) -> dict:
    await _route_to(h, "/profile")
    await _wait_for(lambda: _find_text(h.page.views[-1], UPDATES_TEXT) is not None, "the Updates heading")
    return {}


async def reveal(h: Harness, _cmd: dict) -> dict:
    """Scroll the Profile to its end, where Settings › Updates sits at a fixed place (the tests crop it)."""
    _heading, scroller = _profile_scroller(h)
    await scroller.scroll_to(offset=SCROLL_TO_END, duration=0)
    return {}


async def scroll_top(h: Harness, _cmd: dict) -> dict:
    _heading, scroller = _profile_scroller(h)
    await scroller.scroll_to(offset=0, duration=0)
    return {}


async def theme(h: Harness, cmd: dict) -> dict:
    """Show a built-in theme now (not saved), then force a full repaint: a hidden window is not repainted on its own."""
    show_theme(h.page, cmd["name"])
    h.page.update()
    await asyncio.sleep(THEME_REPAINT_S)
    await _nudge_window(h.page)
    return {}


async def _nudge_window(page: ft.Page) -> None:
    """Resize by one pixel and back: the window is redrawn whole, so no part keeps the previous theme."""
    width = page.window.width
    for step in (width + 1, width):
        page.window.width = step
        page.update()
        await asyncio.sleep(NUDGE_S)


async def forge(h: Harness, cmd: dict) -> dict:
    """Set what the fake forges answer: `offer` a version (or "running" for this build's), or `down` to fail both."""
    if "offer" in cmd:
        h.forges.set_offer(h.forges.running if cmd["offer"] == "running" else cmd["offer"])
    if "down" in cmd:
        h.forges.set_down(bool(cmd["down"]))
    return {}


async def check(h: Harness, _cmd: dict) -> dict:
    updater = h.updater()
    await asyncio.to_thread(updater.check_now)
    return {"phase": updater.snapshot().phase.value}


async def download(h: Harness, _cmd: dict) -> dict:
    """Start the update's download with the zip held half way, and wait until the screens show a percent."""
    updater = h.updater()
    h.forges.hold_download(True)
    if not updater.start_download():
        raise RuntimeError("the download did not start")
    await _wait_for(lambda: updater.snapshot().percent > 0, "the download progress")
    return {"percent": updater.snapshot().percent}


async def finish_download(h: Harness, _cmd: dict) -> dict:
    h.forges.release_download()
    updater = h.updater()
    await _wait_for(lambda: updater.snapshot().phase is Phase.READY, "the download to finish")
    return {"phase": updater.snapshot().phase.value}


async def build_from_source(h: Harness, _cmd: dict) -> dict:
    """Make this run a build from source: no desktop updater, so Settings shows the source line and no banner."""
    runtime._desktop = None
    h.page.overlay[:] = [c for c in h.page.overlay if getattr(c, "data", None) != BANNER_KEY]
    h.page.update()
    await _route_to(h, "/legal")
    await _route_to(h, "/profile")
    await _wait_for(lambda: _find_text(h.page.views[-1], UPDATES_TEXT) is not None, "the Updates heading")
    return {}


async def state(h: Harness, _cmd: dict) -> dict:
    """What the screens hold right now, for the driver's diagnostics."""
    updater = h.updater()
    phase = updater.snapshot().phase.value if updater is not None else None
    return {"phase": phase, "banners": len(h.banner_controls()), "route": h.page.route}


async def quit_app(h: Harness, _cmd: dict) -> dict:
    await h.page.window.close()
    return {}


async def old_copy(h: Harness, cmd: dict) -> dict:
    """Name (or stop naming) an older all-users copy in the registry, as Settings › Updates would find it."""
    h.forges.old_copy = (
        OldCopy(Path(r"C:\Program Files\Renar-0.26.0"), "unins000.exe", "/SILENT") if cmd["on"] else None
    )
    return {}


async def restart_later(h: Harness, _cmd: dict) -> dict:
    """'Update and restart' asked while the app is busy: the restart waits for the app to close."""
    h.updater().request_install_on_close()
    return {"phase": h.updater().snapshot().phase.value}


async def reload_profile(h: Harness, _cmd: dict) -> dict:
    """Open the Profile again, so its Settings block is built from the current answers (an old copy, a source build)."""
    await _route_to(h, "/legal")
    await _route_to(h, "/profile")
    await _wait_for(lambda: _find_text(h.page.views[-1], UPDATES_TEXT) is not None, "the Updates heading")
    return {}


COMMANDS = {
    "open_profile": open_profile,
    "reveal": reveal,
    "scroll_top": scroll_top,
    "theme": theme,
    "forge": forge,
    "check": check,
    "download": download,
    "finish_download": finish_download,
    "build_from_source": build_from_source,
    "old_copy": old_copy,
    "restart_later": restart_later,
    "reload_profile": reload_profile,
    "state": state,
    "quit": quit_app,
}
