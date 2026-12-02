#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/11/30 08:44:13.328850

Quit must not wait on background work: the logging queue is detached, queued
API calls and warm-ups are cancelled (running ones finish alone), and the
pre-loader stops between screens. Each stop leaves its pool usable, so a
second session in the same process still works.
"""

import logging
import threading
from concurrent.futures import Future
from types import SimpleNamespace
from unittest.mock import patch

import pytest

import api_client
import async_logging
import image_disk_cache
import prewarm


@pytest.fixture
def gate():
    """A release switch the blocking jobs wait on, so queued ones stay queued."""
    event = threading.Event()
    yield event
    event.set()


@pytest.fixture
def restored_pending_warmups():
    """The warm-up set is process-wide: a test may use it, but puts back what was in it before, instead of clearing it
    for every other test."""
    saved = set(image_disk_cache._pending_warmups)
    yield
    with image_disk_cache._pending_lock:
        image_disk_cache._pending_warmups.clear()
        image_disk_cache._pending_warmups.update(saved)


@pytest.fixture
def restored_pending_fetches():
    """The API-call set is process-wide, like the warm-up set: restored after the test, not cleared."""
    saved = set(api_client._pending_fetches)
    yield
    with api_client._pending_lock:
        api_client._pending_fetches.clear()
        api_client._pending_fetches.update(saved)


def test_shutdown_detaches_the_queue_handler_from_the_root_logger():
    root = logging.getLogger("shutdown_test_root")
    root.handlers.clear()
    written: list[logging.LogRecord] = []

    class Sink(logging.Handler):
        def emit(self, record):
            written.append(record)

    try:
        assert async_logging.configure(logging.INFO, "%(message)s", root=root, output=Sink()) is True
        assert len(root.handlers) == 1
        async_logging.shutdown()
        assert root.handlers == []
        root.info("after shutdown")
        assert all(record.getMessage() != "after shutdown" for record in written)
    finally:
        async_logging.shutdown()
        root.handlers.clear()


def test_stop_fetch_pool_cancels_queued_calls_and_the_pool_stays_usable(gate, restored_pending_fetches):
    blockers = api_client.submit_all(*[lambda: gate.wait(5) for _ in range(api_client._fetch_pool._max_workers)])
    queued = api_client.submit_all(*[lambda: "later" for _ in range(5)])
    try:
        api_client.stop_fetch_pool()
        assert all(future.cancelled() for future in queued)
    finally:
        gate.set()
    for future in blockers:
        future.result(timeout=5)
    assert api_client.submit_all(lambda: "still working")[0].result(timeout=5) == "still working"


def test_stop_fetch_pool_leaves_finished_calls_alone(restored_pending_fetches):
    done = api_client.submit_all(lambda: 7)[0]
    assert done.result(timeout=5) == 7
    api_client.stop_fetch_pool()
    assert done.result() == 7


def test_stop_cancels_queued_warm_ups_and_later_ones_still_run(gate, restored_pending_warmups):
    blockers = [image_disk_cache._executor.submit(gate.wait, 5) for _ in range(4)]
    queued: list[Future] = []
    for _ in range(3):
        queued.append(image_disk_cache._executor.submit(lambda: None))
        image_disk_cache._pending_warmups.add(queued[-1])
    try:
        image_disk_cache.stop()
        assert all(future.cancelled() for future in queued)
    finally:
        gate.set()
    for future in blockers:
        future.result(timeout=5)
    later = image_disk_cache._executor.submit(lambda: "ok")
    assert later.result(timeout=5) == "ok"


def test_the_pre_loader_stops_between_screens(monkeypatch):
    imported: list[str] = []

    def fake_import(name: str):
        imported.append(name)
        if len(imported) == 1:
            prewarm.stop()  # quit arrives while the first screen loads
        return SimpleNamespace()

    monkeypatch.setattr(prewarm, "_stop", threading.Event())
    monkeypatch.setattr(prewarm, "_started", threading.Lock())
    monkeypatch.setattr(prewarm, "_PAUSE_S", 0)
    monkeypatch.setattr(prewarm, "_warm_new_modules", lambda warmed: None)
    with patch.object(prewarm.importlib, "import_module", side_effect=fake_import):
        prewarm.load_screens(["views.a", "views.b", "views.c"], ())
    assert imported == ["views.a"]
