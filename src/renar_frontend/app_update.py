#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/09 21:52:53.996038
Revised: 2026/12/14 01:35:07.169147

In-app updates for sideloaded Android builds (no Flet controls here, so all of
it is unit testable; the Profile tile and the startup SnackBar render what
this module decides).

Flow: ``UpdateController.check()`` asks the backend for the newest APK for
this device's ABI (``GET /app-releases/latest``); when it is newer than the
running version, ``start_download()`` streams it into the app cache's
``updates/`` folder on a background thread, verifying size, SHA-256 and the
release signature over its BLAKE2b-512 hash (stdlib ``hashlib``: there is no
blake3 wheel for Android; see app_update_release.file_problem). The view then hands the
verified file to the native ``ApkInstaller`` service and maps its answer with
``install_outcome()``.

Only ``apk`` builds on Android ever check: Google Play policy forbids a Play
(``aab``) install from updating itself outside Play. The Windows, Linux, macOS
and web builds have no in-app updater of this module. The desktop copies
update through ``update/`` (the desktop updater, docs/design-decisions.md).
"""

import enum
import logging
import platform as _platform
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import httpx

from api_client import new_http_client
from app_update_download import (
    DownloadCancelled,
    Downloader,
    DownloadNotHttps,
    DownloadSetup,
    DownloadTimedOut,
    DownloadTooLarge,
)
from app_update_release import (
    ReleaseRefusal,
    Verdict,
    abi_for_machine,
    apk_filename,
    file_problem,
    is_newer,
    refusal_of,
    signature_problem,
    usable_release,
)

_log = logging.getLogger(__name__)

CHECK_TTL_SECONDS = 600
# How long cancel() waits for a download thread that is inside a socket read.
_CANCEL_WAIT_S = 2.0
UPDATES_DIRNAME = "updates"


class State(enum.StrEnum):
    IDLE = "idle"  # no newer version known
    AVAILABLE = "available"  # newer version known, not downloaded
    DOWNLOADING = "downloading"
    READY = "ready"  # verified APK on disk, waiting for the installer


class DownloadResult(enum.StrEnum):
    OK = "ok"
    DAMAGED = "damaged"  # size or SHA-256 mismatch
    UNSIGNED = "unsigned"  # the bytes are the release's, but no release key signed them
    FAILED = "failed"  # network error, HTTP error, full disk
    CANCELLED = "cancelled"  # the app closed while the download ran
    TIMED_OUT = "timed_out"  # still running after the 30-minute limit
    TOO_LARGE = "too_large"  # announced bigger than the 200 MiB limit
    NOT_HTTPS = "not_https"  # the link, or a redirect it led to, isn't https


class Notice(enum.StrEnum):
    """A standing message for the Profile update line, with nothing to download."""

    RELEASE_TOO_LARGE = "release_too_large"  # a newer release exists, over the size limit
    RELEASE_NOT_HTTPS = "release_not_https"  # a newer release's download link isn't https
    CHECK_FAILED = "check_failed"  # the last check failed and no release is known


class InstallOutcome(enum.StrEnum):
    STARTED = "started"  # Android's install dialog is open
    NEEDS_PERMISSION = "needs_permission"  # "Install unknown apps" screen opened
    ERROR = "error"


def install_outcome(raw: object) -> tuple[InstallOutcome, str | None]:
    """Map the native installer's answer (``started`` / ``needs_permission`` /
    ``error:<message>``) to an outcome plus the native message, if any."""
    text = str(raw or "")
    if text == "started":
        return InstallOutcome.STARTED, None
    if text == "needs_permission":
        return InstallOutcome.NEEDS_PERMISSION, None
    message = text.removeprefix("error:") or "no answer from the native installer"
    _log.error("APK installer failed: %s", message)
    return InstallOutcome.ERROR, message


@dataclass(frozen=True)
class Snapshot:
    state: State
    current_version: str
    release: dict | None = None
    percent: int = 0
    apk_path: Path | None = None
    notice: Notice | None = None


@dataclass(frozen=True)
class UpdateTarget:
    """Where an update goes: the `cache_dir` the APK is kept in, the running `current_version`, and the CPU `abi`."""

    cache_dir: Path
    current_version: str
    abi: str


@dataclass(frozen=True)
class Transport:
    """How the controller talks and keeps time: the HTTP client factory (None for the real one) and the clock."""

    client_factory: Callable[[], httpx.Client] | None = None
    clock: Callable[[], float] = time.monotonic


class UpdateController:
    """One per app run, so a download keeps going when Profile is left and
    shows its live progress when Profile is opened again."""

    def __init__(self, api, target: UpdateTarget, transport: Transport | None = None):
        transport = transport or Transport()
        self._api = api
        self._dir = Path(target.cache_dir) / UPDATES_DIRNAME
        self._current = target.current_version
        self._abi = target.abi
        self._client_factory = transport.client_factory or (lambda: new_http_client(timeout=60, follow_redirects=True))
        self._clock = transport.clock
        self._lock = threading.Lock()
        # one delivery at a time: each snapshot is read inside it, so a
        # listener never receives an older state after a newer one
        self._emit_lock = threading.RLock()
        self._listeners: list[Callable[[Snapshot], None]] = []
        self._release: dict | None = None
        self._checked_at: float | None = None  # the last check, successful or not: sets the cache's age
        self._checked_ok = False  # a check has succeeded: cleanup() may then delete the other files
        self._state = State.IDLE
        self._percent = 0
        self._apk_path: Path | None = None
        self._notice: Notice | None = None
        self._cancel = threading.Event()  # set by cancel(); each download gets a fresh one
        self._worker: threading.Thread | None = None

    def serves(self, cache_dir: Path, current_version: str, abi: str) -> bool:
        """Whether this controller is the one for that installed app."""
        return (self._dir, self._current, self._abi) == (Path(cache_dir) / UPDATES_DIRNAME, current_version, abi)

    @property
    def platform_name(self) -> str:
        return f"android-{self._abi}"

    def snapshot(self) -> Snapshot:
        with self._lock:
            return Snapshot(self._state, self._current, self._release, self._percent, self._apk_path, self._notice)

    def subscribe(self, listener: Callable[[Snapshot], None]) -> None:
        with self._lock:
            self._listeners.append(listener)

    def reattach(self, api) -> None:
        """Serve a new session of the same run: the old one's screens are gone,
        a download in progress goes on."""
        with self._lock:
            self._api = api
            self._listeners.clear()

    def unsubscribe(self, listener: Callable[[Snapshot], None]) -> None:
        with self._lock:
            if listener in self._listeners:
                self._listeners.remove(listener)

    def _emit(self) -> None:
        with self._emit_lock:
            snap = self.snapshot()
            with self._lock:
                listeners = list(self._listeners)
            for listener in listeners:
                try:
                    listener(snap)
                except Exception:
                    _log.exception("update listener failed")

    def check(self) -> dict | None:
        """The newest release, asked of the backend at most once per 10 minutes (see `check_now` to ask now).

        Returns the release when it is newer than the running version, else None.
        """
        with self._lock:
            fresh = self._checked_at is not None and self._clock() - self._checked_at < CHECK_TTL_SECONDS
            if fresh:
                return self._release
        return self.check_now()

    def check_now(self) -> dict | None:
        """Ask the backend for the newest release at once, whatever the cache holds.

        A failure (network, 5xx) is logged at WARNING and leaves the last known state: a background check isn't worth an
        error popup.
        """
        try:
            release = self._api.latest_app_release(self.platform_name)
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            _log.warning("update check for %s failed (status %s): %s", self.platform_name, status, exc)
            return self._record_failure()
        notice = self._notice_for(release)
        newer = usable_release(release, self._current)
        problem = signature_problem(newer, self._abi) if newer else None
        if problem:
            _log.warning("update %s for %s not offered: %s", newer["version"], self.platform_name, problem)
            newer = None
        recorded = self._record_release(newer, notice)
        self.cleanup()  # the check has named the newest release: the downloads of older ones go now
        return recorded

    def _notice_for(self, release: dict | None) -> Notice | None:
        """The notice for a newer release that may not be offered, or None."""
        if not release or not is_newer(release.get("version", ""), self._current):
            return None
        refusal = refusal_of(release)
        return _NOTICE_BY_REFUSAL.get(refusal) if refusal else None

    def _record_failure(self) -> dict | None:
        """Keep a failed check's time, so the next 10 minutes of Profile opens use the cache instead of the backend,
        and show CHECK_FAILED when no release is known. The known release and state stay as they were."""
        with self._lock:
            self._checked_at = self._clock()
            self._notice = Notice.CHECK_FAILED
            release = self._release
        self._emit()
        return release

    def _record_release(self, newer: dict | None, notice: Notice | None = None) -> dict | None:
        """Keep what a check found: the release, and READY when a verified download from an earlier run is on disk."""
        on_disk = self._verified_file(newer) if newer else None
        with self._lock:
            self._checked_at = self._clock()
            self._checked_ok = True
            if self._state is State.DOWNLOADING:
                # the download running is for this release; the next check
                # after it ends picks up whatever is newer by then
                return self._release
            self._release = newer
            self._state = State.READY if on_disk else State.AVAILABLE if newer else State.IDLE
            self._percent = 100 if on_disk else 0
            self._apk_path = on_disk
            self._notice = notice
        self._emit()
        return newer

    def _verified_file(self, release: dict) -> Path | None:
        path = self._dir / apk_filename(release["version"], self._abi)
        try:
            if not path.is_file() or path.stat().st_size != int(release["size_bytes"]):
                return None
            problem = file_problem(release, path, self._abi)
        except OSError:
            _log.warning("could not read earlier update download %s", path, exc_info=True)
            return None
        if problem:
            _log.warning("earlier update download %s is not the signed release: %s", path, problem)
            return None
        return path

    def start_download(self, on_done: Callable[[DownloadResult], None] | None = None) -> bool:
        """Download the available release on a background thread.

        Returns False (and does nothing) unless an update is available and no
        download is already running, so a second tap is a no-op.
        """
        with self._lock:
            if self._state != State.AVAILABLE or self._release is None:
                return False
            self._state = State.DOWNLOADING
            self._percent = 0
            release = self._release
            self._cancel = threading.Event()
        self._emit()

        cancel = self._cancel

        def run():
            result = self._download(release, cancel)
            if on_done is not None:
                try:
                    on_done(result)
                except Exception:
                    _log.exception("update download callback failed")

        self._worker = threading.Thread(target=run, name="renar-update-download", daemon=True)
        self._worker.start()
        return True

    def cancel(self) -> None:
        """The app is closing: stop a running download, and wait briefly for it to stop.

        The download stops at its next chunk and keeps its `.part` file, so the next Update asks only for the
        missing bytes (`app_update_download`, HTTP Range); `cleanup()` keeps the current release's `.part` at the
        next start too. Does nothing when no download runs.
        """
        worker = self._worker
        if worker is None or not worker.is_alive():
            return
        self._cancel.set()
        worker.join(_CANCEL_WAIT_S)

    def _part_of(self, release: dict) -> Path:
        final = self._dir / apk_filename(release["version"], self._abi)
        return final.with_name(final.name + ".part")

    def _download(self, release: dict, cancel: threading.Event) -> DownloadResult:
        final = self._dir / apk_filename(release["version"], self._abi)
        part = self._part_of(release)
        try:
            setup = DownloadSetup(self._client_factory, self._abi, self._clock)
            verdict = Downloader(self._api, setup).fetch(release, part, cancel, self._set_percent)
            if verdict is Verdict.INTACT:
                part.replace(final)
        except Exception as exc:
            return self._stopped(release, part, exc)
        if verdict is not Verdict.INTACT:
            return self._give_up(part, _RESULT_BY_VERDICT[verdict])
        _log.info("update %s downloaded and verified at %s", release["version"], final)
        with self._lock:
            self._state, self._percent, self._apk_path = State.READY, 100, final
        self._emit()
        return DownloadResult.OK

    def _stopped(self, release: dict, part: Path, exc: Exception) -> DownloadResult:
        """A download that raised: log why, and go back to AVAILABLE with the result that says why."""
        # whatever it was, the state must leave DOWNLOADING: nothing else
        # would, and the Update button would stay a spinner until restart
        if isinstance(exc, DownloadCancelled):
            _log.info("update %s download stopped (the app is closing); %s kept for resuming", release["version"], part)
            return self._back_to_available(DownloadResult.CANCELLED)
        if isinstance(exc, DownloadTimedOut):
            _log.warning("update %s download stopped: %s; %s kept for resuming", release["version"], exc, part)
            return self._back_to_available(DownloadResult.TIMED_OUT)
        if isinstance(exc, DownloadTooLarge):
            _log.error("update %s not downloaded: %s", release["version"], exc)
            return self._back_to_available(DownloadResult.TOO_LARGE)
        if isinstance(exc, DownloadNotHttps):
            _log.error("update %s not downloaded: %s", release["version"], exc)
            return self._back_to_available(DownloadResult.NOT_HTTPS)
        # the .part is kept: the next Update asks only for the bytes it lacks
        _log.error("downloading update %s failed; %s kept for resuming", release["version"], part, exc_info=exc)
        return self._back_to_available(DownloadResult.FAILED)

    def _set_percent(self, percent: int) -> None:
        with self._lock:
            if percent == self._percent:
                return
            self._percent = percent
        self._emit()

    def _give_up(self, part: Path, result: DownloadResult) -> DownloadResult:
        try:
            part.unlink(missing_ok=True)
        except OSError:
            _log.warning("could not delete the unfinished download %s", part, exc_info=True)
        return self._back_to_available(result)

    def _back_to_available(self, result: DownloadResult) -> DownloadResult:
        with self._lock:
            self._state, self._percent, self._apk_path = State.AVAILABLE, 0, None
        self._emit()
        return result

    def cleanup(self) -> None:
        """Delete every file in ``updates/`` except the newest release's APK and
        its unfinished ``.part`` (resumed by the next Update), so old downloads
        don't pile up. Does nothing until a check succeeded:
        offline, no release is known, and the verified APK waiting to be
        installed would go too."""
        # The keep list and the deletions happen under the lock: a download started in between (start_download takes
        # the same lock) can never have its .part listed here and deleted.
        with self._lock:
            if not self._checked_ok or not self._dir.is_dir():
                return
            keep = self._files_in_use()
            for path in self._dir.iterdir():
                if path.name in keep:
                    continue
                try:
                    path.unlink()
                except OSError:
                    _log.warning("could not delete old update file %s", path, exc_info=True)

    def _files_in_use(self) -> set[str]:
        if self._release is None:
            return set()
        apk = apk_filename(self._release["version"], self._abi)
        return {apk, f"{apk}.part"}


def update_supported(platform: str, channel: str) -> bool:
    """Only sideloaded APK builds on Android (`platform` "android") update themselves."""
    return platform == "android" and channel == "apk"


_RESULT_BY_VERDICT = {Verdict.DAMAGED: DownloadResult.DAMAGED, Verdict.UNSIGNED: DownloadResult.UNSIGNED}

_NOTICE_BY_REFUSAL = {
    ReleaseRefusal.TOO_LARGE: Notice.RELEASE_TOO_LARGE,
    ReleaseRefusal.NOT_HTTPS: Notice.RELEASE_NOT_HTTPS,
}

_controller: UpdateController | None = None


# Size reason: over the limits until BACKLOG B67 splits it.
def init_controller(api, cache_dir: Path, current_version: str, machine: str | None = None) -> UpdateController | None:
    """The run's controller; None (and a WARNING) on an unknown ABI.

    Android reopens the app in the process it kept: the second call keeps the
    controller, so it can't delete the file the first one is downloading.
    """
    global _controller
    machine = machine if machine is not None else _platform.machine()
    abi = abi_for_machine(machine)
    if abi is None:
        _log.warning("no update channel for CPU %r; in-app updates disabled", machine)
        _controller = None
        return None
    if _controller is not None and _controller.serves(cache_dir, current_version, abi):
        _controller.reattach(api)
    else:
        _controller = UpdateController(api, UpdateTarget(cache_dir, current_version, abi))
    return _controller


def controller() -> UpdateController | None:
    return _controller
