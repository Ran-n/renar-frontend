#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:45:13.235128
Revised: 2026/12/14 02:50:38.336352

The words of the desktop updater: the Settings › Updates status line, the banner line, and the message for each
download or install failure. Every string goes through the app's `_` so each locale has it.
"""

from datetime import datetime

from update.check import Status
from update.controller import InstallProblem, Phase, Snapshot
from update.download import Reason
from update.removal import RemovalProblem, RemoveResult

RELEASES_PAGE = "https://github.com/Ran-n/renar-frontend/releases"


def checked_text(checked_at: float) -> str:
    """When a check finished, as the status line shows it (local HH:MM)."""
    return datetime.fromtimestamp(checked_at).strftime("%H:%M")


def status_text(snap: Snapshot, _) -> str:
    """The Settings › Updates status line for the snapshot."""
    return _phase_line(snap, _) or _result_line(snap, _)


def _phase_line(snap: Snapshot, _) -> str | None:
    """The line for a download or an install in progress, or None when the last check says it all."""
    if snap.phase is Phase.INSTALLING or (snap.phase is Phase.READY and snap.restart_waiting):
        return _("Renar {version} is installed. It starts when you close Renar.").format(version=snap.version)
    if snap.phase is Phase.DOWNLOADING:
        return _("Downloading… {percent}%").format(percent=snap.percent)
    if snap.phase is Phase.READY:
        return _("Ready to install")
    return None


def _result_line(snap: Snapshot, _) -> str:
    """The line for the last check's answer."""
    if snap.result is None:
        return _("Not checked yet")
    if snap.result.status is Status.AVAILABLE and snap.choices.skipped == snap.version:
        return _("Renar {version} is skipped.").format(version=snap.version)
    lines = {
        Status.SOURCE_BUILD: _("This copy was built from source. Update it with git pull and a new build."),
        Status.FAILED: _("Couldn't check for updates. Try again later."),  # the reasons are in the log
        Status.UP_TO_DATE: _("Up to date. Checked at {time}.").format(time=checked_text(snap.checked_at or 0.0)),
        Status.NO_BUILD: _("Renar {version} has no build for this system yet.").format(version=snap.version),
        Status.UNSIGNED: _("Renar {version} isn't signed with Renar's release key, so it isn't offered.").format(
            version=snap.version
        ),
        Status.AVAILABLE: _("Renar {version} is available").format(version=snap.version),
    }
    return lines[snap.result.status]


def failure_text(reason: Reason, _) -> str:
    """What to tell the user when a download didn't produce an installable update."""
    texts = {
        Reason.DAMAGED: _("The download didn't match its checksum or size, so it wasn't installed. Try again."),
        Reason.UNSIGNED: _("The download isn't signed with Renar's release key, so it wasn't installed."),
        Reason.TOO_LARGE: _("The update is larger than 200 MB, so it wasn't downloaded."),
        Reason.NOT_HTTPS: _("The update's download address isn't https, so it wasn't downloaded."),
        Reason.STALLED: _("The download stopped getting data, so it wasn't installed. Try again."),
        Reason.DEADLINE: _("The download took longer than 30 minutes and was stopped. Try again."),
        Reason.NO_BLAKE3: _("This build can't check downloads, so the update wasn't installed."),
    }
    return texts.get(reason, _("Couldn't download the update. Check your connection and try again."))


def install_problem_text(problem: InstallProblem, _) -> str:
    """What to tell the user when the update could not be started."""
    if problem is InstallProblem.NO_PERMISSION:
        return _("No permission to update Renar, so it wasn't changed.")
    if problem is InstallProblem.IN_PROGRESS:  # not shown today: the call that claimed the install speaks
        return _("The update is already being installed.")
    if problem is InstallProblem.NOT_READY:
        return _("No downloaded update is ready to install. Tap Update first.")
    return _("Couldn't install the update, so Renar is unchanged. Get the new version from {url}.").format(
        url=RELEASES_PAGE
    )


def not_installed_text(_) -> str:
    """The banner's line after a replacement that could not install the update (the releases page is the next step)."""
    return _("The update wasn't installed, so Renar is unchanged. Get the new version from the releases page.")


def removal_text(result: RemoveResult, folder, _) -> str:
    """What to tell the user after the old copy's removal: removed, refused, or how the uninstaller ended."""
    if result.problem is None:
        return _("The old copy in {folder} was removed.").format(folder=folder)
    if result.problem is RemovalProblem.NO_PERMISSION:
        return _("No permission to remove the old copy, so nothing changed.")
    if result.problem is RemovalProblem.FAILED:
        return _("The old copy's uninstaller stopped, so it wasn't removed.")
    if result.problem is RemovalProblem.NOT_FOUND:
        return _("The old copy is already gone.")
    return _("Couldn't start the old copy's uninstaller, so nothing changed.")
