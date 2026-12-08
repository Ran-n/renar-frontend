#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 18:45:26.432754
Revised: 2026/12/08 18:45:26.432754

The builds people install from a store or a release page, and what that means
for the backend address: they talk to it over https only. launcher.py refuses
to build one against a plain-http backend, and the app refuses to be pointed
at one (the hidden server field, and an address saved by an older version).
Source checkouts and other builds keep plain http for a backend on the
computer or the local network.
"""

RELEASE_CHANNELS = ("apk", "aab")


def server_address_allowed(url: str, channel: str) -> bool:
    """Whether a build of `channel` may send its traffic (sign-in included) to `url`."""
    return channel not in RELEASE_CHANNELS or url.strip().lower().startswith("https://")
