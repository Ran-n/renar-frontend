#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 02:00:00.000000
Revised: 2026/12/14 02:10:36.784172

Overlapping desktop update checks, the cleanup of old downloads, and cancelling a download
(`update/controller.py`, `update/download_job.py`): a newer answer beats an older one of its kind, so a failed check
never hides an older success; a failed check keeps a standing offer, a check that finishes mid-download keeps the
offer, a download in progress keeps its files through the cleanup, which runs under the controller's lock, and a
cancel click returns without waiting for the transfer thread.
"""

import threading
import time

import pytest
from tests_support_desktop_update import FakeForge, FakeHttp, release, served, signed_assets

from update import controller as ctl
from update import download_job
from update.check import Status
from update.controller import DesktopUpdater, Phase, Setup
from update.download import DownloadError, Reason
from update.source import SourceProblem
from update.store import CHOICES_FILENAME, ChoiceStore

pytestmark = pytest.mark.usefixtures("trust_test_key")
OLD_ZIP = "renar-update-renar-0.27.0-windows-x64-portable.zip"


class GatedForge:
    """Answers its calls in order. The call numbered `gated` sets `entered`, then waits for `gate`."""

    name = "GitHub"

    def __init__(self, answers: list, gated: int = 0, gate: threading.Event | None = None):
        self._answers = list(answers)
        self._gated = gated
        self._gate = gate or threading.Event()
        self.entered = threading.Event()
        self._calls = 0
        self._count_lock = threading.Lock()

    def latest(self, http):
        with self._count_lock:
            self._calls += 1
            number = self._calls
        if number == self._gated:
            self.entered.set()
            self._gate.wait(5)
        answer = self._answers[number - 1]
        if isinstance(answer, Exception):
            raise SourceProblem(str(answer))
        return answer


def _updater(tmp_path, forges) -> DesktopUpdater:
    rel = release()
    setup = Setup(
        target="windows-x64",
        current="0.27.5",
        cache_dir=tmp_path / "cache",
        install_dir=tmp_path / "Renar",
        http=FakeHttp(served(rel, signed_assets())),
        store=ChoiceStore(tmp_path / "cache" / "updates" / CHOICES_FILENAME),
        clock=lambda: 1_000.0,
        forges=tuple(forges),
    )
    return DesktopUpdater(setup, install=lambda *a: None)


def test_an_older_check_that_finishes_last_does_not_take_back_a_newer_answer(tmp_path):
    older_gate = threading.Event()
    forge = GatedForge([release("0.27.5"), release()], gated=1, gate=older_gate)
    updater = _updater(tmp_path, [forge])
    worker = threading.Thread(target=updater.check_now)
    worker.start()
    assert forge.entered.wait(5)
    newer = updater.check_now()
    assert newer.status is Status.AVAILABLE
    older_gate.set()
    worker.join(5)
    assert updater.snapshot().phase is Phase.AVAILABLE
    assert updater.snapshot().result.status is Status.AVAILABLE


def test_a_failed_check_keeps_the_offer_already_on_the_banner(tmp_path):
    forge = GatedForge([release(), SourceProblem("no forge answered")])
    updater = _updater(tmp_path, [forge])
    assert updater.check_now().status is Status.AVAILABLE
    assert updater.check_now().status is Status.FAILED
    snap = updater.snapshot()
    assert snap.phase is Phase.AVAILABLE
    assert snap.offer is not None
    assert snap.version == "0.28.0"


def test_cancelling_a_download_returns_before_the_transfer_thread_ends(tmp_path, monkeypatch):
    entered, finish = threading.Event(), threading.Event()

    def slow(offer, dest, transfer):
        entered.set()
        transfer.cancel.wait(5)
        finish.wait(5)
        raise DownloadError(Reason.CANCELLED)

    monkeypatch.setattr(download_job, "fetch", slow)
    updater = _updater(tmp_path, [FakeForge("GitHub", release())])
    updater.check_now()
    done = threading.Event()
    assert updater.start_download(on_done=lambda reason: done.set()) is True
    assert entered.wait(5)
    started = time.monotonic()
    updater.cancel_download()
    assert time.monotonic() - started < 1.0  # a click never waits for the transfer (it used to wait up to 2 s)
    assert not done.is_set()
    finish.set()
    assert done.wait(5)


def test_the_cleanup_keeps_the_download_in_progress_and_runs_under_the_lock(tmp_path, monkeypatch):
    updates = tmp_path / "cache" / "updates"
    updates.mkdir(parents=True)
    entered, release_fetch = threading.Event(), threading.Event()

    def blocked(offer, dest, transfer):
        dest.with_name(dest.name + ".part").write_bytes(b"partial")
        entered.set()
        release_fetch.wait(5)
        raise DownloadError(Reason.CANCELLED)

    monkeypatch.setattr(download_job, "fetch", blocked)
    updater = _updater(tmp_path, [FakeForge("GitHub", release())])
    offered = updater.check_now().offer
    done = threading.Event()
    updater.start_download(on_done=lambda reason: done.set())
    assert entered.wait(5)
    active_part = updates / f"renar-update-{offered.zip.name}.part"
    stale = updates / OLD_ZIP
    stale.write_bytes(b"x")
    locked_at_delete = _record_lock_at_delete(monkeypatch, updater)
    updater.check_now()
    release_fetch.set()
    assert done.wait(5)
    assert locked_at_delete and all(locked_at_delete)
    assert active_part.exists()
    assert not stale.exists()


def _record_lock_at_delete(monkeypatch, updater: DesktopUpdater) -> list[bool]:
    """Wraps the cleanup of old downloads: each call records whether the controller's lock is held at that moment."""
    locked_at_delete: list[bool] = []
    real_remove = ctl.remove_old_downloads

    def recording(folder, keep):
        locked_at_delete.append(updater._lock.locked())
        real_remove(folder, keep)

    monkeypatch.setattr(ctl, "remove_old_downloads", recording)
    return locked_at_delete


