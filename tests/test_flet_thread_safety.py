#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/10 22:29:06.929782
Revised: 2026/11/30 08:44:04.050913

Tests for flet_thread_safety.py: Flet session writes made from worker threads
run on the session's event loop, one at a time, and the caller still sees the
result or the error.

Uses a real `flet.messaging.session.Session` and a real running event loop;
only the socket connection is faked. It still msgpack-encodes every message
like Flet's socket server does, because Flet takes the list snapshots its next
diff compares against during that encoding.
"""

import asyncio
import concurrent.futures
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import MagicMock

import flet as ft
import msgpack
import pytest
from flet.controls.base_control import BaseControl
from flet.messaging.protocol import configure_encode_object_for_msgpack
from flet.messaging.session import Session

import flet_thread_safety
from flet_thread_safety import install, run_on_loop, wait_for


@pytest.fixture
def loop():
    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, name="test-flet-loop", daemon=True)
    thread.start()
    yield loop
    loop.call_soon_threadsafe(loop.stop)
    thread.join(timeout=5)
    loop.close()


class FakeConnection:
    """A Flet connection that encodes each outgoing message and records the thread it was sent on."""

    def __init__(self, loop):
        self.loop = loop
        self.pubsubhub = MagicMock()
        self.sent_on: list[str] = []
        self.overlaps = 0
        self.fail_with: Exception | None = None
        self._busy = threading.Lock()

    def send_message(self, message):
        if self.fail_with is not None:
            raise self.fail_with
        if not self._busy.acquire(blocking=False):
            self.overlaps += 1
            return
        try:
            encode(message.body)
            self.sent_on.append(threading.current_thread().name)
        finally:
            self._busy.release()


def encode(body):
    return msgpack.packb(body, default=configure_encode_object_for_msgpack(BaseControl))


def _on(loop, fn):
    """Run `fn` on `loop` and return its result (test helper, not under test)."""

    async def run():
        return fn()

    return asyncio.run_coroutine_threadsafe(run(), loop).result(timeout=5)


@pytest.fixture
def session(loop):
    install()
    conn = FakeConnection(loop)
    session = _on(loop, lambda: Session(conn))
    _on(loop, lambda: encode(session.get_page_patch()))  # what a connecting client receives first
    return session, conn


def _mount_texts(loop, session, count):
    page = session.page
    texts = [ft.Text(f"t{i}") for i in range(count)]

    def mount():
        page.views[0].controls.append(ft.Column(texts))
        page.update()

    _on(loop, mount)
    return texts


class TestInstall:
    def test_wraps_each_session_write_once(self):
        install()
        first = {name: getattr(Session, name) for name in ("patch_control", "schedule_update", "error")}
        install()
        for name, method in first.items():
            assert getattr(Session, name) is method
            assert getattr(method, flet_thread_safety._INSTALLED_FLAG)


class TestWorkerUpdates:
    def test_update_from_a_worker_thread_is_sent_from_the_loop(self, loop, session):
        sess, conn = session
        (text,) = _mount_texts(loop, sess, 1)
        conn.sent_on.clear()

        def work():
            text.value = "changed"
            text.update()

        worker = threading.Thread(target=work, name="test-worker")
        worker.start()
        worker.join(timeout=5)

        assert conn.sent_on == ["test-flet-loop"]

    def test_many_concurrent_worker_updates_never_overlap(self, loop, session):
        sess, conn = session
        texts = _mount_texts(loop, sess, 8)
        conn.sent_on.clear()

        def hammer(text):
            for n in range(100):
                text.value = f"{text.value[:2]}-{n}"
                text.update()
            sess.page.update()

        with ThreadPoolExecutor(max_workers=8) as pool:
            for f in [pool.submit(hammer, t) for t in texts]:
                f.result(timeout=30)

        assert conn.overlaps == 0
        assert set(conn.sent_on) == {"test-flet-loop"}
        final = _on(loop, lambda: [t.value for t in texts])
        assert final == [f"t{i}-99" for i in range(8)]

    def test_update_on_the_loop_runs_directly(self, loop, session):
        sess, conn = session
        (text,) = _mount_texts(loop, sess, 1)
        conn.sent_on.clear()

        def change():
            text.value = "on loop"
            text.update()

        _on(loop, change)

        assert conn.sent_on == ["test-flet-loop"]

    def test_error_from_a_worker_reaches_the_caller(self, loop, session):
        sess, conn = session
        (text,) = _mount_texts(loop, sess, 1)
        conn.fail_with = ConnectionError("socket gone")

        def work():
            text.value = "lost"
            text.update()

        with ThreadPoolExecutor(max_workers=1) as pool, pytest.raises(ConnectionError, match="socket gone"):
            pool.submit(work).result(timeout=5)


class TestRunOnLoop:
    def test_returns_the_result(self, loop):
        assert run_on_loop(loop, lambda a, b: a + b, 2, 3) == 5

    def test_reraises_the_exception(self, loop):
        def boom():
            raise ValueError("boom")

        with pytest.raises(ValueError, match="boom"):
            run_on_loop(loop, boom)

    def test_closed_loop_raises(self):
        closed = asyncio.new_event_loop()
        closed.close()

        with pytest.raises(RuntimeError):
            run_on_loop(closed, lambda: None)

    def test_loop_that_never_runs_the_call_raises_instead_of_hanging(self, monkeypatch):
        monkeypatch.setattr(flet_thread_safety, "_POLL_S", 0.05)
        idle = asyncio.new_event_loop()  # open but not running
        try:
            with pytest.raises(RuntimeError, match="stopped"):
                run_on_loop(idle, lambda: None)
        finally:
            idle.close()


def test_a_call_ending_right_after_the_wait_is_no_timeout():
    """Regression: a future that completed between the wait timing out and the
    check raised that wait's TimeoutError instead of its own result."""

    class _JustLate(concurrent.futures.Future):
        def result(self, timeout=None):
            if timeout is not None:
                self.set_result("done")
                raise concurrent.futures.TimeoutError
            return super().result()

    assert wait_for(_JustLate(), None) == "done"


def test_a_calls_own_timeout_error_is_raised():
    future = concurrent.futures.Future()
    future.set_exception(TimeoutError("its own"))
    with pytest.raises(TimeoutError, match="its own"):
        wait_for(future, None)
