#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 18:45:26.432754
Revised: 2026/12/08 18:50:17.176159

What a build may talk to. Every built copy (the APK, the Play bundle, the
Windows, Linux and macOS downloads, the web build) takes an https:// server
address only: the hidden server field refuses another, and an address saved
by an older version is ignored, so a password never travels in the clear.
Only a source checkout ("source", never built) keeps plain http, for a
backend on the computer or the local network.

RELEASE_CHANNELS are the store and phone builds, which launcher.py also
refuses to build against a plain-http backend; desktop builds may still be
made against one for local testing, and keep its baked-in address.
"""

RELEASE_CHANNELS = ("apk", "aab")


SOURCE_CHANNEL = "source"


def server_address_allowed(url: str, channel: str) -> bool:
    """Whether a build of `channel` may be pointed (field or saved address) at `url`."""
    return channel == SOURCE_CHANNEL or url.strip().lower().startswith("https://")
