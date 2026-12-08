#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 18:45:26.432754
Revised: 2026/12/08 20:40:43.882707

What a build may talk to. Every built copy (the APK, the Play bundle, the
Windows, Linux and macOS downloads, the iOS builds, the web build) takes an
https:// server address only: the baked-in address and the RENAR_API_URL
variable are refused unless https, the hidden server field refuses another,
and an address saved by an older version is ignored, so a password never
travels in the clear. launcher.py refuses to build any target against a
plain-http backend. Only a source checkout ("source", never built) keeps
plain http, for a backend on the computer or the local network.
"""

SOURCE_CHANNEL = "source"


def server_address_allowed(url: str, channel: str) -> bool:
    """Whether a build of `channel` may be pointed (baked-in, environment, field or saved address) at `url`."""
    return channel == SOURCE_CHANNEL or url.strip().lower().startswith("https://")
