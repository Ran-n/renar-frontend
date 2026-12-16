#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:33:06.581694
Revised: 2026/12/14 03:22:03.359602

Which updater this build runs, and the desktop one of this run. `update_kind` is the one rule: a sideloaded Android apk
runs the Android updater (`app_update.py`), a Windows, Linux or macOS release copy runs the desktop updater built here
(`windows-x64`, ...), and every other build (store, web, a build from source) runs none. `start_updater` starts it, and
`desktop()` gives the views the desktop updater.
"""

import enum
import logging
import sys
from collections.abc import Callable
from pathlib import Path

import app_update
from api_client import ApiClient, frontend_version
from update import LOGGER_NAME
from update.controller import UPDATES_DIRNAME, DesktopUpdater, Setup
from update.helper import needs_elevation, remove_old_helpers
from update.http import Http
from update.install import sweep_leftovers_quietly
from update.schedule import ServerWatch
from update.store import CHOICES_FILENAME, ChoiceStore
from update.target import RELEASE_TARGETS, SOURCE, build_target

_log = logging.getLogger(LOGGER_NAME)

_desktop: DesktopUpdater | None = None


class UpdateKind(enum.StrEnum):
    ANDROID = "android"  # a sideloaded apk: app_update.py
    DESKTOP = "desktop"  # a Windows, Linux or macOS release copy: update/
    NONE = "none"  # a store or web build, or a build from source


def update_kind(platform: str, channel: str, target: str) -> UpdateKind:
    """The updater a build runs: `platform` and `channel` as the app reports them, `target` its desktop stamp."""
    if app_update.update_supported(platform, channel):
        return UpdateKind.ANDROID
    if target in RELEASE_TARGETS:
        return UpdateKind.DESKTOP
    return UpdateKind.NONE


def start_updater(kind: UpdateKind, api: ApiClient, cache_dir: str | None) -> None:
    """Start the updater `kind` names for this run. Without a cache folder none starts (the downloads need one)."""
    if not cache_dir:
        return
    if kind is UpdateKind.ANDROID:
        app_update.init_controller(api, Path(cache_dir), frontend_version())
    elif kind is UpdateKind.DESKTOP:
        updater = init_desktop(cache_dir, frontend_version(), busy=lambda: api.writes_in_flight() > 0)
        if updater is not None:
            api.on_server_version = ServerWatch(updater).note
    else:
        _log.info("no in-app updater in this build")


def _never_busy() -> bool:
    return False


def init_desktop(
    cache_dir: str | None, current: str, target: str | None = None, *, busy: Callable[[], bool] = _never_busy
) -> DesktopUpdater | None:
    """The run's desktop updater, or None (with an INFO saying why) for a build from source or with no cache folder.

    `target` defaults to the stamp of this build. The installed folder is the one holding the running exe. `busy` tells
    whether the app has work in flight, so that a restart waits for the close.
    """
    global _desktop
    target = build_target() if target is None else target
    if not cache_dir or target == SOURCE:
        _log.info("no desktop release target in this build; desktop in-app updates are off")
        _desktop = None
        return None
    updates = Path(cache_dir) / UPDATES_DIRNAME
    install_dir = install_dir_of(Path(sys.executable).resolve(), sys.platform)
    setup = Setup(
        target=target,
        current=current,
        cache_dir=Path(cache_dir),
        install_dir=install_dir,
        http=Http(current),
        store=ChoiceStore(updates / CHOICES_FILENAME),
        running_prerelease="-" in current,
        busy=busy,
    )
    _sweep_old_copies(install_dir)
    _desktop = DesktopUpdater(setup)
    return _desktop


def _sweep_old_copies(install_dir: Path) -> None:
    """The start-up sweeps of what earlier updates left: the helper copies in the temporary folder, then the swap
    leftovers beside the install folder (40 minutes old, and only the ones the updater marked). Neither stops the
    updater. The leftovers are not swept when the install folder needs administrator rights to change: an unelevated
    app cannot delete beside it, and the next elevated replacement sweeps them."""
    try:
        remove_old_helpers()
    except OSError:  # its own failures are logged inside; this keeps the leftover sweep below running regardless
        _log.warning("could not sweep the old update helper copies", exc_info=True)
    if needs_elevation(install_dir):
        _log.debug(
            "the install folder %s needs administrator rights: its old update leftovers are swept by an update",
            install_dir,
        )
        return
    sweep_leftovers_quietly(install_dir)


def desktop() -> DesktopUpdater | None:
    return _desktop


def install_dir_of(executable: Path, platform: str) -> Path:
    """The folder a replacement swaps: the folder holding the exe, or on macOS the `.app` bundle around it.

    A macOS exe sits in `<Name>.app/Contents/MacOS`, so its own folder is not the app's folder and swapping it would
    move only part of the app. Without a bundle around a macOS exe, the exe's folder is used (and logged).
    """
    if platform == "darwin":
        for ancestor in executable.parents:
            if ancestor.suffix == ".app":
                return ancestor
        _log.warning("no .app bundle around %s: the update swaps its folder", executable)
    return executable.parent
