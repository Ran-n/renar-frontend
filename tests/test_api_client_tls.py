#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 21:52:54.460076
Revised: 2026/11/30 21:52:54.460076

The trusted certificates are read once per process and never by making an
ApiClient (which happens on the UI loop): the pooled httpx client is built on
the first request, with one shared, fully checking TLS context.
"""

import ssl
import threading
from unittest.mock import patch

import httpx
import pytest

import api_client
from api_client import ApiClient


@pytest.fixture
def fresh_tls(monkeypatch):
    """No context loaded yet, and a counter of real loads."""
    monkeypatch.setattr(api_client, "_tls", None)
    loads = []
    real = httpx.create_ssl_context

    def counted(*args, **kwargs):
        loads.append(threading.current_thread())
        return real(*args, **kwargs)

    monkeypatch.setattr(api_client.httpx, "create_ssl_context", counted)
    return loads


def test_making_a_client_loads_no_certificates(fresh_tls):
    ApiClient(base_url="http://test.invalid")
    assert fresh_tls == []


def test_two_clients_share_one_context(fresh_tls):
    first = ApiClient(base_url="http://a.invalid")._client
    second = ApiClient(base_url="http://b.invalid")._client
    assert len(fresh_tls) == 1
    assert first._transport._pool._ssl_context is second._transport._pool._ssl_context


def test_two_threads_asking_at_once_load_it_once(fresh_tls):
    start = threading.Barrier(8)
    contexts = []

    def ask():
        start.wait()
        contexts.append(api_client._tls_context())

    threads = [threading.Thread(target=ask) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(fresh_tls) == 1
    assert len({id(c) for c in contexts}) == 1


def test_a_failure_is_raised_and_the_next_call_loads_again(monkeypatch):
    monkeypatch.setattr(api_client, "_tls", None)
    with patch.object(api_client.httpx, "create_ssl_context", side_effect=ssl.SSLError("bad bundle")):
        with pytest.raises(ssl.SSLError):
            api_client._tls_context()
        with pytest.raises(ssl.SSLError):
            ApiClient(base_url="http://test.invalid").stats()  # the first request raises it
    assert isinstance(api_client._tls_context(), ssl.SSLContext)


def test_warm_tls_logs_a_failure_instead_of_raising(monkeypatch, caplog):
    monkeypatch.setattr(api_client, "_tls", None)
    with patch.object(api_client.httpx, "create_ssl_context", side_effect=OSError("no bundle")):
        api_client.warm_tls()
    assert "loading the trusted certificates failed" in caplog.text
    assert api_client._tls is None


def test_warm_tls_loads_the_context(fresh_tls):
    api_client.warm_tls()
    assert len(fresh_tls) == 1
    assert ApiClient(base_url="http://test.invalid")._client is not None
    assert len(fresh_tls) == 1


def test_certificate_checking_is_on():
    context = api_client._tls_context()
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname is True


def test_set_base_url_drops_the_built_client_and_the_next_call_uses_the_new_address(fresh_tls):
    api = ApiClient(base_url="http://old.invalid")
    old = api._client
    api.set_base_url("http://new.invalid")
    assert old.is_closed
    assert api._pool is None  # nothing built until the next request
    assert str(api._client.base_url) == "http://new.invalid"
    assert len(fresh_tls) == 1  # the new client reused the context


def test_set_base_url_before_any_request_closes_nothing():
    api = ApiClient(base_url="http://old.invalid")
    api.set_base_url("http://new.invalid")
    assert api._pool is None
