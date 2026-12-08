#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 18:46:41.097725
Revised: 2026/12/08 18:50:17.310358

Every built copy may be pointed at an https server only; a source checkout
may use plain http for a backend on the computer or the local network. The
launcher's release guard covers the store and phone builds.
"""

import pytest

from release_channels import RELEASE_CHANNELS, server_address_allowed


@pytest.mark.parametrize("channel", [*RELEASE_CHANNELS, "windows", "linux", "macos", "web"])
def test_every_built_copy_takes_https_only(channel):
    assert server_address_allowed("https://api.example.org", channel)
    assert server_address_allowed("  HTTPS://api.example.org ", channel)
    assert not server_address_allowed("http://192.168.0.50:8000", channel)
    assert not server_address_allowed("api.example.org", channel)


def test_a_source_checkout_may_use_a_local_http_backend():
    assert server_address_allowed("http://192.168.0.50:8000", "source")


def test_the_launcher_guards_the_same_channels():
    from renar_frontend import launcher

    assert launcher._RELEASE_TARGETS == RELEASE_CHANNELS
