#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/09 21:52:55.033984
Revised: 2026/12/08 20:57:27.203048

app_update.py: ABI mapping, version comparison, the check/download/verify/
cleanup controller and the native installer's answer mapping.
"""

import hashlib
import threading
from collections.abc import Callable
from dataclasses import dataclass

import app_update_release
import httpx
import pytest
from tests_support_signing import signature_fields

from renar_frontend import app_update
from renar_frontend.api_client import ApiError
from renar_frontend.app_update import DownloadResult, InstallOutcome, State, Transport, UpdateController, UpdateTarget

APK = b"PK\x03\x04" + b"renar" * 5000

# every release here is signed with the test key, which the tests trust
pytestmark = pytest.mark.usefixtures("trust_test_key")


def release(version="0.23.0", data=APK, **overrides):
    rel = {
        "id": 7,
        "platform": "android-arm64-v8a",
        "version": version,
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "download_url": "/app-releases/7/download",
        **signature_fields(data, version, "arm64-v8a"),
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
        return f"https://backend{rel['download_url']}"


@dataclass(frozen=True)
class Reply:
    """What the fake update server answers: a fixed body and status, or a `handler` that decides per request."""

    body: bytes = APK
    status: int = 200
    handler: Callable | None = None


# Size reason: over the limits until BACKLOG B63 splits it.
def make(tmp_path, api, reply: Reply | None = None, clock=None):
    reply = reply or Reply()

    def default_handler(request):
        return httpx.Response(reply.status, content=reply.body)

    transport = httpx.MockTransport(reply.handler or default_handler)
    return UpdateController(
        api,
        UpdateTarget(tmp_path, "0.22.0", "arm64-v8a"),
        Transport(client_factory=lambda: httpx.Client(transport=transport), clock=clock or (lambda: 0.0)),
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
    assert app_update_release.abi_for_machine(machine) == abi


@pytest.mark.parametrize(
    ("candidate", "current", "newer"),
    [("0.10.0", "0.9.9", True), ("0.22.0", "0.22.0", False), ("0.21.9", "0.22.0", False), ("1.0.0", "unknown", False)],
)
def test_is_newer(candidate, current, newer):
    assert app_update_release.is_newer(candidate, current) is newer


@pytest.mark.parametrize(
    ("platform", "channel", "supported"),
    [("android", "apk", True), ("android", "aab", False), ("android", "source", False), ("windows", "apk", False)],
)
def test_update_supported_only_for_sideloaded_android(platform, channel, supported):
    assert app_update.update_supported(platform, channel) is supported


def test_a_reopened_session_keeps_the_controller(tmp_path, monkeypatch):
    monkeypatch.setattr(app_update, "_controller", None)
    heard = []
    first = app_update.init_controller(FakeApi(), tmp_path, "0.22.0", machine="aarch64")
    first.subscribe(heard.append)  # a screen of the session that ended
    api = FakeApi()
    assert app_update.init_controller(api, tmp_path, "0.22.0", machine="aarch64") is first
    assert first._api is api
    first._emit()
    assert heard == []


def test_another_installed_version_gets_its_own_controller(tmp_path, monkeypatch):
    monkeypatch.setattr(app_update, "_controller", None)
    first = app_update.init_controller(FakeApi(), tmp_path, "0.22.0", machine="aarch64")
    assert app_update.init_controller(FakeApi(), tmp_path, "0.23.0", machine="aarch64") is not first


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
    ctl.check_now()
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
    ctl = make(tmp_path, FakeApi(release()), reply=Reply(body=APK[:-10]))
    ctl.check()
    assert download_sync(ctl) is DownloadResult.DAMAGED
    assert list((tmp_path / "updates").iterdir()) == []


def test_network_error_deletes_part_and_reports_failed(tmp_path, caplog):
    def handler(request):
        raise httpx.ReadError("connection reset")

    ctl = make(tmp_path, FakeApi(release()), reply=Reply(handler=handler))
    ctl.check()
    assert download_sync(ctl) is DownloadResult.FAILED
    assert ctl.snapshot().state is State.AVAILABLE
    assert list((tmp_path / "updates").iterdir()) == []
    assert "downloading update 0.23.0" in caplog.text


def test_http_error_reports_failed(tmp_path):
    ctl = make(tmp_path, FakeApi(release()), reply=Reply(status=500))
    ctl.check()
    assert download_sync(ctl) is DownloadResult.FAILED


def test_second_start_during_download_is_noop(tmp_path):
    gate = threading.Event()

    def handler(request):
        gate.wait(5)
        return httpx.Response(200, content=APK)

    ctl = make(tmp_path, FakeApi(release()), reply=Reply(handler=handler))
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


def test_cleanup_keeps_only_the_current_release_and_its_unfinished_download(tmp_path):
    updates = tmp_path / "updates"
    updates.mkdir()
    names = ("renar-0.21.0-arm64-v8a.apk", "renar-0.21.0-arm64-v8a.apk.part", "renar-0.23.0-arm64-v8a.apk.part")
    for name in names:
        (updates / name).write_bytes(b"x")
    ctl = make(tmp_path, FakeApi(release()))
    ctl.check()
    ctl.cleanup()
    assert [p.name for p in updates.iterdir()] == ["renar-0.23.0-arm64-v8a.apk.part"]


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


# ---------- a release that changes or breaks ----------


def test_a_newer_release_found_mid_download_waits_for_the_download(tmp_path):
    # it used to reset the state to AVAILABLE, and the running download then
    # handed the older APK to the installer as if it were the newer one
    started, go_on = threading.Event(), threading.Event()

    def handler(request):
        started.set()
        go_on.wait(10)
        return httpx.Response(200, content=APK)

    api = FakeApi(release())
    ctl = make(tmp_path, api, reply=Reply(handler=handler))
    ctl.check()
    done = threading.Event()
    ctl.start_download(on_done=lambda r: done.set())
    assert started.wait(10)
    api.result = release("0.24.0")
    ctl.check_now()
    assert ctl.snapshot().state is State.DOWNLOADING
    go_on.set()
    assert done.wait(10)
    snap = ctl.snapshot()
    assert (snap.state, snap.release["version"]) == (State.READY, "0.23.0")
    ctl.check_now()
    assert (ctl.snapshot().state, ctl.snapshot().release["version"]) == (State.AVAILABLE, "0.24.0")


@pytest.mark.parametrize("bad", [{"size_bytes": None}, {"size_bytes": "big"}, {"sha256": None}, {"download_url": ""}])
def test_a_malformed_release_is_logged_and_never_offered(tmp_path, caplog, bad):
    ctl = make(tmp_path, FakeApi(release(**bad)))
    assert ctl.check() is None
    assert ctl.snapshot().state is State.IDLE
    assert "malformed" in caplog.text


def test_any_download_error_leaves_the_update_offered_again(tmp_path, caplog):
    def handler(request):
        raise httpx.InvalidURL("not an HTTPError")

    ctl = make(tmp_path, FakeApi(release()), reply=Reply(handler=handler))
    ctl.check()
    assert download_sync(ctl) is DownloadResult.FAILED
    assert ctl.snapshot().state is State.AVAILABLE
    assert "downloading update 0.23.0 failed" in caplog.text


def test_a_download_longer_than_announced_is_cut_short(tmp_path):
    read = []

    class Endless(httpx.SyncByteStream):
        def __iter__(self):
            for _ in range(1000):
                read.append(1)
                yield APK

    endless = Reply(handler=lambda request: httpx.Response(200, stream=Endless()))
    ctl = make(tmp_path, FakeApi(release()), reply=endless)
    ctl.check()
    assert download_sync(ctl) is DownloadResult.DAMAGED
    assert len(read) < 10


def test_a_ready_apk_that_vanished_is_offered_for_download_again(tmp_path):
    ctl = make(tmp_path, FakeApi(release()))
    ctl.check()
    assert download_sync(ctl) is DownloadResult.OK
    ctl.snapshot().apk_path.unlink()
    ctl.check_now()
    assert ctl.snapshot().state is State.AVAILABLE


def test_cleanup_after_a_failed_check_keeps_the_downloaded_apk(tmp_path):
    updates = tmp_path / "updates"
    updates.mkdir()
    apk = updates / "renar-0.23.0-arm64-v8a.apk"
    apk.write_bytes(APK)
    ctl = make(tmp_path, FakeApi(error=httpx.ConnectError("offline")))
    ctl.check()
    ctl.cleanup()
    assert apk.exists()