def test_a_release_that_is_not_newer_is_up_to_date(tmp_path):
    updater = _updater(tmp_path, [FakeForge("GitHub", release("0.27.5"))])
    assert updater.check_now().status is Status.UP_TO_DATE


def test_a_failed_newer_check_does_not_drop_an_older_check_that_succeeds_later(tmp_path):
    gate = threading.Event()
    forge = GatedForge([release(), SourceProblem("no forge answered")], gated=1, gate=gate)
    updater = _updater(tmp_path, [forge])
    worker = threading.Thread(target=updater.check_now)
    worker.start()
    assert forge.entered.wait(5)
    assert updater.check_now().status is Status.FAILED
    gate.set()
    worker.join(5)
    assert updater.snapshot().phase is Phase.AVAILABLE
    assert updater.snapshot().result.status is Status.AVAILABLE


@pytest.mark.parametrize("newer", ["failed", "up_to_date", "no_build"])
def test_a_check_finishing_mid_download_keeps_the_offer_so_a_cancelled_download_can_be_retried(
    tmp_path, monkeypatch, newer
):
    entered, finish = threading.Event(), threading.Event()

    def blocked(offer, dest, transfer):
        entered.set()
        finish.wait(5)
        raise DownloadError(Reason.CANCELLED)

    monkeypatch.setattr(download_job, "fetch", blocked)
    answers = {
        "failed": SourceProblem("no forge answered"),
        "up_to_date": release("0.27.5"),
        "no_build": release(assets={"renar-0.28.0-linux-x64-portable.zip": b"x"}),
    }
    forge = GatedForge([release(), answers[newer]])
    updater = _updater(tmp_path, [forge])
    assert updater.check_now().status is Status.AVAILABLE
    first, second = threading.Event(), threading.Event()
    assert updater.start_download(on_done=lambda reason: first.set()) is True
    assert entered.wait(5)
    updater.check_now()
    finish.set()
    assert first.wait(5)
    assert updater.snapshot().phase is Phase.AVAILABLE
    assert updater.snapshot().offer is not None
    assert updater.start_download(on_done=lambda reason: second.set()) is True
    assert second.wait(5)
