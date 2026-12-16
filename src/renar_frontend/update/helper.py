#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:08:34.560471
Revised: 2026/12/14 18:21:15.910872

The replacement helper: how the app starts it, and what it does when it runs.

The app copies its own folder to a temporary folder and runs the copy's exe as
`<exe> --replace-installed <install-dir> <download> <blake3>`, then exits, so the installed folder is free to move.
The copy is started elevated (`elevation.start_elevated`) when the install folder's parent can't be written, as an
all-users install under Program Files can't. The helper replaces the folder (`install.replace_installed`), starts the
installed exe again (by Explorer on Windows, so it never keeps administrator rights), and removes the downloaded zip on
success. When the install folder is missing after a failed swap (the old copy could not be moved back), it starts the
exe of the old copy's `<name>.old-*` folder instead (`_launch_target`). When the update is not installed, it leaves
`last-install.json` for the next start (`last_install.py`). The app marks the start of a replacement with
`pending-install.json` first; the helper clears it once the outcome is known, so a helper that dies before that is
reported at the next start.
"""

import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from update import LOGGER_NAME
from update.elevation import start_elevated
from update.install import ASIDE_MARK, EXIT_OK, EXIT_REFUSED, Replacement, replace_installed, version_of_label
from update.last_install import clear_pending_install, record_not_installed
from update.marked_folders import is_marked

_log = logging.getLogger(LOGGER_NAME)

FLAG = "--replace-installed"
HELPER_PREFIX = "renar-update-helper-"
HELPER_AGE_S = 40 * 60.0
_DETACHED = getattr(subprocess, "DETACHED_PROCESS", 0x8) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


# The helper runs in the bundled Python interpreter (`python.exe`, shipped beside the app by the build), not in the
# runner exe: the Flet Windows runner opens its window before any Python runs, and its Dart host sends every argument
# into developer mode. The interpreter runs this bootstrap, which puts the copy's code and packages first on sys.path.
HELPER_INTERPRETER = "python.exe"
HELPER_BOOTSTRAP = (
    "import os, sys; base = os.path.dirname(sys.executable); "
    "sys.path[0:0] = [os.path.join(base, 'app'), os.path.join(base, 'site-packages')]; "
    "from update.helper import run_from_argv; raise SystemExit(run_from_argv(sys.argv))"
)


def needs_elevation(install_dir: Path) -> bool:
    """True when the folder beside the install folder can't be written: the replacement needs to write there."""
    try:
        with tempfile.TemporaryFile(dir=install_dir.parent):
            return False
    except OSError:
        return True


def start_replacement(install_dir: Path, download: Path, blake3_hex: str) -> None:
    """Start the helper for a verified download; raises OSError (or PermissionError when the prompt is refused)."""
    helper_dir = _copy_of_install(install_dir)
    exe = helper_dir / "app" / HELPER_INTERPRETER
    # the runner's exe name is passed on: the interpreter is not the app, so sys.executable can't name it
    args = ["-I", "-c", HELPER_BOOTSTRAP, FLAG, str(install_dir), str(download), blake3_hex, Path(sys.executable).name]
    try:
        if needs_elevation(install_dir):
            _log.info("the install folder %s needs administrator rights to change", install_dir)
            start_elevated(exe, args, helper_dir)
        else:
            _launch_detached(exe, args, helper_dir)
    except BaseException:
        _remove_copy(helper_dir)  # the helper never ran, so its copy is not needed
        raise


def _remove_copy(helper_dir: Path) -> None:
    try:
        shutil.rmtree(helper_dir)
    except OSError:
        _log.warning("could not remove the update helper copy %s", helper_dir, exc_info=True)


def _copy_of_install(install_dir: Path) -> Path:
    """A copy of the install folder in the temporary folder, so the helper runs outside the folder it replaces.

    A copy that cannot be finished is removed here: nothing else would clean it up.
    """
    root = Path(tempfile.mkdtemp(prefix=HELPER_PREFIX))
    try:
        shutil.copytree(install_dir, root / "app")
    except BaseException:
        _remove_copy(root)
        raise
    return root


def _launch_detached(exe: Path, args: list[str], cwd: Path) -> None:
    """Start the helper detached, from `cwd` (the copy's folder), so it never holds the installed folder open."""
    if sys.platform != "win32":
        subprocess.Popen([str(exe), *args], cwd=cwd, start_new_session=True, close_fds=True)
        return
    subprocess.Popen([str(exe), *args], cwd=cwd, creationflags=_DETACHED | _NO_WINDOW, close_fds=True)


