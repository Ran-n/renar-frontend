#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:22:13.169500
Revised: 2026/12/01 12:47:15.770758

Tests for events_stream.py: one stream per sign-in, closed at sign-out.
"""

import asyncio
import concurrent.futures
import contextlib
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest

import events_stream
from events_stream import EventsListener

_AsyncClient = httpx.AsyncClient


async def _ignore(event_type: str) -> None:
    pass


def _api(token="tok"):
    return SimpleNamespace(token=token, base_url="http://server")


def _client(respond):
    """httpx.AsyncClient whose requests are answered by `respond`."""

    def build(**kwargs):
        return _AsyncClient(transport=httpx.MockTransport(respond), **kwargs)

    return patch.object(events_stream.httpx, "AsyncClient", build)


def _run(listener, respond, *, rounds: int = 1):
    """Run the listener until it would sleep for the `rounds`th time; the waits."""
    waits = []

    async def sleep(seconds):
        waits.append(seconds)
        if len(waits) == rounds:
            raise asyncio.CancelledError

    async def go():
        with (
            _client(respond),
            patch.object(events_stream.asyncio, "sleep", sleep),
            contextlib.suppress(asyncio.CancelledError),  # this test's own stop
        ):
            await listener._run()

    asyncio.run(go())
    return waits


class TestListening:
    def test_every_event_is_handed_over_and_heartbeats_are_not(self):
        seen, sent = [], []

        async def handle(event_type):
            seen.append(event_type)

        def respond(request):
            sent.append(request.headers["authorization"])
            return httpx.Response(200, text=": heartbeat\n\nevent: a\ndata: {}\n\nevent:b\n\n")

        _run(EventsListener(_api(), handle), respond)
        assert seen == ["a", "b"]
        assert sent == ["Bearer tok"]

    def test_a_handler_error_is_logged_as_one_and_listening_goes_on(self, caplog):
        seen = []

        async def handle(event_type):
            seen.append(event_type)
            if event_type == "a":
                raise ValueError("view broke")

        _run(EventsListener(_api(), handle), lambda r: httpx.Response(200, text="event: a\n\nevent: b\n\n"))
        assert seen == ["a", "b"]
        assert "could not handle the server event a" in caplog.text
        assert "view broke" in caplog.text

    def test_a_dead_connection_is_noticed(self):
        # read=None waited for ever on a connection the phone's sleep had killed
        assert 25 < events_stream._TIMEOUT.read <= 120


class TestReconnecting:
    def test_the_wait_grows_and_the_reason_is_logged(self, caplog):
        def refuse(request):
            raise httpx.ConnectError("no route")

        with caplog.at_level("INFO"):
            waits = _run(EventsListener(_api(), _ignore), refuse, rounds=7)
        assert waits == [2, 4, 8, 16, 32, 60, 60]
        assert "no route" in caplog.text

    def test_a_connection_that_worked_resets_the_wait(self):
        answers = iter([503, 503, 200, 503])
        waits = _run(EventsListener(_api(), _ignore), lambda r: httpx.Response(next(answers)), rounds=4)
        assert waits == [2, 4, 2, 4]

    def test_a_bug_is_logged_with_its_traceback(self, caplog):
        def broken(request):
            raise ValueError("a bug")

        _run(EventsListener(_api(), _ignore), broken)
        assert "Traceback" in caplog.text and "a bug" in caplog.text

    def test_a_refused_session_is_not_retried(self):
        assert _run(EventsListener(_api(), _ignore), lambda r: httpx.Response(401)) == []

    def test_signed_out_it_ends(self):
        assert _run(EventsListener(_api(token=None), _ignore), lambda r: httpx.Response(200)) == []


class TestStartAndStop:
    @pytest.fixture
    def tasks(self):
        return []

    @pytest.fixture
    def run_task(self, tasks):
        def run(coroutine_function):
            tasks.append(concurrent.futures.Future())
            return tasks[-1]

        return run

    def test_only_one_stream_at_a_time(self, run_task, tasks):
        listener = EventsListener(_api(), _ignore)
        listener.start(run_task)
        listener.start(run_task)
        assert len(tasks) == 1

    def test_signed_out_none_is_opened(self, run_task, tasks):
        EventsListener(_api(token=None), _ignore).start(run_task)
        assert tasks == []

    def test_stopping_closes_it_and_the_next_account_gets_its_own(self, run_task, tasks):
        # the previous account's stream kept running with its token, and the
        # next account's never opened: "already running"
        listener = EventsListener(_api("a"), _ignore)
        listener.start(run_task)
        listener.stop()
        assert tasks[0].cancelled()
        listener.start(run_task)
        assert len(tasks) == 2 and not tasks[1].cancelled()

    def test_one_that_ended_is_started_again(self, run_task, tasks):
        listener = EventsListener(_api(), _ignore)
        listener.start(run_task)
        tasks[0].set_result(None)
        listener.start(run_task)
        assert len(tasks) == 2

    def test_stopping_twice_is_fine(self):
        EventsListener(_api(), _ignore).stop()


def test_the_stream_client_is_built_on_the_shared_tls_context():
    """A client made without `verify` loads the certificate store again for each connection."""
    from api_client import _tls_context

    listener = EventsListener(_api(), _ignore)
    with patch.object(events_stream.httpx, "AsyncClient") as client:
        listener._new_client()
    assert client.call_args.kwargs["verify"] is _tls_context()
    assert client.call_args.kwargs["base_url"] == "http://server"
