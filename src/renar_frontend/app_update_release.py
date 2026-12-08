#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 23:40:00.000000
Revised: 2026/12/08 21:13:55.930332

The checks an update's release must pass, with no state and no network: which
ABI a device takes, whether a release is newer than the running app, and
whether a file is the signed release (SHA-256 and the release signature).
`app_update.py` decides with them; `app_update_download.py` streams the bytes.
"""

import enum
import hashlib
import logging
from pathlib import Path
from urllib.parse import urlsplit

from update_signature import SignatureError, check_file, check_statement, new_blake2b

_log = logging.getLogger(__name__)

# platform.machine() on Android → the ABI the build command publishes for it.
# armv8l is a 32-bit userland on a 64-bit CPU, so it runs armeabi-v7a.
_ABI_BY_MACHINE = {
    "aarch64": "arm64-v8a",
    "armv7l": "armeabi-v7a",
    "armv8l": "armeabi-v7a",
    "x86_64": "x86_64",
}

# Bytes read per step when a file is hashed or streamed.
FILE_CHUNK = 64 * 1024

# The largest release the updater will download (the spec's 200 MiB cap).
MAX_RELEASE_BYTES = 200 * 1024 * 1024


class ReleaseRefusal(enum.StrEnum):
    """Why a newer release is not offered. The controller maps each one to the notice the Profile tile shows."""

    MALFORMED = "malformed"  # the server's answer lacks a field a download needs
    TOO_LARGE = "too_large"  # bigger than MAX_RELEASE_BYTES
    NOT_HTTPS = "not_https"  # an absolute download address that isn't https


def _sha256_of(path: Path) -> str:
    """SHA-256 of a file, read in chunks: an APK is tens of megabytes and must never be held in memory whole."""
    return _digests_of(path)[0]


def _digests_of(path: Path) -> tuple[str, bytes]:
    """SHA-256 (hex) and BLAKE2b-512 (what the release signature covers) of a
    file, in one chunked pass."""
    sha, blake2b = hashlib.sha256(), new_blake2b()
    with path.open("rb") as f:
        while chunk := f.read(FILE_CHUNK):
            sha.update(chunk)
            blake2b.update(chunk)
    return sha.hexdigest(), blake2b.digest()


def signature_problem(release: dict, abi: str) -> str | None:
    """Why `release` can't be offered on `abi`: no signature, or one that isn't
    a release key's statement of this version, file and BLAKE3 hash. None when
    it is signed."""
    text, blake3_hex = release.get("signature"), release.get("blake3")
    if not isinstance(text, str) or not isinstance(blake3_hex, str):
        return "the server sent no release signature"
    try:
        check_statement(text, release["version"], apk_filename(release["version"], abi), blake3_hex)
    except SignatureError as exc:
        return str(exc)
    return None


class Verdict(enum.StrEnum):
    """What a downloaded file is, as far as the release can tell."""

    INTACT = "intact"  # the SHA-256 and the release signature both hold
    DAMAGED = "damaged"  # the SHA-256 differs from the release's
    UNSIGNED = "unsigned"  # the bytes match the release's SHA-256, but no release key signed them


def file_verdict(release: dict, path: Path, abi: str) -> tuple[Verdict, str | None]:
    """The verdict on the file at `path`, with the reason when it isn't intact.

    The SHA-256 is checked first, then the release signature over the bytes'
    BLAKE2b-512 hash (so no BLAKE3 is needed on the device).
    """
    sha, blake2b = _digests_of(path)
    if sha != release["sha256"]:
        return Verdict.DAMAGED, f"sha256 {sha} (expected {release['sha256']})"
    version = release["version"]
    try:
        sig, key = check_statement(release["signature"], version, apk_filename(version, abi), release["blake3"])
        check_file(sig, key, blake2b)
    except SignatureError as exc:
        return Verdict.UNSIGNED, str(exc)
    return Verdict.INTACT, None


def file_problem(release: dict, path: Path, abi: str) -> str | None:
    """Why the file at `path` isn't the release's signed APK, or None (see `file_verdict`)."""
    return file_verdict(release, path, abi)[1]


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


def refusal_of(release: dict) -> ReleaseRefusal | None:
    """Why a release that is newer than the running app must not be downloaded, or None when it may be."""
    size, sha, url = release.get("size_bytes"), release.get("sha256"), release.get("download_url")
    if not isinstance(size, int) or not isinstance(sha, str) or not isinstance(url, str) or not url:
        return ReleaseRefusal.MALFORMED
    if size > MAX_RELEASE_BYTES:
        return ReleaseRefusal.TOO_LARGE
    if _is_plain_or_other_scheme(url):
        return ReleaseRefusal.NOT_HTTPS
    if not urlsplit(url).scheme and not _is_backend_path(url):
        return ReleaseRefusal.MALFORMED
    return None


def _is_backend_path(url: str) -> bool:
    """A path on the backend's own address: starts with one `/`, so `_full_url` joins it. `//host/...` is not one."""
    return url.startswith("/") and not url.startswith("//")


def _is_plain_or_other_scheme(url: str) -> bool:
    """True for an absolute address whose scheme is not https. A path relative to the backend (no scheme) is
    fetched from the backend's own address, which a built copy takes only as https."""
    scheme = urlsplit(url).scheme
    return bool(scheme) and scheme != "https"


def usable_release(release: dict | None, current: str) -> dict | None:
    """`release` when it is newer than `current` and may be downloaded, else None.

    A refused release is logged at ERROR with its reason (see `refusal_of`).
    """
    if not release or not is_newer(release.get("version", ""), current):
        return None
    refusal = refusal_of(release)
    if refusal is None:
        return release
    _log.error("release %s not offered: %s", release.get("version"), refusal)
    return None
