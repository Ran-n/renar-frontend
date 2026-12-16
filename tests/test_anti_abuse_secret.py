#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 22:30:00.000000
Revised: 2026/12/14 18:21:16.055525

The anti-abuse secret (X-Internal-Secret) goes over https, or over plain http only
to a loopback address; in a source checkout also to a private-network or
link-local address (a backend on the LAN). A built copy never sends it over plain
http to the LAN. Any other backend address is refused at the call: the error is
raised and logged at ERROR without the address or the secret, and no request is
sent.
"""

import logging
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import anti_abuse
from anti_abuse import AbuseGuardMiddleware, InsecureBackendError

MARKER = "marker-value-0042"


@pytest.fixture
def secret(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", MARKER)


def _backend(monkeypatch, url: str) -> None:
    monkeypatch.setattr(anti_abuse, "BACKEND_URL", url)


@pytest.mark.parametrize(
    "url",
    [
        "https://api.renar.app",
        "https://api.renar.app:8443/base",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "HTTP://LOCALHOST:8000",
        "http://[::1]:8000",
        # local-network literals; the documentation ranges stand in for RFC 1918 and ULA, which the leak scan refuses
        "http://192.0.2.10:8000",
        "http://198.51.100.7",
        "http://203.0.113.9:8000",
        "http://[2001:db8::1]:8000",
    ],
)
def test_the_secret_may_go_to_https_loopback_or_a_local_network(monkeypatch, secret, url):
    _backend(monkeypatch, url)
    assert anti_abuse._secret_headers() == {"X-Internal-Secret": MARKER}


def test_the_plain_http_local_use_is_warned_once(monkeypatch, secret, caplog):
    monkeypatch.setattr(anti_abuse, "_PLAIN_HTTP_WARNED", False)
    _backend(monkeypatch, "http://192.0.2.10:8000")
    with caplog.at_level(logging.WARNING, logger="anti_abuse"):
        anti_abuse._secret_headers()
        anti_abuse._secret_headers()
    assert caplog.text.count("sent over plain http to a backend on this computer or the local network") == 1


def _channel(monkeypatch, channel: str) -> None:
    monkeypatch.setattr(anti_abuse, "build_channel", lambda: channel)


@pytest.mark.parametrize("url", ["https://api.renar.app", "https://api.renar.app:8443/base"])
def test_a_built_copy_sends_the_secret_over_https(monkeypatch, secret, url):
    _channel(monkeypatch, "apk")
    _backend(monkeypatch, url)
    assert anti_abuse._secret_headers() == {"X-Internal-Secret": MARKER}


@pytest.mark.parametrize("url", ["http://127.0.0.1:8000", "http://[::1]:8000", "http://localhost:8000"])
def test_a_built_copy_refuses_the_secret_over_plain_http_even_to_loopback(monkeypatch, secret, url, caplog):
    _channel(monkeypatch, "apk")
    _backend(monkeypatch, url)
    with caplog.at_level(logging.ERROR, logger="anti_abuse"), pytest.raises(InsecureBackendError):
        anti_abuse._secret_headers()
    assert "RENAR_INTERNAL_SECRET not sent" in caplog.text
    assert MARKER not in caplog.text


@pytest.mark.parametrize("url", ["http://192.0.2.10:8000", "http://198.51.100.7", "http://[2001:db8::1]:8000"])
def test_a_built_copy_never_sends_the_secret_over_plain_http_to_the_lan(monkeypatch, secret, url, caplog):
    _channel(monkeypatch, "apk")
    _backend(monkeypatch, url)
    with caplog.at_level(logging.ERROR, logger="anti_abuse"), pytest.raises(InsecureBackendError):
        anti_abuse._secret_headers()
    assert MARKER not in caplog.text


@pytest.mark.parametrize("url", ["http://192.0.2.10:8000", "http://203.0.113.9:8000", "http://[2001:db8::1]:8000"])
def test_a_source_checkout_may_send_the_secret_over_plain_http_to_the_lan(monkeypatch, secret, url):
    _channel(monkeypatch, "source")
    _backend(monkeypatch, url)
    assert anti_abuse._secret_headers() == {"X-Internal-Secret": MARKER}


@pytest.mark.parametrize(
    "url",
    [
        "http://api.renar.app",
        "http://8.8.8.8:8000",
        "http://[2606:4700::1]:8000",
        "http://localhost.evil.example",
        "http://127.0.0.1.evil.example",
        "ftp://api.renar.app",
        "api.renar.app",
        "",
    ],
)
def test_the_secret_is_refused_for_any_other_address(monkeypatch, secret, url, caplog):
    _backend(monkeypatch, url)
    with caplog.at_level(logging.ERROR, logger="anti_abuse"), pytest.raises(InsecureBackendError):
        anti_abuse._secret_headers()
    assert "RENAR_INTERNAL_SECRET not sent" in caplog.text
    assert MARKER not in caplog.text


def test_a_permaban_report_sends_nothing_to_a_plain_http_backend_and_keeps_the_ban(monkeypatch, secret, caplog):
    _backend(monkeypatch, "http://api.renar.app")
    with caplog.at_level(logging.ERROR, logger="anti_abuse"), patch.object(anti_abuse, "_backend_request") as post:
        anti_abuse._report_permaban("203.0.113.7", "test")
    post.assert_not_called()
    assert "RENAR_INTERNAL_SECRET not sent" in caplog.text


def test_a_strike_report_to_a_plain_http_backend_falls_back_to_a_local_ban(monkeypatch, secret, caplog):
    _backend(monkeypatch, "http://api.renar.app")
    with caplog.at_level(logging.ERROR, logger="anti_abuse"), patch.object(anti_abuse, "_backend_request") as post:
        assert anti_abuse._report_strike("203.0.113.7", "test") is None
    post.assert_not_called()
    assert "RENAR_INTERNAL_SECRET not sent" in caplog.text


def test_the_startup_preload_sends_nothing_to_a_plain_http_backend(monkeypatch, secret, caplog):
    _backend(monkeypatch, "http://api.renar.app")
    with caplog.at_level(logging.ERROR, logger="anti_abuse"), patch.object(anti_abuse, "_backend_request") as get:
        assert anti_abuse.load_shared_state() == (set(), {})
    get.assert_not_called()
    assert "RENAR_INTERNAL_SECRET not sent" in caplog.text


def test_a_guard_with_a_plain_http_backend_still_serves_and_keeps_its_bans_local(monkeypatch, secret):
    _backend(monkeypatch, "http://api.renar.app")
    monkeypatch.setattr(anti_abuse, "ENABLED", True)
    app = FastAPI()
    app.add_middleware(AbuseGuardMiddleware)

    @app.get("/")
    def home():
        return {"ok": True}

    with patch.object(anti_abuse, "_backend_request") as backend, TestClient(app) as client:
        assert client.get("/").status_code == 200
    backend.assert_not_called()


def test_a_permaban_report_to_https_carries_the_secret(monkeypatch, secret):
    _backend(monkeypatch, "https://api.renar.app")
    response = MagicMock()
    with patch.object(anti_abuse, "_backend_request", return_value=response) as post:
        anti_abuse._report_permaban("203.0.113.7", "test")
    assert post.call_args.kwargs["headers"] == {"X-Internal-Secret": MARKER}
    response.raise_for_status.assert_called_once()


def test_the_secret_is_not_sent_when_none_is_configured(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "")
    _backend(monkeypatch, "http://api.renar.app")
    with patch.object(anti_abuse, "_backend_request") as post:
        anti_abuse._report_permaban("203.0.113.7", "test")
    post.assert_not_called()
