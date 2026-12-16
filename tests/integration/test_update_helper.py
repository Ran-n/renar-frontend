#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 12:05:00.000000
Revised: 2026/12/13 22:29:25.826242

The replacement helper on real files: a real zip, the real BLAKE3 hash and the real folder swap, in a temporary folder.
No window opens and nothing is started: the restart of the installed exe is replaced by a recording fake. The
desktop build's own run (argv, sys.executable, the window) is proven on a real build, not here (TODO 74).
"""

import os
import sys
import zipfile
from pathlib import Path

import pytest

import update.install as install_module
from update import helper
from update.helper import FLAG, run_from_argv
from update.install import EXIT_FAILED, EXIT_OK, EXIT_REFUSED, Replacement, replace_installed, stage_dir
from update.signature import blake3_of_file

EXE = "renar.exe"


def _zip_of(path: Path, files: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return path


def _installed(root: Path) -> Path:
    install = root / "Renar"
    install.mkdir()
    (install / EXE).write_bytes(b"old exe")
    (install / "old-only.txt").write_bytes(b"old")
    return install


@pytest.fixture
def folders(tmp_path, monkeypatch):
    """A temporary install folder and download folder; the helper's restart is recorded, never run."""
    restarts: list[Path] = []
    monkeypatch.setattr(helper, "_restart", restarts.append)
    return tmp_path, restarts


def _job(install: Path, zip_path: Path, blake3_hex: str) -> Replacement:
    return Replacement(install, zip_path, blake3_hex, EXE, zip_path.name)


def test_a_signed_zip_replaces_the_folder_and_keeps_the_old_one_aside(folders):
    root, _restarts = folders
    install = _installed(root)
    zip_path = _zip_of(root / "renar-0.28.0-windows-x64-portable.zip", {EXE: b"new exe", "new-only.txt": b"new"})

    code = replace_installed(_job(install, zip_path, blake3_of_file(zip_path)))

    assert code == EXIT_OK
    assert (install / EXE).read_bytes() == b"new exe"
    assert (install / "new-only.txt").is_file()
    assert not (install / "old-only.txt").exists()
    asides = list(root.glob("Renar.old-*"))
    assert len(asides) == 1 and (asides[0] / "old-only.txt").is_file()
    assert not stage_dir(install).exists()


def test_a_download_with_another_hash_is_refused_and_nothing_changes(folders):
    root, _restarts = folders
    install = _installed(root)
    zip_path = _zip_of(root / "renar-0.28.0-windows-x64-portable.zip", {EXE: b"new exe"})

    code = replace_installed(_job(install, zip_path, "00" * 32))

    assert code == EXIT_REFUSED
    assert (install / EXE).read_bytes() == b"old exe"
    assert not list(root.glob("Renar.old-*")) and not stage_dir(install).exists()


def test_a_zip_without_the_exe_fails_and_the_old_folder_stays(folders):
    root, _restarts = folders
    install = _installed(root)
    zip_path = _zip_of(root / "renar-0.28.0-windows-x64-portable.zip", {"other.txt": b"x"})

    code = replace_installed(_job(install, zip_path, blake3_of_file(zip_path)))

    assert code == EXIT_FAILED
    assert (install / "old-only.txt").is_file()
    assert not stage_dir(install).exists()


def test_a_new_folder_that_cannot_be_placed_puts_the_old_one_back(folders, monkeypatch):
    root, _restarts = folders
    install = _installed(root)
    zip_path = _zip_of(root / "renar-0.28.0-windows-x64-portable.zip", {EXE: b"new exe"})
    staged = stage_dir(install)
    real_replace = os.replace

    def refusing_replace(src, dst):
        if Path(src) == staged:
            raise PermissionError("denied in this test")
        return real_replace(src, dst)

    monkeypatch.setattr(install_module.os, "replace", refusing_replace)

    code = replace_installed(_job(install, zip_path, blake3_of_file(zip_path)))

    assert code == EXIT_FAILED
    assert (install / EXE).read_bytes() == b"old exe"
    assert (install / "old-only.txt").is_file()
    assert not list(root.glob("Renar.old-*"))
    assert not staged.exists()


def test_the_helper_entry_point_swaps_the_folder_and_removes_the_download(folders, monkeypatch):
    root, restarts = folders
    install = _installed(root)
    zip_path = _zip_of(root / "renar-0.28.0-windows-x64-portable.zip", {EXE: b"new exe"})
    monkeypatch.setattr(helper, "_log_to_temp", lambda: None)
    monkeypatch.setattr(sys, "executable", str(install / EXE))
    monkeypatch.chdir(root)

    code = run_from_argv([EXE, FLAG, str(install), str(zip_path), blake3_of_file(zip_path), EXE])

    assert code == EXIT_OK
    assert (install / EXE).read_bytes() == b"new exe"
    assert not zip_path.exists()
    assert restarts == [install / EXE]
