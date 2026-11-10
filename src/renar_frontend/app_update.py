#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/09 21:52:53.996038
Revised: 2026/11/09 23:36:49.161539

In-app updates for sideloaded Android builds (no Flet controls here, so all of
it is unit testable; the Profile tile and the startup SnackBar render what
this module decides).

Flow: ``UpdateController.check()`` asks the backend for the newest APK for
this device's ABI (``GET /app-releases/latest``); when it is newer than the
running version, ``start_download()`` streams it into the app cache's
``updates/`` folder on a background thread, verifying size and SHA-256 (stdlib
``hashlib``: there is no blake3 wheel for Android). The view then hands the
verified file to the native ``ApkInstaller`` service and maps its answer with
``install_outcome()``.

Only ``apk`` builds on Android ever check: Google Play policy forbids a Play
(``aab``) install from updating itself outside Play, and the other targets
aren't shipped to users.
"""

import enum
import hashlib
import logging
import platform as _platform
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import httpx

_log = logging.getLogger(__name__)

# platform.machine() on Android → the ABI the build command publishes for it.
# armv8l is a 32-bit userland on a 64-bit CPU, so it runs armeabi-v7a.
_ABI_BY_MACHINE = {
    "aarch64": "arm64-v8a",
    "armv7l": "armeabi-v7a",
    "armv8l": "armeabi-v7a",
    "x86_64": "x86_64",
}
CHECK_TTL_SECONDS = 600
_CHUNK = 64 * 1024
UPDATES_DIRNAME = "updates"


def abi_for_machine(machine: str) -> str | None:
    return _ABI_BY_MACHINE.get(machine.lower())


def _version_tuple(version: str) -> tuple[int, ...] | None:
    try:
        return tuple(int(part) for part in version.split("."))
    except (AttributeError, ValueError):
        return None


def is_newer(candidate: str, current: str) -> bool:
    """True when ``candidate`` is a higher x.y.z than ``current``, compared as
    integers (``0.10.0`` > ``0.9.9``). Unparseable versions never count."""
    a, b = _version_tuple(candidate), _version_tuple(current)
    if a is None or b is None:
        _log.warning("cannot compare app versions %r and %r", candidate, current)
        return False
    return a > b


def apk_filename(version: str, abi: str) -> str:
    return f"renar-{version}-{abi}.apk"


class State(enum.StrEnum):
    IDLE = "idle"  # no newer version known
    AVAILABLE = "available"  # newer version known, not downloaded
    DOWNLOADING = "downloading"
    READY = "ready"  # verified APK on disk, waiting for the installer


class DownloadResult(enum.StrEnum):
    OK = "ok"
    DAMAGED = "damaged"  # size or SHA-256 mismatch
    FAILED = "failed"  # network error, HTTP error, full disk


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


class UpdateController:
    """One per app run, so a download keeps going when Profile is left and
    shows its live progress when Profile is opened again."""

    def __init__(
        self,
        api,
        cache_dir: Path,
        current_version: str,
        abi: str,
        client_factory: Callable[[], httpx.Client] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._api = api
        self._dir = Path(cache_dir) / UPDATES_DIRNAME
        self._current = current_version
        self._abi = abi
        self._client_factory = client_factory or (lambda: httpx.Client(timeout=60, follow_redirects=True))
        self._clock = clock
        self._lock = threading.Lock()
        self._listeners: list[Callable[[Snapshot], None]] = []
        self._release: dict | None = None
        self._checked_at: float | None = None
        self._state = State.IDLE
        self._percent = 0
        self._apk_path: Path | None = None

    @property
    def platform_name(self) -> str:
        return f"android-{self._abi}"

    def snapshot(self) -> Snapshot:
        with self._lock:
            return Snapshot(self._state, self._current, self._release, self._percent, self._apk_path)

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

    def check(self, force: bool = False) -> dict | None:
        """Ask the backend for the newest release (cached for 10 minutes).

        Returns the release when it is newer than the running version, else
        None. A failure (network, 5xx) is logged at WARNING and leaves the
        last known state: a background check isn't worth an error popup.
        """
        with self._lock:
            fresh = self._checked_at is not None and self._clock() - self._checked_at < CHECK_TTL_SECONDS
            if fresh and not force:
                return self._release
        try:
            release = self._api.latest_app_release(self.platform_name)
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            _log.warning("update check for %s failed (status %s): %s", self.platform_name, status, exc)
            return self.snapshot().release
        newer = release if release and is_newer(release.get("version", ""), self._current) else None
        # A verified download left by an earlier run goes straight to READY.
        on_disk = self._verified_file(newer) if newer else None
        with self._lock:
            self._checked_at = self._clock()
            if self._state in (State.DOWNLOADING, State.READY) and newer == self._release:
                return newer
            self._release = newer
            self._state = State.READY if on_disk else State.AVAILABLE if newer else State.IDLE
            self._percent = 100 if on_disk else 0
            self._apk_path = on_disk
        self._emit()
        return newer

    def _verified_file(self, release: dict) -> Path | None:
        path = self._dir / apk_filename(release["version"], self._abi)
        try:
            if not path.is_file() or path.stat().st_size != int(release["size_bytes"]):
                return None
            sha = hashlib.sha256()
            with path.open("rb") as f:
                while chunk := f.read(_CHUNK):
                    sha.update(chunk)
        except OSError:
            _log.warning("could not read earlier update download %s", path, exc_info=True)
            return None
        return path if sha.hexdigest() == release["sha256"] else None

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
        self._emit()

        def run():
            result = self._download(release)
            if on_done is not None:
                try:
                    on_done(result)
                except Exception:
                    _log.exception("update download callback failed")

        threading.Thread(target=run, name="renar-update-download", daemon=True).start()
        return True

    def _download(self, release: dict) -> DownloadResult:
        final = self._dir / apk_filename(release["version"], self._abi)
        part = final.with_name(final.name + ".part")
        expected_size = int(release["size_bytes"])
        url = self._api.app_release_download_url(release)
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            sha, written, last_percent = hashlib.sha256(), 0, -1
            with self._client_factory() as client, client.stream("GET", url) as response:
                response.raise_for_status()
                with part.open("wb") as out:
                    for chunk in response.iter_bytes(_CHUNK):
                        out.write(chunk)
                        sha.update(chunk)
                        written += len(chunk)
                        percent = min(99, written * 100 // max(expected_size, 1))
                        if percent != last_percent:
                            last_percent = percent
                            with self._lock:
                                self._percent = percent
                            self._emit()
        except (httpx.HTTPError, OSError):
            _log.error("downloading update %s from %s failed", release.get("version"), url, exc_info=True)
            part.unlink(missing_ok=True)
            return self._back_to_available(DownloadResult.FAILED)
        if written != expected_size or sha.hexdigest() != release["sha256"]:
            _log.error(
                "downloaded update %s is damaged: %d of %d bytes, sha256 %s (expected %s)",
                release.get("version"),
                written,
                expected_size,
                sha.hexdigest(),
                release["sha256"],
            )
            part.unlink(missing_ok=True)
            return self._back_to_available(DownloadResult.DAMAGED)
        try:
            part.replace(final)
        except OSError:
            _log.error("could not move the downloaded update into place at %s", final, exc_info=True)
            part.unlink(missing_ok=True)
            return self._back_to_available(DownloadResult.FAILED)
        _log.info("update %s downloaded and verified at %s", release["version"], final)
        with self._lock:
            self._state, self._percent, self._apk_path = State.READY, 100, final
        self._emit()
        return DownloadResult.OK

    def _back_to_available(self, result: DownloadResult) -> DownloadResult:
        with self._lock:
            self._state, self._percent, self._apk_path = State.AVAILABLE, 0, None
        self._emit()
        return result

    def cleanup(self) -> None:
        """Delete every file in ``updates/`` except the newest release's APK,
        so old downloads don't pile up."""
        keep = None
        release = self.snapshot().release
        if release is not None:
            keep = apk_filename(release["version"], self._abi)
        if not self._dir.is_dir():
            return
        for path in self._dir.iterdir():
            if path.name == keep:
                continue
            try:
                path.unlink()
            except OSError:
                _log.warning("could not delete old update file %s", path, exc_info=True)


def update_supported(is_android: bool, channel: str) -> bool:
    """Only sideloaded APK builds on Android update themselves."""
    return is_android and channel == "apk"


_controller: UpdateController | None = None


def init_controller(api, cache_dir: Path, current_version: str, machine: str | None = None) -> UpdateController | None:
    """Create the run's controller; None (and a WARNING) on an unknown ABI."""
    global _controller
    machine = machine if machine is not None else _platform.machine()
    abi = abi_for_machine(machine)
    if abi is None:
        _log.warning("no update channel for CPU %r; in-app updates disabled", machine)
        _controller = None
        return None
    _controller = UpdateController(api, cache_dir, current_version, abi)
    return _controller


def controller() -> UpdateController | None:
    return _controller
