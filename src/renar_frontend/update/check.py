#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:08:26.179295
Revised: 2026/12/14 03:22:07.640273

The update decision: ask every forge at once, pick the newest release that is offered, and prove it before any binary
is downloaded (the `.b3` hash and the `.minisig` statement). No download happens here."""

import enum
import logging
from collections.abc import Iterable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass

from update import LOGGER_NAME
from update.http import Http, HttpProblem, require_https
from update.release import Asset, Release, offered, version_key
from update.source import FORGES, ReleaseSource, SourceProblem
from update.target import portable_name
from update_signature import SignatureError, check_statement

_log = logging.getLogger(LOGGER_NAME)


class Status(enum.StrEnum):
    UP_TO_DATE = "up_to_date"
    AVAILABLE = "available"
    NO_BUILD = "no_build"  # the newest release has no portable zip, .b3 or .minisig for this system
    UNSIGNED = "unsigned"  # the release's .minisig isn't a release key's statement of this file
    FAILED = "failed"  # no forge answered, or the offer could not be checked: see the reasons
    SOURCE_BUILD = "source_build"  # this copy was built from source: it never checks


@dataclass(frozen=True)
class Offer:
    """A release whose proof checked out: the zip to download, its BLAKE3 hash and the .minisig text."""

    release: Release
    zip: Asset
    blake3_hex: str
    minisig: str


@dataclass(frozen=True)
class CheckResult:
    status: Status
    offer: Offer | None = None
    reasons: tuple[str, ...] = ()
    version: str | None = None  # the newest release the forges gave, for the status line


def _ask_forges(forges: Iterable[ReleaseSource], http: Http) -> tuple[list[Release], list[str]]:
    """The releases the forges gave, and the reason each one that failed gave ("GitHub: ...")."""
    forges = list(forges)
    with ThreadPoolExecutor(max_workers=len(forges) or 1) as pool:
        futures = [(forge, pool.submit(forge.latest, http)) for forge in forges]
        outcomes = [_outcome(forge, future) for forge, future in futures]
    releases = [outcome for outcome in outcomes if isinstance(outcome, Release)]
    reasons = [outcome for outcome in outcomes if isinstance(outcome, str)]
    return releases, reasons


def _outcome(forge: ReleaseSource, future: Future) -> Release | str:
    """The release one forge gave, or the reason it gave none ("GitHub: ..."). A forge that could not be read is logged
    at DEBUG: the check's summary WARNING names the reason. Any other failure is a bug, logged at WARNING with its
    traceback. Either way one failing forge never stops the other."""
    try:
        return future.result()
    except Exception as exc:
        if isinstance(exc, SourceProblem):
            _log.debug("update check: %s failed: %s", forge.name, exc)
        else:
            _log.warning("update check: %s failed: %s", forge.name, exc, exc_info=True)
        return f"{forge.name}: {exc}"


@dataclass(frozen=True)
class Copy:
    """The copy being checked: its running version, its build's release target, and whether it is a pre-release."""

    version: str
    target: str
    prerelease: bool = False


def check(http: Http, copy: Copy, forges=FORGES) -> CheckResult:
    """The updater's verdict for `copy`: the newest release the forges offer it, proven, or why there is none."""
    releases, reasons = _ask_forges(forges, http)
    if not releases:
        return CheckResult(Status.FAILED, reasons=tuple(reasons))
    newer = [r for r in releases if offered(r, copy.version, copy.prerelease)]
    if not newer:
        return CheckResult(Status.UP_TO_DATE)
    newer.sort(key=lambda r: version_key(r.version), reverse=True)
    results = [_offer_for(release, http, copy.target) for release in newer]
    for result in results:
        if result.status is Status.AVAILABLE:
            return result
    return results[0]


def _offer_for(release: Release, http: Http, target: str) -> CheckResult:
    """The proof for one release on `target`: its zip, `.b3` and `.minisig` must exist, and the statement must hold."""
    name = portable_name(release.version, target)
    zip_asset, b3_asset, sig_asset = (release.assets.get(n) for n in (name, f"{name}.b3", f"{name}.minisig"))
    if zip_asset is None or b3_asset is None or sig_asset is None:
        return CheckResult(Status.NO_BUILD, version=release.version)
    try:
        require_https(zip_asset.url)
        blake3_hex = _blake3_of(http.get_text(b3_asset.url))
        minisig = http.get_text(sig_asset.url)
    except (HttpProblem, ValueError) as exc:
        return CheckResult(Status.FAILED, reasons=(f"{release.source}: {exc}",), version=release.version)
    try:
        check_statement(minisig, release.version, name, blake3_hex)
    except SignatureError as exc:
        _log.error("update %s not offered: %s", release.version, exc)
        return CheckResult(Status.UNSIGNED, reasons=(str(exc),), version=release.version)
    offer = Offer(release, zip_asset, blake3_hex, minisig)
    return CheckResult(Status.AVAILABLE, offer, version=release.version)


def _blake3_of(text: str) -> str:
    """The hash from a `.b3` file (`<hex>  <name>`, or the bare hash); ValueError when it isn't one."""
    token = text.strip().split()[0].lower() if text.strip() else ""
    if len(token) != 64 or any(c not in "0123456789abcdef" for c in token):
        raise ValueError("the .b3 file is not a BLAKE3 hash")
    return token
