#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 05:21:16.986076
Revised: 2026/12/28 05:34:32.095821

Installs, upgrades and uninstalls Renar for real, for one user and then for all of them, only on a machine GitHub lends
for one job: it changes the computer it runs on, so it refuses any other.

    python packaging/windows/try_installs.py --old <setup.exe> --new <setup.exe>

`--old` is an already released setup, checked by whoever fetched it (.github/workflows/release.yml does); `--new` is a
higher version's. For each way of installing: the old one goes in without a window, the new one over it, and there has
to be one Renar in Windows' list of apps, in the same folder. Uninstalled, nothing is left of the program, and the
person's settings stay.

Not tried here: Windows' question for administrator rights, which these machines don't ask, and the app's own "Update
and restart" (crates/platform/update/src/install/windows), whose setup runs with these switches and some more.
"""

import argparse
import logging
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

SCRIPT = Path(__file__).resolve().with_name("renar.iss")
# what the app's own update passes (crates/platform/update/src/install/windows/setup.rs)
SILENT = ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART")
UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
MENU = Path("Microsoft") / "Windows" / "Start Menu" / "Programs" / "Renar.lnk"
SETUP_SECONDS = 300
GONE_SECONDS = 60  # the uninstaller goes on from a copy of itself after it has returned
_log = logging.getLogger("packaging.windows.try_installs")


@dataclass(frozen=True)
class Entry:
    """One Renar in Windows' list of apps."""

    for_all: bool
    version: str
    folder: Path
    uninstall: str  # the command line that uninstalls without a window


@dataclass(frozen=True)
class Way:
    """One way to install, and where Windows keeps what it brings."""

    switch: str
    for_all: bool
    menu_root: str  # the variable naming the folder that holds the Start menu

    def shortcut(self) -> Path:
        return Path(os.environ[self.menu_root]) / MENU


WAYS = (Way("/CURRENTUSER", False, "APPDATA"), Way("/ALLUSERS", True, "PROGRAMDATA"))


def refuse_elsewhere(env: Mapping[str, str]) -> None:
    """Stops on any computer but a Windows one that GitHub lends for a job."""
    lent = {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted", "RUNNER_OS": "Windows"}
    if any(env.get(name) != value for name, value in lent.items()) or env.get("USERNAME") != "runneradmin":
        raise SystemExit("this installs and uninstalls programs: it only runs on GitHub's own Windows runners")


def version_of(setup: Path) -> str:
    """The version in a setup's name."""
    found = re.fullmatch(r"renar-(\d+\.\d+\.\d+)-windows-x86_64-setup\.exe", setup.name)
    if not found or not setup.is_file():
        raise SystemExit(f"{setup} is no setup of Renar")
    return found[1]


def app_id() -> str:
    """The name of Renar's entry, from the setup's own script."""
    return re.search(r"^AppId=\{(\{[^}]+\})", SCRIPT.read_text(encoding="utf-8"), re.MULTILINE)[1] + "_is1"


def entries() -> list[Entry]:
    """Every Renar in Windows' list of apps: this person's, and everybody's in both of the registry's halves."""
    import winreg  # only Windows has it, and the tests import this file elsewhere too

    halves = [
        (winreg.HKEY_CURRENT_USER, 0, False),
        (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY, True),
        (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY, True),
    ]
    found = []
    for hive, half, for_all in halves:
        try:
            key = winreg.OpenKey(hive, rf"{UNINSTALL}\{app_id()}", access=winreg.KEY_READ | half)
        except FileNotFoundError:
            continue
        with key:
            names = ("DisplayVersion", "InstallLocation", "QuietUninstallString")
            version, folder, uninstall = (winreg.QueryValueEx(key, name)[0] for name in names)
        found.append(Entry(for_all, version, Path(folder), uninstall))
    return found


def run(command: str | list[str]) -> None:
    """Runs a setup or an uninstaller to its end; stops when it fails."""
    _log.info("+ %s", command)
    code = subprocess.run(command, timeout=SETUP_SECONDS, check=False).returncode
    if code != 0:
        raise SystemExit(f"ended with {code}: {command}")


def install(setup: Path, way: Way) -> Entry:
    """Runs `setup` and answers the one Renar there is then."""
    run([str(setup), *SILENT, way.switch])
    found = entries()
    if len(found) != 1:
        raise SystemExit(f"{setup.name} {way.switch} left {len(found)} entries of Renar: {found}")
    (entry,) = found
    if (entry.version, entry.for_all) != (version_of(setup), way.for_all):
        raise SystemExit(f"{setup.name} {way.switch} left another entry than its own: {entry}")
    for path in (entry.folder / "renar.exe", way.shortcut()):
        if not path.is_file():
            raise SystemExit(f"{setup.name} {way.switch} left no {path}")
    return entry


def wait_until(is_so: Callable[[], bool], what: str) -> None:
    end = time.monotonic() + GONE_SECONDS
    while not is_so():
        if time.monotonic() > end:
            raise SystemExit(f"after {GONE_SECONDS} s: {what}")
        time.sleep(0.5)


def try_way(old: Path, new: Path, way: Way) -> None:
    """The old version, the new one over it, and out again."""
    if found := entries():
        raise SystemExit(f"Renar is already here: {found}")
    settings = Path(os.environ["LOCALAPPDATA"]) / "Renar" / "settings.json"
    settings.parent.mkdir(exist_ok=True)
    settings.write_text("{}", encoding="utf-8")
    before = install(old, way)
    after = install(new, way)
    if after.folder != before.folder:
        raise SystemExit(f"the new version went to {after.folder}, not over the old one in {before.folder}")
    run(after.uninstall)
    wait_until(lambda: not entries(), "Renar is still in the list of apps")
    wait_until(lambda: not after.folder.exists(), f"{after.folder} is still there")
    wait_until(lambda: not way.shortcut().exists(), f"{way.shortcut()} is still there")
    if not settings.is_file():
        raise SystemExit("uninstalling took the person's settings")
    _log.info("%s: installed, upgraded in %s and uninstalled", way.switch, after.folder)


def main() -> None:
    parser = argparse.ArgumentParser(description="Install, upgrade and uninstall Renar on GitHub's Windows runner.")
    parser.add_argument("--old", type=Path, required=True, help="a released setup")
    parser.add_argument("--new", type=Path, required=True, help="a higher version's setup")
    args = parser.parse_args()
    refuse_elsewhere(os.environ)
    old, new = (tuple(map(int, version_of(setup).split("."))) for setup in (args.old, args.new))
    if new <= old:
        raise SystemExit(f"{args.new.name} is no newer than {args.old.name}")
    for way in WAYS:
        try_way(args.old.resolve(), args.new.resolve(), way)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(main())
