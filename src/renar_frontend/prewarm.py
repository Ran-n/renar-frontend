#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/23 15:00:17.931999
Revised: 2026/11/29 16:25:42.042949

Load, in the background, everything the first visit to a screen would import.

A screen's module is imported on its first visit (main.py's `_view`), and
Flet itself imports each control's module the first time `ft.<Name>` is used.
Both imports run on the UI loop, which they hold for as long as the disk
takes: seconds on a phone or a busy machine. Importing them here, off the
loop, leaves nothing to load by the time a screen is opened.
"""

import importlib
import logging
import sys
import threading
from collections.abc import Iterator
from pathlib import Path
from types import CodeType, ModuleType

import flet as ft

import branding

_log = logging.getLogger(__name__)

# Logged when everything is loaded; tests/integration/conftest.py waits for it.
DONE_MESSAGE = "screens pre-loaded"

# Pause between screens, so taps keep getting a turn.
_PAUSE_S = 0.05

# Not resolved: the modules' own `__file__` isn't either, and Android runs the
# app from /data/user/0, a link to /data/data.
_APP_DIR = Path(__file__).parent
_FLET_NAMES = frozenset(ft.__all__)

_started = threading.Lock()
_stop = threading.Event()


def stop() -> None:
    """Quit: the load loop ends after the module it is on, instead of loading
    every remaining screen before the process may exit."""
    _stop.set()


def load_screens(modules: list[str], frame_sets: tuple[str, ...]) -> None:
    """Load the logo's `frame_sets`, the screen `modules` and the Flet controls
    they use. Blocking: call it from a worker thread. Runs once per process
    (the lock is never released): a web server has one set of modules for all
    its visitors."""
    if not _started.acquire(blocking=False):
        return
    branding.load_frame_sets(frame_sets)  # first: the loading screen shows one
    warmed: set[str] = set()
    for name in dict.fromkeys(modules):
        if _stop.is_set():
            _log.info("pre-loading stopped: the app is closing")
            return
        try:
            importlib.import_module(name)
        except Exception:
            # the route's own import raises this again where the user sees it
            _log.warning("could not pre-import %s", name, exc_info=True)
        _warm_new_modules(warmed)
        _stop.wait(_PAUSE_S)
    _log.info("%s: %d modules", DONE_MESSAGE, len(warmed))


def _warm_new_modules(warmed: set[str]) -> None:
    """Load the Flet controls of every app module imported since the last
    call; `warmed` holds the ones already done."""
    for name, module in list(sys.modules.items()):
        if name not in warmed and _is_app_module(module):
            warmed.add(name)
            _warm_flet_names(name, module)


def _is_app_module(module: ModuleType) -> bool:
    path = getattr(module, "__file__", None)
    # no spec: run as a script, so there is no loader to ask for its code
    return path is not None and module.__spec__ is not None and _APP_DIR in Path(path).parents


def _warm_flet_names(name: str, module: ModuleType) -> None:
    try:
        code = module.__spec__.loader.get_code(module.__spec__.name)
        for flet_name in _FLET_NAMES.intersection(_names_in(code)):
            getattr(ft, flet_name)  # Flet imports the module behind it
    except Exception:
        # only speed is lost: the screen loads them itself on its first visit
        _log.warning("could not pre-load the Flet controls of %s", name, exc_info=True)


def _names_in(code: CodeType) -> Iterator[str]:
    """Every global and attribute name that `code` and the code nested in it
    use. One that only happens to match a Flet name costs an import at most."""
    yield from code.co_names
    for const in code.co_consts:
        if isinstance(const, CodeType):
            yield from _names_in(const)