def run_from_argv(argv: list[str]) -> int:
    """The helper's entry point: `argv` holds the flag and its four values. Returns the exit code (0, 1 or 2)."""
    _log_to_temp()
    _log.info("update helper started: argv=%s executable=%s", argv, sys.executable)
    os.chdir(tempfile.gettempdir())  # never inside the folder the swap moves
    values = argv[argv.index(FLAG) + 1 :][:4]
    if len(values) != 4:
        _log.error("%s needs <install-dir> <download> <blake3> <runner exe name>", FLAG)
        return _finish(None, EXIT_REFUSED, None)
    install_dir, download, blake3_hex, exe_name = Path(values[0]), Path(values[1]), values[2], values[3]
    if Path(exe_name).name != exe_name or not exe_name:
        _log.error("the runner exe name %r is not a file name", exe_name)
        return _finish(None, EXIT_REFUSED, None)
    job = Replacement(install_dir, download, blake3_hex, exe_name, download.name)
    code = replace_installed(job)
    clear_pending_install(download.parent)  # the outcome is known: the marker gives way to the record below
    if code != EXIT_OK:
        record_not_installed(download.parent, version_of_label(download.name), code)
    return _finish(_launch_target(install_dir, exe_name), code, download if code == EXIT_OK else None)


def _finish(exe: Path | None, code: int, download: Path | None) -> int:
    _log.info("update helper exits with code %d", code)
    if download is not None:
        _delete_download(download)
    if exe is not None:
        _restart(exe)
    return code


def _launch_target(install_dir: Path, exe_name: str) -> Path:
    """The exe to start after a replacement: the installed one, or, when the install folder is missing (the old copy
    could not be moved back), the exe of the newest unmarked `<name>.old-*` copy that still holds it. A marked copy is
    a leftover the sweep deletes, so it is never chosen. With none, the installed path (`_restart` logs it missing)."""
    installed = install_dir / exe_name
    if installed.is_file():
        return installed
    try:
        asides = [p for p in install_dir.parent.iterdir() if _is_unmarked_aside(p, install_dir, exe_name)]
    except OSError:
        _log.warning("could not look for the old copy of %s beside it", install_dir, exc_info=True)
        return installed
    return max(asides, key=_aside_stamp) / exe_name if asides else installed


def _is_unmarked_aside(path: Path, install_dir: Path, exe_name: str) -> bool:
    """Only a folder the swap named `<name>.old-<digits>`, never a link (symlink or junction) or another folder that
    merely starts with the name: the exe in it is about to be started."""
    if not re.fullmatch(re.escape(f"{install_dir.name}{ASIDE_MARK}") + r"\d+", path.name):
        return False
    if path.is_symlink() or path.is_junction() or not path.is_dir():
        return False
    return not is_marked(path) and (path / exe_name).is_file()


def _aside_stamp(path: Path) -> int:
    """The swap time named by an aside folder's `<name>.old-<time>` (checked by _is_unmarked_aside)."""
    return int(path.name.rsplit(ASIDE_MARK, 1)[1])


def _delete_download(download: Path) -> None:
    """Delete the installed zip; a failure is logged, so the restart after it still happens."""
    try:
        download.unlink(missing_ok=True)
    except OSError:
        _log.warning("could not delete the installed update's download %s", download, exc_info=True)


def _log_to_temp() -> None:
    """The helper runs before the app's logging is set up: its log goes to a file in the temporary folder."""
    handler = logging.FileHandler(Path(tempfile.gettempdir()) / "renar-update-helper.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)


def _restart(exe: Path) -> None:
    """Start the installed app again, as the user (Explorer starts it without administrator rights)."""
    if not exe.is_file():
        _log.error("cannot restart Renar: %s is missing", exe)
        return
    try:
        if sys.platform == "win32":
            subprocess.Popen(["explorer.exe", str(exe)], close_fds=True)
        else:
            subprocess.Popen([str(exe)], start_new_session=True, close_fds=True)
    except OSError:
        _log.error("could not restart Renar from %s", exe, exc_info=True)


def remove_old_helpers(now: float | None = None) -> int:
    """Delete helper copies left in the temporary folder by earlier replacements, older than 40 minutes. A copy that
    cannot be read or deleted is logged (with its traceback) and skipped: the others are still removed, and nothing
    here raises, since the updater's start goes on."""
    now = time.time() if now is None else now
    removed = 0
    try:
        candidates = list(Path(tempfile.gettempdir()).glob(f"{HELPER_PREFIX}*"))
    except OSError:
        _log.warning("could not list the temporary folder for old update helper copies", exc_info=True)
        return 0
    for path in candidates:
        try:
            if now - path.stat().st_mtime <= HELPER_AGE_S:
                continue
            shutil.rmtree(path)
        except OSError:
            _log.warning("could not remove the old update helper copy %s", path, exc_info=True)
            continue
        removed += 1
    return removed
