#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/09 21:52:53.996038
Revised: 2026/11/25 09:43:59.489643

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
    except AttributeError, ValueError:
        return None  # is_newer() logs it, with the other version beside it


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


def usable_release(release: dict | None, current: str) -> dict | None:
    """`release` when it is newer than `current` and carries all a download
    needs, else None (a malformed one is logged)."""
    if not release or not is_newer(release.get("version", ""), current):
        return None
    size, sha = release.get("size_bytes"), release.get("sha256")
    if not isinstance(size, int) or not isinstance(sha, str) or not release.get("download_url"):
        _log.error("the server's release %s is malformed; ignoring it", release.get("version"))
        return None
    return release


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

    def serves(self, cache_dir: Path, current_version: str, abi: str) -> bool:
        """Whether this controller is the one for that installed app."""
        return (self._dir, self._current, self._abi) == (Path(cache_dir) / UPDATES_DIRNAME, current_version, abi)

    @property
    def platform_name(self) -> str:
        return f"android-{self._abi}"

    def snapshot(self) -> Snapshot:
        with self._lock:
            return Snapshot(self._state, self._current, self._release, self._percent, self._apk_path)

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
        newer = usable_release(release, self._current)
        # A verified download left by an earlier run goes straight to READY.
        on_disk = self._verified_file(newer) if newer else None
        with self._lock:
            self._checked_at = self._clock()
            if self._state is State.DOWNLOADING:
                # the download running is for this release; the next check
                # after it ends picks up whatever is newer by then
                return self._release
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
        try:
            intact = self._fetch(release, part)
            if intact:
                part.replace(final)
        except Exception:
            # whatever it was, the state must leave DOWNLOADING: nothing else
            # would, and the Update button would stay a spinner until restart
            _log.exception("downloading update %s failed", release["version"])
            return self._give_up(part, DownloadResult.FAILED)
        if not intact:
            return self._give_up(part, DownloadResult.DAMAGED)
        _log.info("update %s downloaded and verified at %s", release["version"], final)
        with self._lock:
            self._state, self._percent, self._apk_path = State.READY, 100, final
        self._emit()
        return DownloadResult.OK

    def _fetch(self, release: dict, part: Path) -> bool:
        """Stream the APK into `part`; whether its size and SHA-256 are the
        announced ones. Stops at the first byte past the announced size."""
        expected, sha, written = release["size_bytes"], hashlib.sha256(), 0
        self._dir.mkdir(parents=True, exist_ok=True)
        url = self._api.app_release_download_url(release)
        with self._client_factory() as client, client.stream("GET", url) as response, part.open("wb") as out:
            response.raise_for_status()
            for chunk in response.iter_bytes(_CHUNK):
                out.write(chunk)
                sha.update(chunk)
                written += len(chunk)
                if written > expected:
                    break
                self._set_percent(min(99, written * 100 // max(expected, 1)))
        intact = written == expected and sha.hexdigest() == release["sha256"]
        if not intact:
            _log.error(
                "downloaded update %s is damaged: %d of %d bytes, sha256 %s (expected %s)",
                release["version"],
                written,
                expected,
                sha.hexdigest(),
                release["sha256"],
            )
        return intact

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
        """Delete every file in ``updates/`` except the newest release's APK,
        so old downloads don't pile up. Does nothing until a check succeeded:
        offline, no release is known, and the verified APK waiting to be
        installed would go too."""
        with self._lock:
            if self._checked_at is None:
                return
            keep = self._files_in_use()
        if not self._dir.is_dir():
            return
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
        return {apk, f"{apk}.part"} if self._state is State.DOWNLOADING else {apk}


def update_supported(is_android: bool, channel: str) -> bool:
    """Only sideloaded APK builds on Android update themselves."""
    return is_android and channel == "apk"


_controller: UpdateController | None = None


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
        _controller = UpdateController(api, cache_dir, current_version, abi)
    return _controller


def controller() -> UpdateController | None:
    return _controller
