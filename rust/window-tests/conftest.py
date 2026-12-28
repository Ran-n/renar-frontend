#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:18.733729
Revised: 2026/12/28 04:18:27.293364

What every window test starts from: both programs built, one server, and the areas played, several at once.
"""

import logging
import os
import shutil
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

if sys.platform != "win32":
    collect_ignore_glob = ["test_window_*.py"]  # they press the Windows program
else:
    import window_run
    from window_windows import forget_credentials, is_running, remove

_log = logging.getLogger("window_tests")
RUNS = Path(os.environ.get("PUBLIC", ".")) / "renar-tests"


def _sweep() -> None:
    """Take away what a run left that was ended before it could tidy up."""
    for folder in RUNS.glob("run-[0-9]*"):
        pid = int(folder.name.split("-")[1])
        if not is_running(pid, since=folder.stat().st_ctime):
            _log.warning("tidying up after the run %s", folder.name)
            forget_credentials(f"{folder.name}-")
            remove(folder)


@pytest.fixture(scope="session")
def run_folder() -> Iterator[Path]:
    """A folder for this run, outside anybody's profile. Nothing of it stays."""
    _sweep()
    folder = RUNS / f"run-{os.getpid()}-{int(time.time())}"
    folder.mkdir(parents=True)
    yield folder
    remove(folder)
    if RUNS.is_dir() and not any(RUNS.iterdir()):
        shutil.rmtree(RUNS, ignore_errors=True)


@pytest.fixture(scope="session")
def played(request: pytest.FixtureRequest, run_folder: Path) -> Iterator[window_run.Played]:
    """The areas of the tests that were asked for, already playing."""
    areas = [
        item.callspec.params["area"] for item in request.session.items if "area" in getattr(item, "fixturenames", ())
    ]
    with window_run.playing(list(dict.fromkeys(areas)), run_folder) as played:
        yield played
