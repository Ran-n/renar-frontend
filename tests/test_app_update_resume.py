#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/12/08 20:57:27.289531

The APK download survives a dropped connection: it asks for the bytes it lacks
(HTTP Range) and carries on from the file on disk, a server that ignores Range
makes it start over, and after the last attempt it gives up cleanly. Listeners
also hear the states in the order they were taken.
"""

import threading

import app_update_download
import httpx
import pytest
from tests_support_signing import signature_fields

from renar_frontend.app_update import DownloadResult, State, Transport, UpdateController, UpdateTarget, apk_filename

APK = b"PK\x03\x04" + b"renar-update-" * 4000

# every release here is signed with the test key, which the tests trust
pytestmark = pytest.mark.usefixtures("trust_test_key")


def release(data=APK, version="0.23.0"):
    import hashlib

    return {
        "id": 7,
        "platform": "android-arm64-v8a",
        "version": version,
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "download_url": "/app-releases/7/download",
        **signature_fields(data, version, "arm64-v8a"),
    }


class FakeApi:
    def app_release_download_url(self, rel):
        return f"https://backend{rel['download_url']}"


def make(tmp_path, handler, clock=lambda: 0.0):
    transport = httpx.MockTransport(handler)
    return UpdateController(
        FakeApi(),
        UpdateTarget(tmp_path, "0.22.0", "arm64-v8a"),
        Transport(client_factory=lambda: httpx.Client(transport=transport), clock=clock),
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


def _part_path(ctl, rel) -> object:
    final = ctl._dir / apk_filename(rel["version"], ctl._abi)
    return final.with_name(final.name + ".part"), final


@pytest.fixture(autouse=True)
def no_pause(monkeypatch):
    monkeypatch.setattr(app_update_download, "_RETRY_PAUSE_S", 0.0)


def test_an_interrupted_download_asks_only_for_the_missing_bytes(tmp_path):
    ranges = []
    half = len(APK) // 2

    def handler(request):
        ranges.append(request.headers.get("Range"))
        return httpx.Response(206, content=APK[half:])

    ctl = make(tmp_path, handler)
    rel = release()
    ctl._api = FakeApi()
    part, final = _part_path(ctl, rel)
    part.parent.mkdir(parents=True, exist_ok=True)
    part.write_bytes(APK[:half])
    ctl._release = rel
    ctl._state = State.AVAILABLE

    assert run_download(ctl) is DownloadResult.OK
    assert ranges == [f"bytes={half}-"]
    assert final.read_bytes() == APK


def test_a_server_that_ignores_the_range_makes_the_download_start_over(tmp_path):
    half = len(APK) // 2

    ctl = make(tmp_path, lambda request: httpx.Response(200, content=APK))
    rel = release()
    part, final = _part_path(ctl, rel)
    part.parent.mkdir(parents=True, exist_ok=True)
    part.write_bytes(APK[:half])
    ctl._release = rel
    ctl._state = State.AVAILABLE

    assert run_download(ctl) is DownloadResult.OK
    assert final.read_bytes() == APK


def test_a_dropped_connection_is_retried_and_the_download_finishes(tmp_path):
    attempts = []

    def handler(request):
        attempts.append(request)
        if len(attempts) == 1:
            raise httpx.ReadError("connection reset")
        return httpx.Response(200, content=APK)

    ctl = make(tmp_path, handler)
    rel = release()
    ctl._release = rel
    ctl._state = State.AVAILABLE

    assert run_download(ctl) is DownloadResult.OK
    assert len(attempts) == 2


def test_the_download_gives_up_after_its_last_attempt(tmp_path):
    attempts = []

    def handler(request):
        attempts.append(request)
        raise httpx.ReadError("connection reset")

    ctl = make(tmp_path, handler)
    rel = release()
    ctl._release = rel
    ctl._state = State.AVAILABLE

    assert run_download(ctl) is DownloadResult.FAILED
    assert len(attempts) == app_update_download._DOWNLOAD_ATTEMPTS
    assert ctl.snapshot().state is State.AVAILABLE


def test_listeners_hear_snapshots_in_the_order_they_were_taken(tmp_path):
    ctl = make(tmp_path, lambda request: httpx.Response(200, content=APK))
    heard = []
    ctl.subscribe(lambda snapshot: heard.append(snapshot.percent))
    ctl._release = release()
    ctl._state = State.AVAILABLE
    run_download(ctl)
    assert heard == sorted(heard)
    assert heard[-1] == 100
