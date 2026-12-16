#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:45:12.081814
Revised: 2026/12/14 03:22:12.684285

The desktop updater's state (`update/controller.py`, `update/download_job.py`, `update/schedule.py`,
`update/runtime.py`) with fake forges, a fake download and a fake helper: a check offers, a download is verified
before READY, a refused download goes back to AVAILABLE with its reason, a ready update survives a later failed check,
the choices persist, and a source build has no updater.
"""

import asyncio
import logging
import threading
import types

import pytest
from tests_support_desktop_update import FakeForge, FakeHttp, release, served, signed_assets

from update import LOGGER_NAME, download_job, runtime
from update import controller as ctl
from update.check import Status
from update.controller import DesktopUpdater, InstallProblem, Phase, Setup
from update.download import DownloadError, Reason
from update.schedule import automatic_checks
from update.source import SourceProblem
from update.store import CHOICES_FILENAME, ChoiceStore

pytestmark = pytest.mark.usefixtures("trust_test_key")
TARGET = "windows-x64"


def _updater(tmp_path, **options) -> DesktopUpdater:
    rel = release()
    files = signed_assets()
    http = options.get("http") or FakeHttp(served(rel, files))
    setup = Setup(
        target=TARGET,
        current="0.27.5",
        cache_dir=tmp_path / "cache",
        install_dir=tmp_path / "Renar",
        http=http,
        store=options.get("store") or ChoiceStore(tmp_path / "cache" / "updates" / CHOICES_FILENAME),
        clock=lambda: 1_000.0,
        forges=options.get("forges") or (FakeForge("GitHub", rel),),
        busy=options.get("busy") or (lambda: False),
    )
    return DesktopUpdater(setup, install=options.get("install") or (lambda *a: None))


def _fetch_ok(offer, dest, transfer):
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(b"zip")
    transfer.on_percent(50)
    return dest


def _run_download(updater: DesktopUpdater) -> Reason | None:
    done = threading.Event()
    result: list = []

    def on_done(reason):
        result.append(reason)
        done.set()

    assert updater.start_download(on_done=on_done) is True
    assert done.wait(5)
    return result[0]


def test_a_check_offers_the_release_and_moves_to_available(tmp_path):
    updater = _updater(tmp_path)
    result = updater.check_now()
    snap = updater.snapshot()
    assert result.version == "0.28.0"
    assert snap.phase is Phase.AVAILABLE
    assert snap.version == "0.28.0"
    assert snap.checked_at == 1_000.0


def test_a_verified_download_is_ready_for_the_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(download_job, "fetch", _fetch_ok)
    updater = _updater(tmp_path)
    updater.check_now()
    assert _run_download(updater) is None
    snap = updater.snapshot()
    assert snap.phase is Phase.READY
    assert snap.percent == 100
    assert snap.failure is None


def test_a_refused_download_goes_back_to_available_with_its_reason(tmp_path, monkeypatch):
    def refuse(offer, dest, transfer):
        raise DownloadError(Reason.DAMAGED, "blake3 differs")

    monkeypatch.setattr(download_job, "fetch", refuse)
    updater = _updater(tmp_path)
    updater.check_now()
    assert _run_download(updater) is Reason.DAMAGED
    assert updater.snapshot().phase is Phase.AVAILABLE
    assert updater.snapshot().failure is Reason.DAMAGED


def test_a_download_that_crashes_is_a_failure_not_a_hang(tmp_path, monkeypatch):
    def crash(offer, dest, transfer):
        raise RuntimeError("disk gone")

    monkeypatch.setattr(download_job, "fetch", crash)
    updater = _updater(tmp_path)
    updater.check_now()
    assert _run_download(updater) is Reason.FAILED


def test_nothing_is_downloaded_unless_an_update_is_offered(tmp_path):
    updater = _updater(tmp_path)
    assert updater.start_download() is False


def test_a_ready_update_is_installed_by_the_helper_and_the_app_is_leaving(tmp_path, monkeypatch):
    monkeypatch.setattr(download_job, "fetch", _fetch_ok)
    installed: list = []
    updater = _updater(tmp_path, install=lambda *args: installed.append(args))
    updater.check_now()
    _run_download(updater)
    assert updater.install_now() is None
    assert updater.snapshot().phase is Phase.INSTALLING
    install_dir, download, blake3_hex = installed[0]
    assert install_dir == tmp_path / "Renar"
    assert download.name == "renar-update-renar-0.28.0-windows-x64-portable.zip"
    assert len(blake3_hex) == 64


@pytest.mark.parametrize(
    ("error", "problem"),
    [
        (PermissionError("refused"), InstallProblem.NO_PERMISSION),
        (OSError("no helper"), InstallProblem.START_FAILED),
    ],
)
def test_a_helper_that_cannot_start_says_why_and_stays_ready(tmp_path, monkeypatch, error, problem):
    monkeypatch.setattr(download_job, "fetch", _fetch_ok)

    def failing(*args):
        raise error

    updater = _updater(tmp_path, install=failing)
    updater.check_now()
    _run_download(updater)
    assert updater.install_now() is problem
    assert updater.snapshot().phase is Phase.READY


def test_install_before_a_download_is_not_ready(tmp_path):
    updater = _updater(tmp_path)
    updater.check_now()
    assert updater.install_now() is InstallProblem.NOT_READY


def test_a_pending_restart_starts_when_the_app_closes(tmp_path, monkeypatch):
    monkeypatch.setattr(download_job, "fetch", _fetch_ok)
    installed: list = []
    updater = _updater(tmp_path, install=lambda *args: installed.append(args))
    updater.check_now()
    _run_download(updater)
    updater.request_install_on_close()
    updater.on_app_exit()
    assert len(installed) == 1


def test_choices_are_saved_and_listed_in_the_snapshot(tmp_path):
    store = ChoiceStore(tmp_path / "cache" / "updates" / CHOICES_FILENAME)
    updater = _updater(tmp_path, store=store)
    updater.set_auto(False)
    updater.skip("0.28.0")
    assert updater.snapshot().choices.auto is False
    assert ChoiceStore(store._path).load().skipped == "0.28.0"
    updater.stop_skipping()
    assert updater.snapshot().choices.skipped is None


def test_a_crashing_check_reads_as_failed_and_never_raises(tmp_path):
    class Boom(FakeForge):
        def latest(self, http):
            raise RuntimeError("bug")

    updater = _updater(tmp_path, forges=(Boom("GitHub", None),))
    result = updater.check_now()
    assert result.status.value == "failed"


def test_the_next_automatic_check_is_a_day_after_success_and_an_hour_after_failure(tmp_path):
    updater = _updater(tmp_path)
    assert updater.next_delay() == ctl.CHECK_AFTER_FAILURE_S
    updater.check_now()
    assert updater.next_delay() == ctl.CHECK_AFTER_SUCCESS_S


def test_listeners_see_each_change_and_a_broken_one_is_contained(tmp_path):
    updater = _updater(tmp_path)
    seen: list = []

    def broken(snap):
        raise ValueError("listener bug")

    updater.subscribe(broken)
    updater.subscribe(lambda snap: seen.append(snap.phase))
    updater.check_now()
    assert seen[-1] is Phase.AVAILABLE


def test_automatic_checks_wait_for_the_first_minute_then_check(tmp_path, monkeypatch):
    updater = _updater(tmp_path)
    sleeps: list[float] = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 3:
            raise asyncio.CancelledError

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(automatic_checks(updater))
    assert sleeps[0] == ctl.FIRST_CHECK_S
    assert sleeps[1] == ctl.CHECK_AFTER_SUCCESS_S


def test_a_source_build_has_no_desktop_updater(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime, "build_target", lambda: "source")
    assert runtime.init_desktop(tmp_path, "0.27.5") is None
    assert runtime.desktop() is None


def test_a_release_build_gets_one_updater_for_the_run(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime, "remove_old_helpers", lambda: 0)
    monkeypatch.setattr(runtime.sys, "executable", str(tmp_path / "Renar" / "renar.exe"))
    made = runtime.init_desktop(tmp_path / "cache", "0.27.5", target="windows-x64")
    assert made is not None and runtime.desktop() is made
    assert made.snapshot().phase is Phase.IDLE
    assert made._setup.install_dir == tmp_path / "Renar"
    monkeypatch.setattr(runtime, "_desktop", None)


def test_the_build_stamp_is_read_from_the_channel_stamp(monkeypatch):
    from update import target

    stamp = types.ModuleType("_build_channel")
    stamp.target = "linux-x64"
    monkeypatch.setitem(__import__("sys").modules, "_build_channel", stamp)
    assert target.build_target() == "linux-x64"


def test_a_ready_update_still_installs_after_a_later_check_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(download_job, "fetch", _fetch_ok)
    installed: list = []
    forge = FakeForge("GitHub", release())
    updater = _updater(tmp_path, forges=(forge,), install=lambda *args: installed.append(args))
    updater.check_now()
    _run_download(updater)
    forge.result = SourceProblem("the connection failed")
    assert updater.check_now().status.value == "failed"
    snap = updater.snapshot()
    assert snap.phase is Phase.READY
    assert snap.offer is not None and snap.version == "0.28.0"
    assert updater.install_now() is None
    assert len(installed) == 1


def test_the_updater_writes_to_the_one_named_logger():
    from update import check, download

    assert controller_log_name() == download._log.name == check._log.name == "renar::update"


def controller_log_name() -> str:
    return ctl._log.name


def test_a_build_without_blake3_refuses_before_fetching(tmp_path, monkeypatch):
    fetched: list = []
    monkeypatch.setattr(download_job, "fetch", lambda *a: fetched.append(a))
    monkeypatch.setattr(ctl, "blake3_available", lambda: False)
    updater = _updater(tmp_path)
    updater.check_now()
    assert updater.start_download() is False
    assert updater.snapshot().failure is Reason.NO_BLAKE3
    assert fetched == []


OLD_ZIP = "renar-update-renar-0.27.0-windows-x64-portable.zip"


def test_a_check_removes_the_downloads_of_older_offers_and_keeps_the_offered_one(tmp_path):
    updates = tmp_path / "cache" / "updates"
    updates.mkdir(parents=True)
    updater = _updater(tmp_path)
    offered = updater.check_now().offer
    kept = [updates / f"renar-update-{offered.zip.name}", updates / f"renar-update-{offered.zip.name}.part"]
    stale = [updates / OLD_ZIP, updates / f"{OLD_ZIP}.part"]
    choices = updates / CHOICES_FILENAME
    for path in (*kept, *stale, choices):
        path.write_bytes(b"x")
    updater.check_now()
    assert all(path.exists() for path in kept)
    assert not any(path.exists() for path in stale)
    assert choices.exists()


def test_a_ready_update_keeps_its_zip_through_a_later_check(tmp_path, monkeypatch):
    monkeypatch.setattr(download_job, "fetch", _fetch_ok)
    updater = _updater(tmp_path)
    updater.check_now()
    assert _run_download(updater) is None
    ready = updater.snapshot().offer
    zip_path = tmp_path / "cache" / "updates" / f"renar-update-{ready.zip.name}"
    assert zip_path.exists()
    updater.check_now()
    assert zip_path.exists()


def test_a_failed_check_deletes_no_download(tmp_path):
    updates = tmp_path / "cache" / "updates"
    updates.mkdir(parents=True)
    leftover = updates / OLD_ZIP
    leftover.write_bytes(b"x")
    result = _updater(tmp_path, http=FakeHttp({})).check_now()
    assert result.status is Status.FAILED
    assert leftover.exists()


def test_a_second_install_while_the_first_is_starting_the_helper_starts_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(download_job, "fetch", _fetch_ok)
    entered, release, calls, results = threading.Event(), threading.Event(), [], []

    def slow(*args):
        calls.append(args)
        entered.set()
        assert release.wait(5)

    updater = _updater(tmp_path, install=slow)
    updater.check_now()
    _run_download(updater)
    first = threading.Thread(target=lambda: results.append(updater.install_now()))
    first.start()
    assert entered.wait(5)
    assert updater.snapshot().phase is Phase.INSTALLING
    # a second close or click: already claimed, nothing starts
    assert updater.install_now() is InstallProblem.IN_PROGRESS
    release.set()
    first.join(5)
    assert results == [None]
    assert len(calls) == 1


def test_a_helper_that_fails_to_start_leaves_the_update_ready_to_install_again(tmp_path, monkeypatch):
    monkeypatch.setattr(download_job, "fetch", _fetch_ok)
    attempts = []

    def flaky(*args):
        attempts.append(args)
        if len(attempts) == 1:
            raise OSError("no helper")

    updater = _updater(tmp_path, install=flaky)
    updater.check_now()
    _run_download(updater)
    assert updater.install_now() is InstallProblem.START_FAILED
    assert updater.snapshot().phase is Phase.READY
    assert updater.install_now() is None
    assert updater.snapshot().phase is Phase.INSTALLING
    assert len(attempts) == 2


def test_an_unexpected_failure_to_start_releases_the_claim_and_propagates(tmp_path, monkeypatch):
    monkeypatch.setattr(download_job, "fetch", _fetch_ok)

    def broken(*args):
        raise RuntimeError("a bug in the helper start")

    updater = _updater(tmp_path, install=broken)
    updater.check_now()
    _run_download(updater)
    with pytest.raises(RuntimeError, match="a bug"):
        updater.install_now()
    assert updater.snapshot().phase is Phase.READY


def test_a_failed_check_while_an_offer_stands_retries_in_an_hour(tmp_path):
    forge = FakeForge("GitHub", release())
    updater = _updater(tmp_path, forges=(forge,))
    updater.check_now()
    assert updater.snapshot().phase is Phase.AVAILABLE
    forge.result = SourceProblem("the connection failed")
    assert updater.check_now().status.value == "failed"
    assert updater.snapshot().phase is Phase.AVAILABLE, "the standing offer is kept"
    assert updater.next_delay() == ctl.CHECK_AFTER_FAILURE_S


def test_an_offline_check_logs_one_warning_that_names_each_forge(tmp_path, caplog):
    forges = (
        FakeForge("GitHub", SourceProblem("the connection failed")),
        FakeForge("GitLab", SourceProblem("the connection failed")),
    )
    updater = _updater(tmp_path, forges=forges)
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        updater.check_now()
    lines = [record.getMessage() for record in caplog.records if record.levelno == logging.WARNING]
    assert len(lines) == 1
    assert "GitHub: the connection failed" in lines[0] and "GitLab: the connection failed" in lines[0]
