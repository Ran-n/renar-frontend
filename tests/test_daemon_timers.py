#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/11/29 16:25:47.245302

Every debounce or retry timer is a daemon thread: a pending one must never
hold the app open on quit. Checked by reading the source, since the timers are
created inside view closures that a unit test cannot reach directly.
"""

import re
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "src" / "renar_frontend"
TIMER_CALL = re.compile(r"threading\.Timer\(")
DAEMON_FLAG = re.compile(r"\w+\.daemon = True\b")


def _files_creating_timers() -> list[Path]:
    return sorted(path for path in SOURCE.rglob("*.py") if TIMER_CALL.search(path.read_text(encoding="utf-8")))


def test_timers_exist_to_check():
    assert _files_creating_timers(), "the scan finds no timers: its pattern is stale"


@pytest.mark.parametrize("path", _files_creating_timers(), ids=lambda p: p.name)
def test_every_timer_in_the_file_is_a_daemon(path):
    text = path.read_text(encoding="utf-8")
    assert len(DAEMON_FLAG.findall(text)) >= len(TIMER_CALL.findall(text)), (
        f"{path.name}: a threading.Timer is not marked daemon=True"
    )
