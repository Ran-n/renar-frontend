#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/09 21:52:55.033984
Revised: 2026/11/09 23:36:49.477407

app_update.py: ABI mapping, version comparison, the check/download/verify/
cleanup controller and the native installer's answer mapping.
"""

import hashlib
import threading

import httpx
import pytest

from renar_frontend import app_update
from renar_frontend.api_client import ApiError
from renar_frontend.app_update import DownloadResult, InstallOutcome, State, UpdateController

APK = b"PK\x03\x04" + b"renar" * 5000


def release(version="0.23.0", data=APK, **overrides):
    rel = {
        "id": 7,
        "platform": "android-arm64-v8a",
        "version": version,
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "download_url": "/app-releases/7/download",
    }
    rel.update(overrides)
    return rel


class FakeApi:
    def __init__(self, result=None, error: Exception | None = None):
        self.result, self.error, self.calls = result, error, 0

    def latest_app_release(self, platform):
        self.calls += 1
        assert platform == "android-arm64-v8a"
        if self.error:
            raise self.error
        return self.result

    def app_release_download_url(self, rel):
        return f"http://backend{rel['download_url']}"


def make(tmp_path, api, body=APK, status=200, clock=None, handler=None):
    def default_handler(request):
        return httpx.Response(status, content=body)

    transport = httpx.MockTransport(handler or default_handler)
    return UpdateController(
        api,
        tmp_path,
        "0.22.0",
        "arm64-v8a",
        client_factory=lambda: httpx.Client(transport=transport),
        clock=clock or (lambda: 0.0),
    )


def download_sync(ctl) -> DownloadResult:
    done = threading.Event()
    box = {}

    def on_done(result):
        box["result"] = result
        done.set()

    assert ctl.start_download(on_done=on_done)
    assert done.wait(10)
    return box["result"]


@pytest.mark.parametrize(
    ("machine", "abi"),
    [
        ("aarch64", "arm64-v8a"),
        ("armv7l", "armeabi-v7a"),
        ("armv8l", "armeabi-v7a"),
        ("x86_64", "x86_64"),
        ("mips", None),
    ],
)
def test_abi_for_machine(machine, abi):
    assert app_update.abi_for_machine(machine) == abi


@pytest.mark.parametrize(
    ("candidate", "current", "newer"),
    [("0.10.0", "0.9.9", True), ("0.22.0", "0.22.0", False), ("0.21.9", "0.22.0", False), ("1.0.0", "unknown", False)],
)
def test_is_newer(candidate, current, newer):
    assert app_update.is_newer(candidate, current) is newer


@pytest.mark.parametrize(
    ("android", "channel", "supported"),
    [(True, "apk", True), (True, "aab", False), (True, "source", False), (False, "apk", False)],
)
def test_update_supported_only_for_sideloaded_android(android, channel, supported):
    assert app_update.update_supported(android, channel) is supported


def test_init_controller_skips_unknown_abi(tmp_path, caplog):
    assert app_update.init_controller(FakeApi(), tmp_path, "0.22.0", machine="mips") is None
    assert app_update.controller() is None
    assert "in-app updates disabled" in caplog.text


def test_check_newer_release_is_available(tmp_path):
    ctl = make(tmp_path, FakeApi(release()))
    assert ctl.check()["version"] == "0.23.0"
    assert ctl.snapshot().state is State.AVAILABLE


@pytest.mark.parametrize("version", ["0.22.0", "0.21.0"])
def test_check_same_or_older_is_idle(tmp_path, version):
    ctl = make(tmp_path, FakeApi(release(version)))
    assert ctl.check() is None
    assert ctl.snapshot().state is State.IDLE


def test_check_404_is_idle(tmp_path):
    ctl = make(tmp_path, FakeApi(None))
    assert ctl.check() is None
    assert ctl.snapshot().state is State.IDLE


def test_check_failure_is_logged_not_raised(tmp_path, caplog):
    ctl = make(tmp_path, FakeApi(error=ApiError(503, "down")))
    assert ctl.check() is None
    assert "status 503" in caplog.text


def test_check_is_cached_for_ten_minutes(tmp_path):
    now = {"t": 0.0}
    api = FakeApi(release())
    ctl = make(tmp_path, api, clock=lambda: now["t"])
    ctl.check()
    now["t"] = 599
    ctl.check()
    assert api.calls == 1
    now["t"] = 601
    ctl.check()
    assert api.calls == 2
    ctl.check(force=True)
    assert api.calls == 3


def test_download_happy_path_writes_file_and_reports_progress(tmp_path):
    ctl = make(tmp_path, FakeApi(release()))
    ctl.check()
    seen = []
    ctl.subscribe(lambda snap: seen.append((snap.state, snap.percent)))
    assert download_sync(ctl) is DownloadResult.OK
    snap = ctl.snapshot()
    assert snap.state is State.READY
    assert snap.apk_path == tmp_path / "updates" / "renar-0.23.0-arm64-v8a.apk"
    assert snap.apk_path.read_bytes() == APK
    assert not list((tmp_path / "updates").glob("*.part"))
    assert seen[0] == (State.DOWNLOADING, 0)
    assert any(state is State.DOWNLOADING and percent > 0 for state, percent in seen)
    assert seen[-1] == (State.READY, 100)


def test_sha256_mismatch_deletes_file_and_reports_damaged(tmp_path):
    ctl = make(tmp_path, FakeApi(release(sha256="0" * 64)))
    ctl.check()
    assert download_sync(ctl) is DownloadResult.DAMAGED
    assert ctl.snapshot().state is State.AVAILABLE
    assert list((tmp_path / "updates").iterdir()) == []


def test_size_mismatch_reports_damaged(tmp_path):
    ctl = make(tmp_path, FakeApi(release()), body=APK[:-10])
    ctl.check()
    assert download_sync(ctl) is DownloadResult.DAMAGED
    assert list((tmp_path / "updates").iterdir()) == []


def test_network_error_deletes_part_and_reports_failed(tmp_path, caplog):
    def handler(request):
        raise httpx.ReadError("connection reset")

    ctl = make(tmp_path, FakeApi(release()), handler=handler)
    ctl.check()
    assert download_sync(ctl) is DownloadResult.FAILED
    assert ctl.snapshot().state is State.AVAILABLE
    assert list((tmp_path / "updates").iterdir()) == []
    assert "downloading update 0.23.0" in caplog.text


def test_http_error_reports_failed(tmp_path):
    ctl = make(tmp_path, FakeApi(release()), status=500)
    ctl.check()
    assert download_sync(ctl) is DownloadResult.FAILED


def test_second_start_during_download_is_noop(tmp_path):
    gate = threading.Event()

    def handler(request):
        gate.wait(5)
        return httpx.Response(200, content=APK)

    ctl = make(tmp_path, FakeApi(release()), handler=handler)
    ctl.check()
    finished = threading.Event()
    assert ctl.start_download(on_done=lambda r: finished.set())
    assert ctl.start_download() is False
    gate.set()
    assert finished.wait(10)


def test_start_without_available_update_is_noop(tmp_path):
    ctl = make(tmp_path, FakeApi(None))
    ctl.check()
    assert ctl.start_download() is False


def test_verified_download_from_earlier_run_is_ready(tmp_path):
    updates = tmp_path / "updates"
    updates.mkdir()
    (updates / "renar-0.23.0-arm64-v8a.apk").write_bytes(APK)
    ctl = make(tmp_path, FakeApi(release()))
    ctl.check()
    assert ctl.snapshot().state is State.READY


def test_cleanup_keeps_only_the_current_latest_apk(tmp_path):
    updates = tmp_path / "updates"
    updates.mkdir()
    for name in ("renar-0.21.0-arm64-v8a.apk", "renar-0.23.0-arm64-v8a.apk", "renar-0.23.0-arm64-v8a.apk.part"):
        (updates / name).write_bytes(b"x")
    ctl = make(tmp_path, FakeApi(release()))
    ctl.check()
    ctl.cleanup()
    assert [p.name for p in updates.iterdir()] == ["renar-0.23.0-arm64-v8a.apk"]


def test_cleanup_without_update_removes_everything(tmp_path):
    updates = tmp_path / "updates"
    updates.mkdir()
    (updates / "renar-0.21.0-arm64-v8a.apk").write_bytes(b"x")
    ctl = make(tmp_path, FakeApi(None))
    ctl.check()
    ctl.cleanup()
    assert list(updates.iterdir()) == []


def test_listener_errors_are_logged_not_raised(tmp_path, caplog):
    ctl = make(tmp_path, FakeApi(release()))

    def broken(snap):
        raise ValueError("boom")

    ctl.subscribe(broken)
    ctl.check()
    assert "update listener failed" in caplog.text
    ctl.unsubscribe(broken)


@pytest.mark.parametrize(
    ("raw", "outcome", "message"),
    [
        ("started", InstallOutcome.STARTED, None),
        ("needs_permission", InstallOutcome.NEEDS_PERMISSION, None),
        ("error:install_failed: APK not found", InstallOutcome.ERROR, "install_failed: APK not found"),
        (None, InstallOutcome.ERROR, "no answer from the native installer"),
    ],
)
def test_install_outcome_mapping(raw, outcome, message):
    assert app_update.install_outcome(raw) == (outcome, message)
