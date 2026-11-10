#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 03:02:57.902260
Revised: 2026/11/10 09:48:06.159622

Shared test setup: the app uses flat imports (`from i18n import tr`) with
src/renar_frontend on the path — mirror that here.
"""

import sys
import threading
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src" / "renar_frontend"
sys.path.insert(0, str(SRC))


class OverlapProbe:
    """Proves two fake API calls run at the same time, not one after another.

    `waiting(value)` is a side effect that blocks until a `starting(value)`
    side effect has begun, then records whether it did. Run sequentially the
    wait times out (the waiting call goes first and the other hasn't started),
    so `overlapped` ends up `[False]` instead of `[True]`. Views swallow
    exceptions from their fetches, hence a recorded flag, not an assert.
    """

    TIMEOUT_S = 2

    def __init__(self):
        self.started = threading.Event()
        self.overlapped: list[bool] = []

    def waiting(self, value):
        def call(*_a, **_k):
            self.overlapped.append(self.started.wait(self.TIMEOUT_S))
            return value

        return call

    def starting(self, value):
        def call(*_a, **_k):
            self.started.set()
            return value

        return call


@pytest.fixture
def overlap() -> OverlapProbe:
    return OverlapProbe()
