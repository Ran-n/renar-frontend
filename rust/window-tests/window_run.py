#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:29.613880
Revised: 2026/12/29 21:51:38.771544

Builds the app and the server, starts one server, and plays the areas several at once. Each area is a `journey_*.py`
with a `play`; they share the server, never an account.
"""

import importlib
import logging
import os
import subprocess
import time
from collections.abc import Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import window_backend
import window_web
from window_app import with_stack
from window_backend import Backend
from window_stage import WEB, Tools, stage
from window_windows import Leash

_log = logging.getLogger("window_run")
RUST = Path(__file__).resolve().parents[1]
# the longest first, so none of them is what the rest wait for at the end
AREAS = ("titles", "series", "talk", "around", "doors", "account", "shelves", "guard", "looks")
if WEB:
    AREAS += ("tabs",)  # what only a browser has
_AT_ONCE = 4
_STACK_PART = 8  # of the 8 MB it ships with: the 1 MB Windows gives by itself, where a save once closed the app


class Played:
    """The areas, each playing or done, and what they saw of the app."""

    def __init__(self) -> None:
        self.areas: dict[str, Future[None]] = {}
        self.writes: set[str] = set()
        self.screens: set[str] = set()
        self.lost_spaces: set[str] = set()

    @property
    def is_whole(self) -> bool:
        """Whether every area played to its end: only then is something missing a gap of the tests."""
        return set(self.areas) == set(AREAS) and not any(area.exception() for area in self.areas.values())


def build_app() -> Path:
    """The plain debug build, the same one `cargo test` leaves most of."""
    # this address is also read while building, for a release
    env = {name: value for name, value in os.environ.items() if name != "RENAR_API_URL"}
    command = ["cargo", "build", "--quiet", "--locked", "-p", "renar-rust", "--features", "desktop"]
    built = subprocess.run(command, cwd=RUST, env=env, capture_output=True, text=True, encoding="utf-8", check=False)
    if built.returncode:
        raise AssertionError(f"the app didn't build:\n{built.stderr[-3000:]}")
    return Path(env.get("CARGO_TARGET_DIR", RUST / "target")) / "debug" / "renar-rust.exe"


def _play(tools: Tools, area: str, played: Played) -> None:
    started = time.monotonic()
    with stage(tools, area) as on:
        try:
            importlib.import_module(f"journey_{area}").play(on)
        finally:
            # one line each: the threads share the sets, and adding to a set is one step of Python's
            played.writes.update(on.proxy.taken())
            played.screens.update(on.reader.screens)
            played.lost_spaces.update(on.reader.lost_spaces)
    _log.info("%s took %.0f s", area, time.monotonic() - started)


@contextmanager
def playing(areas: list[str], folder: Path) -> Iterator[Played]:
    """Start `areas`. At the end the ones that didn't start yet are dropped, and the others finish and tidy up."""
    app = folder / "renar.exe"
    served = None
    if WEB:
        app = window_web.build()
        served = window_web.serve(app)
    else:
        with_stack(build_app(), app, part=_STACK_PART)
    leash, played = Leash(), Played()
    backend = Backend(window_backend.build(), folder / "server", leash)
    pool = ThreadPoolExecutor(_AT_ONCE)
    try:
        tools = Tools(app, backend, folder)
        played.areas = {area: pool.submit(_play, tools, area, played) for area in areas}
        yield played
    finally:
        pool.shutdown(cancel_futures=True)
        backend.stop()
        leash.drop()
        if served:
            served.kill()
