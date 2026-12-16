#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/09 10:00:00.000000
Revised: 2026/12/14 01:17:04.641871

Every httpx client the app makes is built by one factory (api_client's
new_http_client and new_async_http_client), so the plain-http refusal of a
built copy applies to images, share cards, the update check and download, the
events stream and the anti-abuse calls alike. Only the build and publish tool
(launcher.py) makes its own client.
"""

import asyncio
import re
from pathlib import Path

import httpx
import pytest

import api_client
import image_disk_cache
import share_cover
from api_client import ApiClient, InsecureRedirectError, new_async_http_client, new_http_client
from events_stream import EventsListener

PLAIN = "http://public.example/poster.jpg"
SRC = Path(__file__).resolve().parents[1] / "src" / "renar_frontend"


def _ok(request):
    return httpx.Response(200)


def test_a_built_copy_refuses_a_plain_http_request_from_the_sync_factory(monkeypatch):
    monkeypatch.setattr(api_client, "build_channel", lambda: "apk")
    client = new_http_client(transport=httpx.MockTransport(_ok))
    with pytest.raises(InsecureRedirectError):
        client.get(PLAIN)


def test_a_source_checkout_allows_a_plain_http_request_from_the_sync_factory(monkeypatch):
    monkeypatch.setattr(api_client, "build_channel", lambda: "source")
    client = new_http_client(transport=httpx.MockTransport(_ok))
    assert client.get(PLAIN).status_code == 200


def test_a_built_copy_refuses_a_plain_http_request_from_the_async_factory(monkeypatch):
    monkeypatch.setattr(api_client, "build_channel", lambda: "apk")

    async def fetch():
        async with new_async_http_client(transport=httpx.MockTransport(_ok)) as client:
            await client.get(PLAIN)

    with pytest.raises(InsecureRedirectError):
        asyncio.run(fetch())


def test_a_built_copy_still_fetches_https_from_the_async_factory(monkeypatch):
    monkeypatch.setattr(api_client, "build_channel", lambda: "apk")

    async def fetch():
        async with new_async_http_client(transport=httpx.MockTransport(_ok)) as client:
            return (await client.get("https://public.example/poster.jpg")).status_code

    assert asyncio.run(fetch()) == 200


def test_the_image_and_share_card_clients_carry_the_refusal():
    # both build their client on first use (_http), so each is asked for one here
    for client in (image_disk_cache._http(), share_cover._http()):
        assert api_client.refuse_plain_http_in_built_copy in client.event_hooks["request"]


def test_the_events_stream_client_refuses_plain_http_in_a_built_copy(monkeypatch):
    monkeypatch.setattr(api_client, "build_channel", lambda: "apk")
    api = ApiClient(base_url="https://api.renar.app", sends_clock=False)
    listener = EventsListener(api, lambda _event: None)
    client = listener._new_client()
    client._transport = httpx.MockTransport(_ok)

    async def fetch():
        await client.get(PLAIN)

    with pytest.raises(InsecureRedirectError):
        asyncio.run(fetch())


def test_no_app_module_builds_a_client_or_calls_httpx_directly():
    """The factory is the only place an httpx client is built. launcher.py is the build and publish tool, which
    talks to Telegram, not part of the app."""
    allowed = {"api_client.py", "launcher.py"}
    call = re.compile(r"httpx\.(Client|AsyncClient|get|post|put|delete|patch|request|stream)\(")
    offenders = [
        str(path.relative_to(SRC))
        for path in SRC.rglob("*.py")
        if path.name not in allowed and call.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []
