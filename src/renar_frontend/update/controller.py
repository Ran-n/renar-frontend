#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:08:27.496747
Revised: 2026/12/14 18:21:15.834229

The desktop updater's state: when to check, what was found, the download, and the restart.

One per app run. The views (`views/update_desktop.py`) render its snapshot and call its actions; it draws nothing.
Checks ask the forges (`check.py`), never the backend. Automatic checks run 60 s after start, then every 24 h after a
success or 1 h after a failure (`next_delay`). The download itself is `download_job.py`.
"""

import enum
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from update import LOGGER_NAME, registration
from update.check import CheckResult, Copy, Offer, Status, check
from update.download import Reason
from update.download_job import DownloadJob, DownloadPlan
from update.elevation import run_elevated_and_wait
from update.helper import start_replacement
from update.http import Http
from update.install import DOWNLOAD_PREFIX, EXIT_FAILED, EXIT_REFUSED
from update.last_install import (
    clear_pending_install,
    mark_pending_install,
    record_not_installed,
    take_abandoned_install,
    take_not_installed,
)
from update.registration import OldCopy
from update.removal import RemovalProblem, RemoveResult, Runner, remove
from update.signature import blake3_available
from update.source import FORGES
from update.store import Choices, ChoiceStore

_log = logging.getLogger(LOGGER_NAME)

UPDATES_DIRNAME = "updates"
FIRST_CHECK_S = 60.0
CHECK_AFTER_SUCCESS_S = 24 * 3600.0
CHECK_AFTER_FAILURE_S = 3600.0


class InstallProblem(enum.StrEnum):
    NOT_READY = "not_ready"  # no verified download is waiting
    NO_PERMISSION = "no_permission"  # the administrator prompt was refused
    START_FAILED = "start_failed"  # the helper could not be started
    IN_PROGRESS = "in_progress"  # another call is starting the helper: this one does nothing, says nothing


class Phase(enum.StrEnum):
    IDLE = "idle"  # nothing offered
    AVAILABLE = "available"  # a proven release is offered, not downloaded
    DOWNLOADING = "downloading"
    READY = "ready"  # the verified zip is on disk, waiting for the restart
    INSTALLING = "installing"  # the helper runs; the app is closing


_WITH_OFFER = frozenset({Phase.DOWNLOADING, Phase.READY, Phase.INSTALLING})


def remove_old_downloads(updates: Path, keep: frozenset[str]) -> None:
    """Delete the update downloads in `updates` (a `renar-update-*` zip, or its `.part`) except the names in `keep`.

    The other files there (the choices, the record of a missed install) are never touched. A file that cannot be
    deleted is logged, not raised.
    """
    if not updates.is_dir():
        return
    for path in updates.iterdir():
        if not path.name.startswith(DOWNLOAD_PREFIX) or path.name in keep:
            continue
        try:
            path.unlink()
        except OSError:
            _log.warning("could not delete the old update download %s", path, exc_info=True)


@dataclass(frozen=True)
class Setup:
    """What the updater works from: the build's target and running version, its folders, and the services it uses."""

    target: str
    current: str
    cache_dir: Path
    install_dir: Path
    http: Http
    store: ChoiceStore
    clock: Callable[[], float] = time.time
    forges: tuple = FORGES
    running_prerelease: bool = False
    busy: Callable[[], bool] = (
        lambda: False
    )  # True while the app has work in flight: a restart then waits for the close
    run_elevated: Runner = run_elevated_and_wait  # runs an older copy's uninstaller with administrator rights

    @property
    def copy(self) -> Copy:
        return Copy(self.current, self.target, self.running_prerelease)


@dataclass(frozen=True)
class Snapshot:
    phase: Phase
    current: str
    result: CheckResult | None  # the last check, None before the first one finished
    checked_at: float | None
    percent: int
    failure: Reason | None  # why the last download stopped, or None
    choices: Choices
    offer: Offer | None  # the release being downloaded, ready or installed; else the last check's offer
    version: str  # the version the banner and Settings name: the offer's, else the last check's, else the running one
    restart_waiting: bool = False  # "Update and restart" was asked for while the app was busy: it starts on close
    not_installed: str | None = None  # the version the last replacement could not install (shown once per run)


