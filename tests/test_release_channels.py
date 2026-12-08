#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 18:46:41.097725
Revised: 2026/12/08 20:40:43.926887

Every built copy may be pointed at an https server only; a source checkout
may use plain http for a backend on the computer or the local network. The
launcher refuses to build any target against plain http.
"""

import pytest

from release_channels import server_address_allowed

BUILT_CHANNELS = ["apk", "aab", "ipa", "ios-simulator", "web", "windows", "macos", "linux", "unknown"]


@pytest.mark.parametrize("channel", BUILT_CHANNELS)
def test_every_built_copy_takes_https_only(channel):
    assert server_address_allowed("https://api.example.org", channel)
    assert server_address_allowed("  HTTPS://api.example.org ", channel)
    assert not server_address_allowed("http://192.168.0.50:8000", channel)
    assert not server_address_allowed("api.example.org", channel)


def test_a_source_checkout_may_use_a_local_http_backend():
    assert server_address_allowed("http://192.168.0.50:8000", "source")
