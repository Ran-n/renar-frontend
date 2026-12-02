#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 23:55:00.000000
Revised: 2026/11/30 23:55:00.000000

ApiClient.close(): a session that ends releases its pooled connections and its
cached results; a call after that still works, on a one-off connection that is
closed as soon as it finishes; reopen() pools again.
"""

import threading

import httpx
import pytest

from api_client import ApiClient


@pytest.fixture
def opened(monkeypatch):
    """Every client ApiClient builds is a MockTransport client; the list keeps them all, to check they are closed."""
    built: list[httpx.Client] = []

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True})

    def new_client(self):
        client = httpx.Client(base_url=self.base_url, transport=httpx.MockTransport(handler))
        built.append(client)
        return client

    monkeypatch.setattr(ApiClient, "_new_client", new_client)
    return built


def test_close_closes_the_pooled_client_and_forgets_the_cached_results(opened):
    api = ApiClient(base_url="http://test")
    api.server_info()
    pooled = api._pool
    api.cache_set_changed("search:x", [1, 2])
    api.close()
    assert pooled.is_closed
    assert api._pool is None
    assert api.cache_get("search:x") is None


def test_a_call_after_close_works_and_leaves_no_pool_behind(opened):
    api = ApiClient(base_url="http://test")
    api.close()
    assert api.server_info() == {"ok": True}
    assert api._pool is None
    assert all(client.is_closed for client in opened)


def test_reopen_pools_connections_again(opened):
    api = ApiClient(base_url="http://test")
    api.close()
    api.reopen()
    api.server_info()
    assert api._pool is not None
    assert not api._pool.is_closed


def test_close_during_a_request_closes_the_client_only_when_the_request_ends(monkeypatch):
    gate, arrived = threading.Event(), threading.Event()

    def handler(request: httpx.Request) -> httpx.Response:
        arrived.set()
        gate.wait(5)
        return httpx.Response(200, json={"ok": True})

    def new_client(self):
        return httpx.Client(base_url=self.base_url, transport=httpx.MockTransport(handler))

    monkeypatch.setattr(ApiClient, "_new_client", new_client)
    api = ApiClient(base_url="http://test")
    result: dict = {}
    worker = threading.Thread(target=lambda: result.update(value=api.server_info()))
    worker.start()
    try:
        assert arrived.wait(5)
        pooled = api._pool
        api.close()
        assert not pooled.is_closed, "a request in flight keeps its client"
    finally:
        gate.set()
    worker.join(5)
    assert result["value"] == {"ok": True}
    assert pooled.is_closed


def test_close_twice_is_harmless(opened):
    api = ApiClient(base_url="http://test")
    api.server_info()
    api.close()
    api.close()
    assert api._pool is None


def test_set_base_url_still_retires_the_old_pool(opened):
    api = ApiClient(base_url="http://one")
    api.server_info()
    old = api._pool
    api.set_base_url("http://two")
    assert old.is_closed
    assert api.base_url == "http://two"
