#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/15 22:05:02.042439
Revised: 2026/11/30 21:50:46.358539

Tests for async_logging.py: log records are formatted and written by a
background thread, in order, and nothing is lost at shutdown.
"""

import io
import logging
import threading

import pytest

import async_logging

pytestmark = pytest.mark.regression


@pytest.fixture
def root():
    """A stand-in for the root logger of a fresh process: no handlers yet.

    The real root can't be used: pytest hangs its own capture handlers on it
    for the duration of every test.
    """
    yield logging.Logger("root-standin")
    async_logging.shutdown()


@pytest.fixture
def written():
    """(handler, stream): an output handler writing to memory, not stderr."""
    stream = io.StringIO()
    return logging.StreamHandler(stream), stream


class TestConfigure:
    def test_root_gets_only_the_enqueueing_handler(self, root, written):
        assert async_logging.configure(logging.INFO, "%(message)s", root=root, output=written[0]) is True
        assert [type(h) for h in root.handlers] == [async_logging._EnqueueOnly]
        assert root.level == logging.INFO

    def test_does_nothing_when_logging_is_already_configured(self, root, written):
        existing = logging.NullHandler()
        root.addHandler(existing)
        assert async_logging.configure(logging.INFO, "%(message)s", root=root, output=written[0]) is False
        assert root.handlers == [existing]
        assert async_logging._listener is None

    def test_real_root_with_handlers_is_left_alone(self):
        # under pytest (and after an earlier call) the real root has handlers
        before = logging.getLogger().handlers[:]
        assert before
        assert async_logging.configure(logging.INFO, "%(message)s") is False
        assert logging.getLogger().handlers == before

    def test_records_come_out_formatted_and_in_order(self, root, written):
        async_logging.configure(logging.INFO, "%(levelname)s %(name)s: %(message)s", root=root, output=written[0])
        for i in range(50):
            root.info("line %d", i)
        async_logging.shutdown()
        assert written[1].getvalue().splitlines() == [f"INFO root-standin: line {i}" for i in range(50)]

    def test_level_is_respected(self, root, written):
        async_logging.configure(logging.INFO, "%(message)s", root=root, output=written[0])
        root.debug("hidden")
        root.warning("shown")
        async_logging.shutdown()
        assert written[1].getvalue().splitlines() == ["shown"]


class TestCallerDoesNotWait:
    def test_formatting_happens_off_the_calling_thread(self, root, written):
        formatted_on = []

        class TrackingFormatter(logging.Formatter):
            def format(self, record):
                formatted_on.append(threading.current_thread())
                return super().format(record)

        handler, stream = written
        async_logging.configure(logging.INFO, "%(message)s", root=root, output=handler)
        handler.setFormatter(TrackingFormatter("%(message)s"))
        try:
            raise ValueError("boom")
        except ValueError:
            root.exception("failed")
        async_logging.shutdown()
        assert formatted_on
        assert threading.current_thread() not in formatted_on
        assert "ValueError: boom" in stream.getvalue()

    def test_slow_output_does_not_hold_the_caller(self, root):
        release = threading.Event()

        class SlowHandler(logging.Handler):
            def emit(self, record):
                release.wait(5)

        async_logging.configure(logging.INFO, "%(message)s", root=root, output=SlowHandler())
        done = threading.Event()

        def log_it():
            root.info("x")
            done.set()

        threading.Thread(target=log_it, daemon=True).start()
        try:
            assert done.wait(1), "the log call waited for the output"
        finally:
            release.set()


class TestShutdown:
    def test_queued_records_are_written_before_stopping(self, root, written):
        async_logging.configure(logging.INFO, "%(message)s", root=root, output=written[0])
        root.info("last words")
        async_logging.shutdown()
        assert written[1].getvalue() == "last words\n"
        assert async_logging._listener is None

    def test_is_idempotent(self, root, written):
        async_logging.configure(logging.INFO, "%(message)s", root=root, output=written[0])
        async_logging.shutdown()
        async_logging.shutdown()

    def test_without_configure_does_nothing(self):
        async_logging.shutdown()


class TestIsRunning:
    def test_before_during_and_after(self, root, written):
        assert async_logging.is_running() is False
        async_logging.configure(logging.INFO, "%(message)s", root=root, output=written[0])
        assert async_logging.is_running() is True
        async_logging.shutdown()
        assert async_logging.is_running() is False


class TestUvicornThroughTheQueue:
    """With ``log_config=None`` uvicorn's loggers have no handlers and pass
    their records to the root, so a traceback from a closed tab is formatted
    on the logging thread, not on the event loop serving every visitor."""

    def test_a_uvicorn_traceback_returns_at_once_and_comes_out_formatted(self, root, written):
        release = threading.Event()
        handler, stream = written

        class HeldOutput(logging.StreamHandler):
            def emit(self, record):
                release.wait(5)
                super().emit(record)

        held = HeldOutput(stream)
        async_logging.configure(logging.INFO, "%(levelname)s %(name)s: %(message)s", root=root, output=held)
        uvicorn_error = logging.Logger("uvicorn.error")
        uvicorn_error.parent = root
        done = threading.Event()

        def log_it():
            try:
                raise ConnectionResetError("tab closed")
            except ConnectionResetError:
                uvicorn_error.exception("Exception in ASGI application")
            done.set()

        threading.Thread(target=log_it, daemon=True).start()
        try:
            assert done.wait(1), "uvicorn's log call waited for the output"
        finally:
            release.set()
        async_logging.shutdown()
        text = stream.getvalue()
        assert text.startswith("ERROR uvicorn.error: Exception in ASGI application")
        assert "ConnectionResetError: tab closed" in text
