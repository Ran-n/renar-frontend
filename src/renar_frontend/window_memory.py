#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/09 11:00:00.000000
Revised: 2026/12/09 00:50:10.845819

The desktop window's size and position, remembered between runs. The first run
opens at the phone-sized 480 x 850; a saved geometry is applied only when it is
plausible: a size inside the bounds, and a position whose window still shows at
least a strip of itself on the screen. Windows reports the virtual screen; other
desktops don't, so there the position is not restored (the size still is).

This module decides and stores; `session_exit.py` reports the moves and
resizes, `main.py` applies the saved geometry at start.
"""

import ctypes
import json
import logging
import sys
from dataclasses import dataclass

import flet as ft

_log = logging.getLogger(__name__)

PREFS_KEY = "renar.window"
DEFAULT_WIDTH = 480
DEFAULT_HEIGHT = 850
MIN_WIDTH = 360
MIN_HEIGHT = 480
MAX_SIDE = 10000
# a window must show this many pixels of itself on the screen to be restored there
VISIBLE_STRIP = 100
_GEOMETRY_KEYS = ("width", "height", "left", "top")
_SM_XVIRTUALSCREEN, _SM_YVIRTUALSCREEN, _SM_CXVIRTUALSCREEN, _SM_CYVIRTUALSCREEN = 76, 77, 78, 79


@dataclass(frozen=True)
class Screen:
    """The virtual screen the windows live on: its left and top corner, and its size."""

    left: int
    top: int
    width: int
    height: int


@dataclass(frozen=True)
class Geometry:
    """A window to open: its size, and its position when one may be restored (None keeps the system's)."""

    width: int
    height: int
    left: int | None = None
    top: int | None = None


def _side_ok(value: object, low: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= MAX_SIDE


def _visible_on(screen: Screen, window: Geometry) -> bool:
    """Whether at least VISIBLE_STRIP pixels of the window lie on the screen, along both axes."""
    across = min(window.left + window.width, screen.left + screen.width) - max(window.left, screen.left)
    down = min(window.top + window.height, screen.top + screen.height) - max(window.top, screen.top)
    return across >= VISIBLE_STRIP and down >= VISIBLE_STRIP


def usable_geometry(saved: dict | None, screen: Screen | None) -> Geometry:
    """The geometry to open with: the saved one when it is plausible, else the first-run default. A position is kept
    only when a screen is known and the window would show on it."""
    if not saved or not all(key in saved for key in _GEOMETRY_KEYS):
        return Geometry(DEFAULT_WIDTH, DEFAULT_HEIGHT)
    width, height, left, top = (saved[key] for key in _GEOMETRY_KEYS)
    if not _side_ok(width, MIN_WIDTH) or not _side_ok(height, MIN_HEIGHT):
        return Geometry(DEFAULT_WIDTH, DEFAULT_HEIGHT)
    if screen is None or not (isinstance(left, int) and isinstance(top, int)):
        return Geometry(width, height)
    window = Geometry(width, height, left, top)
    if not _visible_on(screen, window):
        return Geometry(width, height)
    return window


def virtual_screen() -> Screen | None:
    """The Windows virtual screen (all monitors), or None where it is not known."""
    if sys.platform != "win32":
        return None
    try:
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        return Screen(
            user32.GetSystemMetrics(_SM_XVIRTUALSCREEN),
            user32.GetSystemMetrics(_SM_YVIRTUALSCREEN),
            user32.GetSystemMetrics(_SM_CXVIRTUALSCREEN),
            user32.GetSystemMetrics(_SM_CYVIRTUALSCREEN),
        )
    except (AttributeError, OSError):
        _log.warning("could not read the screen size: window positions are not restored", exc_info=True)
        return None


def _is_desktop(page: ft.Page) -> bool:
    return not page.web and page.platform in (ft.PagePlatform.WINDOWS, ft.PagePlatform.MACOS, ft.PagePlatform.LINUX)


async def restore(page: ft.Page) -> None:
    """Apply the saved geometry to a desktop window; other platforms keep their own size."""
    if not _is_desktop(page):
        page.window.width = DEFAULT_WIDTH
        page.window.height = DEFAULT_HEIGHT
        return
    try:
        raw = await ft.SharedPreferences().get(PREFS_KEY)
        saved = json.loads(raw) if raw else None
    except Exception:
        _log.warning("could not read the saved window geometry — using the default", exc_info=True)
        saved = None
    geometry = usable_geometry(saved if isinstance(saved, dict) else None, virtual_screen())
    page.window.width = geometry.width
    page.window.height = geometry.height
    if geometry.left is not None and geometry.top is not None:
        page.window.left = geometry.left
        page.window.top = geometry.top


async def remember(page: ft.Page) -> None:
    """Store the window's current size and position, after a move or resize. Never raises: a failed save is logged,
    so the caller (the window close, which must still close) can rely on it."""
    try:
        window = page.window
        values = {"width": window.width, "height": window.height, "left": window.left, "top": window.top}
        if any(value is None for value in values.values()):
            return
        await ft.SharedPreferences().set(PREFS_KEY, json.dumps(values))
    except Exception:
        _log.warning("could not save the window geometry", exc_info=True)
