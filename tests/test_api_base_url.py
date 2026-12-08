#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 20:00:00.000000
Revised: 2026/12/08 20:40:44.006197

The backend address a copy starts with: a built copy refuses a plain-http
address baked in by the build (configured_base_url) and one passed through
RENAR_API_URL (startup_base_url); a source checkout keeps either.
"""

import logging
import sys
import types

import pytest

import api_client


@pytest.fixture(autouse=True)
def fresh_cache():
    api_client.configured_base_url.cache_clear()
    yield
    api_client.configured_base_url.cache_clear()


def _stamp(monkeypatch, *, url: str, channel: str) -> None:
    api_stamp = types.ModuleType("_api_url")
    api_stamp.api_url = url
    channel_stamp = types.ModuleType("_build_channel")
    channel_stamp.channel = channel
    channel_stamp.build = "abc1234"
    monkeypatch.setitem(sys.modules, "_api_url", api_stamp)
    monkeypatch.setitem(sys.modules, "_build_channel", channel_stamp)


def _no_stamps(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "_api_url", None)
    monkeypatch.setitem(sys.modules, "_build_channel", None)


class TestConfiguredBaseUrl:
    def test_a_source_checkout_without_a_stamp_uses_the_local_default(self, monkeypatch):
        _no_stamps(monkeypatch)
        assert api_client.configured_base_url() == api_client.DEFAULT_BASE_URL

    @pytest.mark.parametrize("channel", ["apk", "aab", "windows", "linux", "macos", "web", "unknown"])
    def test_a_built_copy_with_an_https_address_keeps_it(self, monkeypatch, channel):
        _stamp(monkeypatch, url="https://api.renar.app", channel=channel)
        assert api_client.configured_base_url() == "https://api.renar.app"

    @pytest.mark.parametrize("channel", ["apk", "windows", "linux", "macos", "web", "unknown"])
    def test_a_built_copy_with_a_plain_http_address_is_refused(self, monkeypatch, caplog, channel):
        _stamp(monkeypatch, url="http://127.0.0.1:8000", channel=channel)
        with caplog.at_level(logging.ERROR, logger="api_client"), pytest.raises(RuntimeError, match="plain-http"):
            api_client.configured_base_url()
        assert f"a {channel} build talks https only" in caplog.text

    def test_a_source_checkout_with_a_stamped_http_address_keeps_it(self, monkeypatch):
        _stamp(monkeypatch, url="http://192.168.0.50:8000", channel="source")
        assert api_client.configured_base_url() == "http://192.168.0.50:8000"


class TestStartupBaseUrl:
    def test_no_environment_value_uses_the_baked_address(self, monkeypatch):
        _stamp(monkeypatch, url="https://api.renar.app", channel="windows")
        assert api_client.startup_base_url(None) == "https://api.renar.app"

    def test_an_empty_environment_value_is_no_value(self, monkeypatch):
        _stamp(monkeypatch, url="https://api.renar.app", channel="windows")
        assert api_client.startup_base_url("") == "https://api.renar.app"

    def test_a_built_copy_takes_an_https_environment_value(self, monkeypatch):
        _stamp(monkeypatch, url="https://api.renar.app", channel="windows")
        assert api_client.startup_base_url("https://staging.renar.app") == "https://staging.renar.app"

    def test_a_built_copy_refuses_a_plain_http_environment_value(self, monkeypatch, caplog):
        _stamp(monkeypatch, url="https://api.renar.app", channel="windows")
        with caplog.at_level(logging.ERROR, logger="api_client"):
            assert api_client.startup_base_url("http://evil.example.com") == "https://api.renar.app"
        assert "ignored RENAR_API_URL: a windows build talks https only" in caplog.text

    def test_a_source_checkout_takes_a_plain_http_environment_value(self, monkeypatch):
        _stamp(monkeypatch, url="https://api.renar.app", channel="source")
        assert api_client.startup_base_url("http://127.0.0.1:8000") == "http://127.0.0.1:8000"

    def test_a_refused_environment_value_with_a_broken_stamp_fails_loudly(self, monkeypatch):
        _stamp(monkeypatch, url="http://127.0.0.1:8000", channel="apk")
        with pytest.raises(RuntimeError, match="plain-http"):
            api_client.startup_base_url("http://evil.example.com")
