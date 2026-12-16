#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:08:39.448997
Revised: 2026/12/14 04:39:57.384241

The checks on a downloaded desktop zip: its BLAKE3 hash against the `.b3`, and the release signature over its
BLAKE2b-512 hash (both read in one pass). The statement itself was checked before the download (`check.py`).

BLAKE3 needs the `blake3` package. It is not in the Android build (no wheel), so it is imported here only; a build
without it refuses the update with `Problem.NO_BLAKE3` and says so in the log.
"""

import enum
import importlib.util
from pathlib import Path

from update.check import Offer
from update_signature import SignatureError, check_file, check_statement, new_blake2b

_CHUNK = 64 * 1024


class Problem(enum.StrEnum):
    DAMAGED = "damaged"  # the BLAKE3 hash differs from the release's .b3
    UNSIGNED = "unsigned"  # the bytes are the release's hash, but the release key's signature doesn't hold
    NO_BLAKE3 = "no_blake3"  # this build has no blake3 package, so nothing can be verified


def blake3_available() -> bool:
    """Whether this build can check a download at all; checked before any byte is fetched."""
    return importlib.util.find_spec("blake3") is not None


def file_digests(path: Path) -> tuple[str, bytes]:
    """BLAKE3 (lowercase hex) and BLAKE2b-512 (what the release signature covers) of a file, in one chunked pass."""
    b3, b2 = _blake3_module().blake3(), new_blake2b()
    with path.open("rb") as f:
        while chunk := f.read(_CHUNK):
            b3.update(chunk)
            b2.update(chunk)
    return b3.hexdigest(), b2.digest()


def _blake3_module():
    """The blake3 package, imported here so that a build without it fails at the check, not at import."""
    try:
        import blake3
    except ImportError as exc:
        raise ImportError("this build has no blake3 package") from exc
    return blake3


def verify_file(path: Path, offer: Offer) -> tuple[Problem | None, str]:
    """The problem with the file at `path` and its words for the log; (None, "") when it is the signed zip."""
    try:
        blake3_hex, blake2b = file_digests(path)
    except ImportError as exc:
        return Problem.NO_BLAKE3, str(exc)
    if blake3_hex != offer.blake3_hex:
        return Problem.DAMAGED, f"blake3 {blake3_hex} (expected {offer.blake3_hex})"
    try:
        sig, key = check_statement(offer.minisig, offer.release.version, offer.zip.name, blake3_hex)
        check_file(sig, key, blake2b)
    except SignatureError as exc:
        return Problem.UNSIGNED, str(exc)
    return None, ""


def blake3_of_file(path: Path) -> str:
    """The BLAKE3 of a file (the helper compares it with the hash it was given)."""
    return file_digests(path)[0]


def blake3_of_bytes(data: bytes) -> str:
    """The BLAKE3 (lowercase hex) of bytes already in memory: the helper hashes the bytes it extracts."""
    return _blake3_module().blake3(data).hexdigest()
