#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 03:02:57.902260
Revised: 2026/12/24 16:29:33.508632

Shared test setup: the app uses flat imports (`from i18n import tr`) with
src/renar_frontend on the path — mirror that here.
"""

import sys
import threading
from pathlib import Path

import pytest
from hypothesis import HealthCheck, settings

# Hypothesis fails a test whose examples are slow to make or to run: on a busy PC that measures the load, not the code.
settings.register_profile("renar", deadline=None, suppress_health_check=[HealthCheck.too_slow])
settings.load_profile("renar")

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


@pytest.fixture
def inline_lazy_commit(monkeypatch):
    """Applies lazy-list rows at once: for fake pages with no event loop to run them on (use with usefixtures)."""
    monkeypatch.setattr("views.lazy_list._commit", lambda pg, mutate: mutate())


@pytest.fixture
def trust_test_key(monkeypatch):
    """Trust only the throwaway test key (tests_support_signing.py) in place
    of the built-in release keys while a test runs."""
    from tests_support_signing import TEST_KEY  # needs SRC on sys.path, set above

    import update_signature  # flat app module, importable once SRC is on sys.path

    monkeypatch.setattr(update_signature, "RELEASE_KEYS", (TEST_KEY,))
