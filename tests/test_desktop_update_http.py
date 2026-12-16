#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:05:48.666067
Revised: 2026/12/14 01:05:48.666067

The desktop updater's small HTTP reads (`update/http.py`): an answer must finish within a total deadline, not only
between reads, so a body trickling in under the per-read timeout is still refused.
"""

import httpx
import pytest

from update import http as http_module
from update.http import Http, HttpProblem, _read_limited

pytestmark = pytest.mark.regression


class _Response:
    def __init__(self, chunks: list[bytes]):
        self._chunks = chunks

    def iter_bytes(self):
        return iter(self._chunks)


def test_an_answer_read_within_its_deadline_is_returned():
    assert _read_limited(_Response([b"ab", b"cd"]), deadline=10.0, clock=lambda: 1.0) == b"abcd"


def test_an_answer_still_arriving_after_the_deadline_is_refused():
    clock = iter([5.0, 11.0]).__next__
    with pytest.raises(HttpProblem, match="too long"):
        _read_limited(_Response([b"ab", b"cd", b"ef"]), deadline=10.0, clock=clock)


def test_the_last_chunk_arriving_after_the_deadline_is_refused_too():
    with pytest.raises(HttpProblem, match="too long"):
        _read_limited(_Response([b"ab"]), deadline=10.0, clock=lambda: 11.0)


def test_an_answer_over_the_size_limit_is_still_refused():
    too_big = [b"x" * http_module.MAX_ANSWER_BYTES, b"x"]
    with pytest.raises(HttpProblem, match="too large"):
        _read_limited(_Response(too_big), deadline=10.0, clock=lambda: 1.0)


def test_a_get_past_the_total_deadline_is_a_problem(monkeypatch):
    monkeypatch.setattr(http_module, "ANSWER_DEADLINE_S", -1.0)

    def factory():
        return httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"{}")))

    with pytest.raises(HttpProblem, match="too long"):
        Http("0.0.0", factory).get_bytes("https://example.test/latest.json")


def test_a_get_within_the_deadline_returns_the_body():
    def factory():
        return httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"{}")))

    assert Http("0.0.0", factory).get_json("https://example.test/latest.json") == {}
