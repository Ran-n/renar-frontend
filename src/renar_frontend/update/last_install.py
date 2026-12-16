#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 11:05:52.577800
Revised: 2026/12/14 18:34:27.506401

The outcome of the last replacement, for the app that starts after it.

The app closes before the helper swaps the folder, and the helper restarts the installed copy afterwards. When the
update was not installed (the helper exits 1 or 2), the helper writes `last-install.json` beside the download, in the
updates folder. The next start reads it once, shows the banner, and deletes it. A successful install writes nothing.

Before the helper starts, the app writes `pending-install.json` (the version, the version it replaces, and the time).
The helper deletes it once it has an outcome. A helper that dies before that leaves the marker behind; a marker that
is older than a few minutes and still names the running version as the one replaced is reported the same way.
"""

import json
import logging
import time
from pathlib import Path

from update import LOGGER_NAME

_log = logging.getLogger(LOGGER_NAME)

LAST_INSTALL_NAME = "last-install.json"
PENDING_NAME = "pending-install.json"
# A younger pending marker is left alone: the helper may still be waiting for the app to close (up to 60 s) or for an
# administrator's answer to its prompt.
PENDING_GRACE_S = 5 * 60.0


def record_not_installed(updates_dir: Path, version: str, code: int) -> None:
    """Write the marker for `version`; a failure to write is logged, and the next start then shows no banner."""
    payload = json.dumps({"version": version, "code": code})
    try:
        updates_dir.mkdir(parents=True, exist_ok=True)
        (updates_dir / LAST_INSTALL_NAME).write_text(payload, encoding="utf-8")
    except OSError:
        _log.error("could not record that update %s was not installed", version, exc_info=True)


def take_not_installed(updates_dir: Path) -> str | None:
    """The version named by the marker, read once and deleted; None when there is no marker or it is unreadable."""
    path = updates_dir / LAST_INSTALL_NAME
    if not path.exists():
        return None
    try:
        version = json.loads(path.read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError, TypeError):
        _log.warning("could not read %s; it is ignored", path, exc_info=True)
        version = None
    try:
        path.unlink(missing_ok=True)
    except OSError:
        _log.warning("could not delete %s", path, exc_info=True)
    return version if isinstance(version, str) else None


def mark_pending_install(updates_dir: Path, version: str, current: str) -> None:
    """Written before the helper starts: `version` replaces `current`. A failure to write is logged; the install goes
    on, and only the marker for a helper that dies early is missing."""
    payload = json.dumps({"version": version, "from": current, "time": time.time()})
    try:
        updates_dir.mkdir(parents=True, exist_ok=True)
        (updates_dir / PENDING_NAME).write_text(payload, encoding="utf-8")
    except OSError:
        _log.error("could not mark update %s as being installed", version, exc_info=True)


def clear_pending_install(updates_dir: Path) -> None:
    """Removes the pending marker: the helper has an outcome, or it never started. A failure is logged."""
    path = updates_dir / PENDING_NAME
    try:
        path.unlink(missing_ok=True)
    except OSError:
        _log.warning("could not delete %s", path, exc_info=True)


def take_abandoned_install(updates_dir: Path, current: str, *, now: float | None = None) -> str | None:
    """The version of an install that started and never finished: its marker is older than PENDING_GRACE_S and
    `current` is still the version it replaced. The marker is deleted. None when there is no marker, when it is
    younger (the helper may still be running), when the app already runs another version (the install went through),
    or when it cannot be read (logged)."""
    path = updates_dir / PENDING_NAME
    if not path.exists():
        return None
    try:
        marker = json.loads(path.read_text(encoding="utf-8"))
        version, replaced, started = marker["version"], marker["from"], float(marker["time"])
    except (OSError, ValueError, KeyError, TypeError):
        _log.warning("could not read %s; it is ignored", path, exc_info=True)
        clear_pending_install(updates_dir)
        return None
    if replaced != current:
        clear_pending_install(updates_dir)
        return None
    age = (time.time() if now is None else now) - started
    if 0 <= age < PENDING_GRACE_S:  # a marker from the future (the clock was set back) is not waited for
        return None
    clear_pending_install(updates_dir)
    return version if isinstance(version, str) else None