class DesktopUpdater:
    def __init__(self, setup: Setup, install: Callable[..., None] = start_replacement):
        self._setup = setup
        self._install = install
        self._choices = setup.store.load()
        self._lock = threading.Lock()
        self._listeners: list[Callable[[Snapshot], None]] = []
        self._result: CheckResult | None = None
        self._asked = 0  # checks started
        self._answered = 0  # the newest started check whose answer was kept, failed or not
        self._answered_ok = 0  # the newest started check whose successful answer was kept
        self._last_check_ok = False  # the newest kept answer succeeded; it sets the next automatic check (`next_delay`)
        self._checked_at: float | None = None
        self._phase = Phase.IDLE
        self._percent = 0
        self._failure: Reason | None = None
        self._job: DownloadJob | None = None
        self._offer: Offer | None = None  # the release being downloaded, ready or installed: kept across later checks
        self._install_on_close = False
        updates = setup.cache_dir / UPDATES_DIRNAME
        recorded = take_not_installed(updates)
        self._not_installed = recorded or take_abandoned_install(updates, setup.current)

    def snapshot(self) -> Snapshot:
        with self._lock:
            offer = self._offer if self._phase in _WITH_OFFER else (self._result.offer if self._result else None)
            last = self._result.version if self._result and self._result.version else None
            version = offer.release.version if offer else (last or self._setup.current)
            return Snapshot(
                self._phase,
                self._setup.current,
                self._result,
                self._checked_at,
                self._percent,
                self._failure,
                self._choices,
                offer,
                version,
                restart_waiting=self._install_on_close,
                not_installed=self._not_installed,
            )

    def subscribe(self, listener: Callable[[Snapshot], None]) -> None:
        with self._lock:
            self._listeners.append(listener)

    def unsubscribe(self, listener: Callable[[Snapshot], None]) -> None:
        with self._lock:
            if listener in self._listeners:
                self._listeners.remove(listener)

    def _emit(self) -> None:
        snap = self.snapshot()
        with self._lock:
            listeners = list(self._listeners)
        for listener in listeners:
            try:
                listener(snap)
            except Exception:
                _log.exception("update listener failed")

    def check_now(self) -> CheckResult:
        """Ask the forges now and record the answer. Never raises: a crash is logged and reads as FAILED.

        Checks may overlap (the automatic one, ServerWatch, "Check now"). An answer is kept unless a newer answer of its
        kind was kept: a successful answer of an older check that finishes later is kept while no newer successful one
        was, and a failed answer is kept only over an older one. So a failed check never hides an older success, and a
        failed check keeps a standing offer.
        """
        setup = self._setup
        with self._lock:
            self._asked += 1
            number = self._asked
        try:
            result = check(setup.http, setup.copy, setup.forges)
        except Exception:
            _log.exception("update check crashed")
            result = CheckResult(Status.FAILED, reasons=("the check crashed; see the log",))
        if result.status is Status.FAILED:
            _log.warning("update check failed: %s", "; ".join(result.reasons))
        else:
            _log.info("update check finished: %s", result.status)
        with self._lock:
            self._keep_answer_locked(number, result)
        if result.status is not Status.FAILED:
            self._remove_old_downloads()
        self._emit()
        return result

    def _keep_answer_locked(self, number: int, result: CheckResult) -> None:
        """Apply check `number`'s answer unless a newer answer of its kind was applied (see `check_now`)."""
        newest = self._answered if result.status is Status.FAILED else self._answered_ok
        if number <= newest:
            return
        self._answered = max(self._answered, number)
        if result.status is not Status.FAILED:
            self._answered_ok = number
        self._apply_check_locked(result)

    def _apply_check_locked(self, result: CheckResult) -> None:
        self._checked_at = self._setup.clock()
        self._last_check_ok = result.status is not Status.FAILED  # kept even when the standing offer below stays
        if result.status is Status.FAILED and self._phase is Phase.AVAILABLE:
            return  # the standing offer stays: a failed check does not take back a release already proven
        if self._phase in _WITH_OFFER and result.offer is None:
            result = replace(
                result, offer=self._offer
            )  # the release being downloaded, ready or installed stays offered
        self._result = result
        if self._phase in (Phase.IDLE, Phase.AVAILABLE):
            self._phase = Phase.AVAILABLE if result.status is Status.AVAILABLE else Phase.IDLE

    def next_delay(self) -> float:
        """Seconds until the next automatic check: 24 h after a success, 1 h after a failure."""
        return CHECK_AFTER_SUCCESS_S if self._last_check_ok else CHECK_AFTER_FAILURE_S

    def set_auto(self, enabled: bool) -> None:
        self._save(replace(self._choices, auto=enabled))

    def skip(self, version: str) -> None:
        self._save(replace(self._choices, skipped=version))

    def stop_skipping(self) -> None:
        self._save(replace(self._choices, skipped=None))

    def server_seen(self) -> str | None:
        """The newest backend version a server answer named, as saved by an earlier run or this one."""
        with self._lock:
            return self._choices.server

    def remember_server(self, version: str) -> None:
        """Keep `version` as the newest backend version seen; it survives a restart of the app."""
        self._save(replace(self._choices, server=version))

    def _save(self, choices: Choices) -> None:
        with self._lock:
            self._choices = choices
        self._setup.store.save(choices)
        self._emit()

    def _remove_old_downloads(self) -> None:
        """Delete the downloads of older offers. The checked offer, and the offer being downloaded or ready, keep their
        zip and `.part`. Keeping and deleting happen under the lock, so no download starts between the two."""
        with self._lock:
            remove_old_downloads(self._setup.cache_dir / UPDATES_DIRNAME, self._kept_names_locked())

    def _kept_names_locked(self) -> frozenset[str]:
        offers = [self._result.offer if self._result else None]
        if self._phase in _WITH_OFFER:
            offers.append(self._offer)
        names: set[str] = set()
        for offer in offers:
            if offer is not None:
                zip_name = self._zip_path(offer).name
                names.update({zip_name, f"{zip_name}.part"})
        return frozenset(names)

    def start_download(self, on_done: Callable[[Reason | None], None] | None = None) -> bool:
        """Download the offered zip in the background. False unless one is offered and none runs.

        A build that cannot check downloads (no BLAKE3) refuses here, before any byte is fetched, with NO_BLAKE3.
        """
        refused = False
        with self._lock:
            offer = self._result.offer if self._result else None
            if self._phase is not Phase.AVAILABLE or offer is None:
                return False
            if not blake3_available():
                self._failure = Reason.NO_BLAKE3
                refused = True
            else:
                self._phase, self._percent, self._failure, self._offer = Phase.DOWNLOADING, 0, None, offer
                plan = DownloadPlan(offer, self._zip_path(offer), f"Renar/{self._setup.current}")
                self._job = DownloadJob(plan, self._setup.clock)
                job = self._job
        if refused:
            self._emit()
            return False
        job.on_percent = self._set_percent
        job.start(lambda reason: self._finished(reason, on_done))
        self._emit()
        return True

    def _zip_path(self, offer: Offer) -> Path:
        return self._setup.cache_dir / UPDATES_DIRNAME / f"{DOWNLOAD_PREFIX}{offer.zip.name}"

    def _finished(self, reason: Reason | None, on_done: Callable[[Reason | None], None] | None) -> None:
        with self._lock:
            self._phase = Phase.READY if reason is None else Phase.AVAILABLE
            self._failure, self._percent = reason, 100 if reason is None else 0
        self._emit()
        if on_done is not None:
            on_done(reason)

    def _set_percent(self, percent: int) -> None:
        with self._lock:
            if percent == self._percent:
                return
            self._percent = percent
        self._emit()

    def is_busy(self) -> bool:
        """Whether the app has work in flight, so that a restart asked for now should wait for the close."""
        return bool(self._setup.busy())

    def request_install_on_close(self) -> None:
        """ "Update and restart" while busy: the restart waits until the app is closed, and the banner says so."""
        with self._lock:
            self._install_on_close = True
        self._emit()

    def old_copy(self) -> OldCopy | None:
        """An older all-users copy in another folder, as the registry names it (Settings offers its removal)."""
        return registration.other_copy(self._setup.install_dir, self._setup.current)

    def remove_old_copy(self) -> RemoveResult:
        """Run the old copy's uninstaller with administrator rights and report how it went."""
        old = self.old_copy()
        if old is None:
            return RemoveResult(RemovalProblem.NOT_FOUND)
        return remove(old, self._setup.run_elevated)

    def install_now(self) -> InstallProblem | None:
        """Start the helper for the verified zip and move to INSTALLING. Returns why it could not, or None.

        The caller closes the app afterwards; the helper waits until the folder is free.
        """
        with self._lock:
            if self._phase is Phase.INSTALLING:
                return InstallProblem.IN_PROGRESS  # already claimed: only the first call closes the window
            offer = self._offer if self._phase is Phase.READY else None
            if offer is None:
                return InstallProblem.NOT_READY
            # claimed under the lock: a second call (a second close, a click during the copy) finds INSTALLING and stops
            self._phase = Phase.INSTALLING
        self._emit()
        started = False
        try:
            problem = self._start_helper(offer)
            started = problem is None
            return problem
        finally:
            if not started:
                self._release_install()

    def _start_helper(self, offer: Offer) -> InstallProblem | None:
        """Start the helper for `offer`'s zip; the problem when it cannot be started, else None. The pending marker is
        written first, so a helper that dies before it records anything is named at the next start."""
        updates = self._setup.cache_dir / UPDATES_DIRNAME
        mark_pending_install(updates, offer.release.version, self._setup.current)
        try:
            self._install(self._setup.install_dir, self._zip_path(offer), offer.blake3_hex)
        except PermissionError:
            clear_pending_install(updates)
            _log.error("the administrator prompt for update %s was refused", offer.release.version)
            return InstallProblem.NO_PERMISSION
        except OSError as exc:
            clear_pending_install(updates)
            _log.error("could not start the update helper: %s", exc, exc_info=True)
            return InstallProblem.START_FAILED
        with self._lock:
            self._install_on_close = False  # the restart has started: no restart waits for the close any more
        return None

    def _release_install(self) -> None:
        """The helper did not start: the verified download is ready for the restart again."""
        with self._lock:
            self._phase = Phase.READY
        self._emit()

    def cancel_download(self) -> None:
        """ "Cancel" on a running download: it stops at its next chunk and the update is offered again. Signals only, so
        a click never waits for the transfer thread."""
        if self._job is not None:
            self._job.cancel()

    def on_app_exit(self) -> None:
        """Called as the app closes: starts a pending restart, then stops a running download, waiting briefly for it."""
        if self._install_on_close and self.snapshot().phase is Phase.READY:
            problem = self.install_now()
            if problem in (InstallProblem.NO_PERMISSION, InstallProblem.START_FAILED):
                self._record_missed_install(problem)
        if self._job is not None:
            self._job.cancel()
            self._job.wait_stopped()

    def _record_missed_install(self, problem: InstallProblem) -> None:
        """The app is closing, so nothing can show the failure now: the next start's banner names the version."""
        with self._lock:
            offer = self._offer
        if offer is None:
            return
        code = EXIT_REFUSED if problem is InstallProblem.NO_PERMISSION else EXIT_FAILED
        record_not_installed(self._setup.cache_dir / UPDATES_DIRNAME, offer.release.version, code)
