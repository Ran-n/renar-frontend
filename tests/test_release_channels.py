#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 18:46:41.097725
Revised: 2026/12/08 18:46:41.097725

Release builds (apk, aab) talk https only; other builds may use plain http for
a backend on the computer or the local network. The launcher's release guard
uses the same channel list.
"""

import pytest

from release_channels import RELEASE_CHANNELS, server_address_allowed


@pytest.mark.parametrize("channel", RELEASE_CHANNELS)
def test_release_builds_take_https_only(channel):
    assert server_address_allowed("https://api.example.org", channel)
    assert server_address_allowed("  HTTPS://api.example.org ", channel)
    assert not server_address_allowed("http://192.168.0.50:8000", channel)
    assert not server_address_allowed("api.example.org", channel)


@pytest.mark.parametrize("channel", ["source", "windows", "linux", "macos"])
def test_other_builds_may_use_a_local_http_backend(channel):
    assert server_address_allowed("http://192.168.0.50:8000", channel)


def test_the_launcher_guards_the_same_channels():
    from renar_frontend import launcher

    assert launcher._RELEASE_TARGETS == RELEASE_CHANNELS
