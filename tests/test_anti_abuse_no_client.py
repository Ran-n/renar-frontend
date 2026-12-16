#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 02:23:13.680645
Revised: 2026/12/14 02:53:47.232075

A request the server gave no client address (an ASGI scope without "client") is one shared counting key, like the
visitors a trusted proxy forwarded with no usable address: it is throttled, never permabanned or flood-banned, so one
such request cannot ban every other clientless request.
"""

import asyncio

import pytest

import anti_abuse
from anti_abuse import AbuseGuardMiddleware
from forwarded_client import NO_CLIENT, bannable, client_ip

pytestmark = pytest.mark.regression


@pytest.fixture(autouse=True)
def guard_settings(monkeypatch):
    monkeypatch.setattr(anti_abuse, "ENABLED", True)
    monkeypatch.setattr(anti_abuse, "RATE_LIMIT_PER_MINUTE", 20)
    monkeypatch.setattr(anti_abuse, "FLOOD_BAN_PER_MINUTE", 40)
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "")


def _scope(path: str) -> dict:
    return {"type": "http", "path": path, "headers": [], "client": None, "query_string": b""}


async def _inner_app(scope, receive, send) -> None:
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b""})


async def _statuses(guard: AbuseGuardMiddleware, paths: list[str]) -> list[int]:
    codes: list[int] = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        if message["type"] == "http.response.start":
            codes.append(message["status"])

    for path in paths:
        await guard(_scope(path), receive, send)
    return codes


def test_a_clientless_request_is_keyed_as_no_client_and_is_not_bannable():
    assert client_ip(_scope("/")) == NO_CLIENT
    assert not bannable(NO_CLIENT)
    assert bannable("203.0.113.7")


def test_clientless_honeypot_hits_never_permaban_the_shared_key(monkeypatch):
    guard = AbuseGuardMiddleware(_inner_app)
    codes = asyncio.run(_statuses(guard, ["/.env"] * 3 + ["/"]))
    assert codes[:3] == [404, 404, 404]  # the honeypot answer, every time
    assert codes[3] == 200  # no permanent ban on the shared key: the next clientless request still gets through
    assert NO_CLIENT not in guard.permabanned
    assert NO_CLIENT not in guard.banned_until


def test_a_clientless_flood_is_throttled_and_never_flood_banned(monkeypatch):
    guard = AbuseGuardMiddleware(_inner_app)
    codes = asyncio.run(_statuses(guard, ["/"] * 45))
    assert codes[:20] == [200] * 20
    assert set(codes[20:]) == {429}  # throttled while the flood lasts, and nothing is banned
    assert NO_CLIENT not in guard.banned_until
    assert NO_CLIENT not in guard.permabanned
