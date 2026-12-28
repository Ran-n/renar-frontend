#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 05:21:17.025567
Revised: 2026/12/28 05:34:32.000533

What try_installs.py asks of an install, an upgrade and an uninstall, against a made-up Windows: nothing is installed.
"""

import shutil
from pathlib import Path

import pytest
import try_installs
from try_installs import Entry, Way

LENT = {
    "GITHUB_ACTIONS": "true",
    "RUNNER_ENVIRONMENT": "github-hosted",
    "RUNNER_OS": "Windows",
    "USERNAME": "runneradmin",
}
USER, EVERYBODY = try_installs.WAYS


class MadeUpWindows:
    """Its setups do what the real ones should, but for what a test spoils."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.list: list[Entry] = []
        self.beside = False  # an upgrade that becomes a second Renar
        self.elsewhere = False  # one that goes to another folder
        self.takes_settings = False

    def run(self, command: str | list[str]) -> None:
        if isinstance(command, str):
            return self._uninstall()
        setup, way = Path(command[0]), next(way for way in try_installs.WAYS if way.switch in command)
        assert set(try_installs.SILENT) <= set(command)
        folder = self.root / ("moved" if self.elsewhere and self.list else "Programs") / "Renar"
        for path in (folder / "renar.exe", way.shortcut()):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"MZ")
        kept = self.list if self.beside else []
        self.list = [*kept, Entry(way.for_all, try_installs.version_of(setup), folder, "unins000.exe /VERYSILENT")]

    def _uninstall(self) -> None:
        for way in try_installs.WAYS:
            way.shortcut().unlink(missing_ok=True)
        for entry in self.list:
            shutil.rmtree(entry.folder)
        self.list = []
        if self.takes_settings:
            shutil.rmtree(self.root / "Renar")


@pytest.fixture
def windows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> MadeUpWindows:
    made_up = MadeUpWindows(tmp_path)
    for name in ("APPDATA", "PROGRAMDATA", "LOCALAPPDATA"):
        monkeypatch.setenv(name, str(tmp_path))
    monkeypatch.setattr(try_installs, "run", made_up.run)
    monkeypatch.setattr(try_installs, "entries", lambda: made_up.list)
    monkeypatch.setattr(try_installs, "GONE_SECONDS", 0)
    return made_up


@pytest.fixture
def setups(tmp_path: Path) -> tuple[Path, Path]:
    made = tuple(tmp_path / f"renar-{version}-windows-x86_64-setup.exe" for version in ("0.31.1", "0.32.0"))
    for setup in made:
        setup.write_bytes(b"MZ")
    return made


@pytest.mark.parametrize("name", LENT)
def test_it_runs_nowhere_but_on_a_runner_of_github(name: str) -> None:
    try_installs.refuse_elsewhere(LENT)
    for other in ({**LENT, name: "other"}, {key: value for key, value in LENT.items() if key != name}):
        with pytest.raises(SystemExit, match="only runs on GitHub's"):
            try_installs.refuse_elsewhere(other)


def test_it_refuses_before_it_touches_anything(
    windows: MadeUpWindows, setups: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr("sys.argv", ["try_installs.py", "--old", str(setups[0]), "--new", str(setups[1])])
    monkeypatch.setattr(try_installs, "run", pytest.fail)
    with pytest.raises(SystemExit, match="only runs on GitHub's"):
        try_installs.main()
    assert not windows.list


@pytest.mark.parametrize("way", try_installs.WAYS, ids=["one user", "all users"])
def test_a_good_setup_passes(way: Way, windows: MadeUpWindows, setups: tuple[Path, Path]) -> None:
    try_installs.try_way(*setups, way)
    assert not windows.list


@pytest.mark.parametrize(
    ("fault", "why"),
    [("beside", "left 2 entries"), ("elsewhere", "not over the old one"), ("takes_settings", "took the person's")],
)
def test_each_fault_is_told(fault: str, why: str, windows: MadeUpWindows, setups: tuple[Path, Path]) -> None:
    setattr(windows, fault, True)
    with pytest.raises(SystemExit, match=why):
        try_installs.try_way(*setups, USER)


def test_a_renar_that_was_there_already_is_left_alone(windows: MadeUpWindows, setups: tuple[Path, Path]) -> None:
    windows.run([str(setups[0]), *try_installs.SILENT, EVERYBODY.switch])
    with pytest.raises(SystemExit, match="already here"):
        try_installs.try_way(*setups, USER)
    assert len(windows.list) == 1


def test_the_entry_and_the_switches_are_the_app_s_own() -> None:
    app = try_installs.SCRIPT.parents[2] / "crates" / "platform" / "update" / "src" / "install" / "windows"
    assert try_installs.app_id().removesuffix("_is1") in (app / "record.rs").read_text(encoding="utf-8")
    switches = (app / "setup.rs").read_text(encoding="utf-8")
    for switch in (*try_installs.SILENT, USER.switch, EVERYBODY.switch):
        assert f'"{switch}"' in switches
