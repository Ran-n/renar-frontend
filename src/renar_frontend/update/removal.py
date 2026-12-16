#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 11:11:14.992439
Revised: 2026/12/10 11:23:54.107000

Removing an older all-users copy of Renar: its own uninstaller runs with administrator rights and its exit code is the
answer. Settings › Updates offers it (`DesktopUpdater.remove_old_copy`), only for a copy the registry names.

The uninstaller runs through `elevation.run_elevated_and_wait`, which shows the UAC prompt. A refused prompt leaves
everything as it was.
"""

import enum
import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from update import LOGGER_NAME
from update.registration import OldCopy

_log = logging.getLogger(LOGGER_NAME)

Runner = Callable[[str, str, Path], int]  # (program, arguments, folder) -> exit code; the elevated run in production


class RemovalProblem(enum.StrEnum):
    NOT_FOUND = "not_found"  # no older all-users copy is registered any more
    NO_PERMISSION = "no_permission"  # the administrator prompt was refused
    START_FAILED = "start_failed"  # the old copy's uninstaller could not be started
    FAILED = "failed"  # the uninstaller ran and gave up; its exit code is in RemoveResult.code


@dataclass(frozen=True)
class RemoveResult:
    problem: RemovalProblem | None  # None when the old copy was removed
    code: int = 0  # the uninstaller's exit code, when it ran


def remove(old: OldCopy, run_elevated: Runner) -> RemoveResult:
    """Run the old copy's uninstaller elevated, wait for it, and say how it went (the outcome is logged)."""
    try:
        code = run_elevated(old.uninstaller, old.arguments, old.folder)
    except PermissionError:
        _log.error("the administrator prompt for the old copy's uninstaller was refused")
        return RemoveResult(RemovalProblem.NO_PERMISSION)
    except OSError as exc:
        _log.error("could not run the old copy's uninstaller %s: %s", old.uninstaller, exc, exc_info=True)
        return RemoveResult(RemovalProblem.START_FAILED)
    if code != 0:
        _log.error("the old copy's uninstaller %s stopped with code %d", old.uninstaller, code)
        return RemoveResult(RemovalProblem.FAILED, code)
    _log.info("the old copy in %s was removed", old.folder)
    return RemoveResult(None)
