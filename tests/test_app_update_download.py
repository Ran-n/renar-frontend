#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 23:57:00.000000
Revised: 2026/12/08 20:57:27.247075

app_update_download.py and the cancel path of UpdateController: a download
stops at its next chunk when the app closes, its thread ends, and its unfinished
file is deleted; the write stops once the announced size is passed.
"""

import hashlib
import io
import threading
import time
from unittest.mock import MagicMock

import httpx
import pytest
from app_update_download import DownloadCancelled, Downloader, DownloadSetup, _Run
from tests_support_signing import signature_fields

import app_update
from app_update import DownloadResult, State, Transport, UpdateController, UpdateTarget

pytestmark = pytest.mark.usefixtures("trust_test_key")

APK = b"PK\x03\x04" + b"renar" * 5000


def release(data=APK, version="0.23.0"):
    return {
        "id": 7,
        "platform": "android-arm64-v8a",
        "version": version,
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "download_url": "/app-releases/7/download",
        **signature_fields(data, version, "arm64-v8a"),
    }


class _FakeApi:
    def app_release_download_url(self, rel):
        return f"https://backend{rel['download_url']}"


class _Body(httpx.SyncByteStream):
    """A body that sends `first`, then waits for `gate` before sending the rest."""

    def __init__(self, first: bytes, gate: threading.Event, rest: bytes):
        self._first, self._gate, self._rest = first, gate, rest

    def __iter__(self):
        yield self._first
        self._gate.wait(5)
        yield self._rest


def _controller(tmp_path, handler) -> UpdateController:
    transport = httpx.MockTransport(handler)
    return UpdateController(
        _FakeApi(),
        UpdateTarget(tmp_path, "0.22.0", "arm64-v8a"),
        Transport(client_factory=lambda: httpx.Client(transport=transport), clock=lambda: 0.0),
    )


def _ready_to_download(ctl: UpdateController, rel: dict) -> None:
    ctl._release = rel
    ctl._state = State.AVAILABLE


def _part_file(tmp_path, rel: dict):
    final = tmp_path / "updates" / f"renar-{rel['version']}-arm64-v8a.apk"
    return final.with_name(final.name + ".part")


def test_the_write_stops_once_the_announced_size_is_passed():
    response = MagicMock()
    response.iter_bytes.return_value = iter([b"abc", b"defgh", b"ij"])
    out = io.BytesIO()
    on_percent = MagicMock()
    run = _Run(5, threading.Event(), on_percent)
    Downloader(_FakeApi(), DownloadSetup(MagicMock(), "arm64-v8a"))._write_chunks(response, out, 0, run)
    assert out.getvalue() == b"abcdefgh"  # the chunk that passes the size is written, then the loop stops
    on_percent.assert_called_once_with(60)


def test_a_cancel_set_before_a_chunk_writes_nothing_more():
    response = MagicMock()
    response.iter_bytes.return_value = iter([b"abc"])
    cancel = threading.Event()
    cancel.set()
    out = io.BytesIO()
    with pytest.raises(DownloadCancelled):
        Downloader(_FakeApi(), DownloadSetup(MagicMock(), "arm64-v8a"))._write_chunks(
            response, out, 0, _Run(9, cancel, MagicMock())
        )
    assert out.getvalue() == b""


def test_cancel_during_a_download_stops_the_thread_and_keeps_the_part_for_resuming(tmp_path, monkeypatch):
    monkeypatch.setattr(app_update, "_CANCEL_WAIT_S", 0.05)
    rel = release()
    gate = threading.Event()

    def handler(request):
        return httpx.Response(200, stream=_Body(APK[:100], gate, APK[100:]))

    ctl = _controller(tmp_path, handler)
    _ready_to_download(ctl, rel)
    done = threading.Event()
    results = []
    assert ctl.start_download(on_done=lambda result: (results.append(result), done.set()))
    part = _part_file(tmp_path, rel)
    deadline = time.monotonic() + 5
    while not part.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert part.exists(), "the download writes its first bytes before the cancel"

    ctl.cancel()  # the thread is still waiting on the gate, so the wait runs out and cancel() returns
    assert ctl.snapshot().state is State.DOWNLOADING
    gate.set()  # the stream resumes and sees the cancel at its next chunk
    assert done.wait(5)
    assert results == [DownloadResult.CANCELLED]
    # the bytes so far stay (how many depends on where the cancel landed), so the next Update asks only for the rest
    assert part.exists()
    assert APK.startswith(part.read_bytes())
    assert ctl.snapshot().state is State.AVAILABLE
    assert ctl.snapshot().apk_path is None


def test_cancel_with_no_download_running_leaves_the_earlier_partial_file(tmp_path):
    rel = release()
    ctl = _controller(tmp_path, lambda request: httpx.Response(200, content=APK))
    _ready_to_download(ctl, rel)
    part = _part_file(tmp_path, rel)
    part.parent.mkdir(parents=True, exist_ok=True)
    part.write_bytes(b"left by an earlier run")

    ctl.cancel()

    assert part.read_bytes() == b"left by an earlier run", "an earlier run's partial file is kept for resuming"


def test_a_download_started_after_a_cancel_runs_to_the_end(tmp_path, monkeypatch):  # noqa: PLR0915 until BACKLOG B63 splits it
    monkeypatch.setattr(app_update, "_CANCEL_WAIT_S", 0.05)
    rel = release()
    gate = threading.Event()
    first = [True]

    def handler(request):
        if first[0]:
            first[0] = False
            return httpx.Response(200, stream=_Body(APK[:100], gate, APK[100:]))
        return httpx.Response(200, content=APK)

    ctl = _controller(tmp_path, handler)
    _ready_to_download(ctl, rel)
    done = threading.Event()
    results = []
    assert ctl.start_download(on_done=lambda result: (results.append(result), done.set()))
    part = _part_file(tmp_path, rel)
    deadline = time.monotonic() + 5
    while not part.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    ctl.cancel()
    gate.set()
    assert done.wait(5)
    assert results == [DownloadResult.CANCELLED]
    assert part.exists(), "kept for resuming"

    done2 = threading.Event()
    results2 = []
    assert ctl.start_download(on_done=lambda result: (results2.append(result), done2.set()))
    assert done2.wait(5)
    assert results2 == [DownloadResult.OK]
    assert ctl.snapshot().apk_path.read_bytes() == APK
