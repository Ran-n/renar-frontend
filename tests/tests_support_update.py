#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 20:40:00.000000
Revised: 2026/12/08 20:55:30.108915

Shared fakes for the in-app updater tests: a signed APK release, a fake
backend API, a clock that the test sets, and a controller wired to a mock HTTP
transport.
"""

import hashlib
import threading

import httpx
from tests_support_signing import signature_fields

from renar_frontend.app_update import DownloadResult, Transport, UpdateController, UpdateTarget

APK = b"PK\x03\x04" + b"renar-update-" * 4000


def release(size=None, version="0.23.0"):
    return {
        "id": 7,
        "platform": "android-arm64-v8a",
        "version": version,
        "size_bytes": len(APK) if size is None else size,
        "sha256": hashlib.sha256(APK).hexdigest(),
        "download_url": "/app-releases/7/download",
        **signature_fields(APK, version, "arm64-v8a"),
    }


class FakeApi:
    def __init__(self, result=None, base="https://backend"):
        self.result = result
        self.base = base
        self.calls = 0

    def latest_app_release(self, platform):
        self.calls += 1
        return self.result

    def app_release_download_url(self, rel):
        return f"{self.base}{rel['download_url']}"


class FakeClock:
    def __init__(self, now=0.0):
        self.now = now

    def __call__(self):
        return self.now


def make(tmp_path, api, *, handler=None, clock=None):
    transport = httpx.MockTransport(handler or (lambda request: httpx.Response(200, content=APK)))
    return UpdateController(
        api,
        UpdateTarget(tmp_path, "0.22.0", "arm64-v8a"),
        Transport(
            client_factory=lambda: httpx.Client(transport=transport),
            clock=clock or FakeClock(),
        ),
    )


def run_download(ctl) -> DownloadResult:
    done = threading.Event()
    box = {}

    def on_done(result):
        box["result"] = result
        done.set()

    assert ctl.start_download(on_done=on_done)
    assert done.wait(10)
    return box["result"]
