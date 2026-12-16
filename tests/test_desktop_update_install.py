#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:45:12.895956
Revised: 2026/12/14 18:05:03.999342

The folder swap (`update/install.py`) on real files in a temporary folder: the new folder unpacked beside the install,
the old one moved aside, restored when the new one can't be placed, a locked folder retried, leftovers older than 40
minutes removed, and the replacement's exit codes 0, 1 and 2.
"""

import hashlib
import io
import logging
import lzma
import os
import time
import zipfile
import zlib
from pathlib import Path

import pytest

from update import LOGGER_NAME, install
from update.install import (
    EXIT_FAILED,
    EXIT_OK,
    EXIT_REFUSED,
    LEFTOVER_AGE_S,
    Replacement,
    SwapFailed,
    Timing,
    remove_leftovers,
    replace_installed,
    stage_dir,
    swap,
    swap_when_free,
    unpack,
)
from update.marked_folders import MARK_NAME, mark

EXE = "renar.exe"


def _zip(path: Path, members: dict[str, bytes]) -> Path:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, body in members.items():
            archive.writestr(name, body)
    path.write_bytes(buffer.getvalue())
    return path


def _install(root: Path, text: str) -> Path:
    folder = root / "Renar"
    folder.mkdir(parents=True)
    (folder / EXE).write_bytes(text.encode())
    (folder / "data.txt").write_text(text)
    return folder


def _read(folder: Path) -> str:
    return (folder / EXE).read_text() if (folder / EXE).exists() else ""


def _blake3(path: Path) -> str:
    import blake3

    return blake3.blake3(path.read_bytes()).hexdigest()


def test_unpack_puts_the_zip_beside_the_install_folder(tmp_path):
    folder = _install(tmp_path, "v1")
    zip_path = _zip(tmp_path / "new.zip", {EXE: b"v2", "data.txt": b"v2"})
    staged = unpack(zip_path, folder, EXE)
    assert staged == stage_dir(folder) == tmp_path / "Renar.new"
    assert (staged / EXE).read_bytes() == b"v2"


def test_unpack_refuses_a_zip_without_the_exe(tmp_path):
    folder = _install(tmp_path, "v1")
    zip_path = _zip(tmp_path / "new.zip", {"data.txt": b"v2"})
    with pytest.raises(ValueError, match="has no renar.exe"):
        unpack(zip_path, folder, EXE)
    assert not stage_dir(folder).exists()


def test_unpack_refuses_a_member_that_leaves_the_folder(tmp_path):
    folder = _install(tmp_path, "v1")
    zip_path = _zip(tmp_path / "evil.zip", {EXE: b"v2", "../escape.txt": b"x"})
    with pytest.raises(ValueError, match="writes outside"):
        unpack(zip_path, folder, EXE)
    assert not (tmp_path / "escape.txt").exists()
    assert not stage_dir(folder).exists()


def test_swap_moves_the_old_folder_aside_and_the_new_one_into_place(tmp_path):
    folder = _install(tmp_path, "v1")
    staged = unpack(_zip(tmp_path / "new.zip", {EXE: b"v2"}), folder, EXE)
    aside = swap(folder, staged, now=1_700_000_000.0)
    assert _read(folder) == "v2"
    assert (aside / EXE).read_text() == "v1"
    assert aside.name.startswith("Renar.old-")


def test_a_new_folder_that_cannot_be_placed_restores_the_old_one(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    staged = unpack(_zip(tmp_path / "new.zip", {EXE: b"v2"}), folder, EXE)
    real_replace = os.replace

    def failing(src, dst):
        if Path(src) == staged:
            raise PermissionError("denied")
        return real_replace(src, dst)

    monkeypatch.setattr(install.os, "replace", failing)
    with pytest.raises(SwapFailed, match="could not be put in place"):
        swap(folder, staged, now=1.0)
    assert _read(folder) == "v1"


def test_a_locked_folder_is_retried_until_free(tmp_path):
    folder = _install(tmp_path, "v1")
    staged = unpack(_zip(tmp_path / "new.zip", {EXE: b"v2"}), folder, EXE)
    attempts, sleeps = [], []

    def flaky_swap(install_dir, new, now, *, timing=None):
        attempts.append(now)
        if len(attempts) < 3:
            raise PermissionError("in use")
        return swap(install_dir, new, now, timing=timing)

    clock = iter([0.0, 1.0, 2.0, 3.0, 4.0, 5.0])
    real_swap = install.swap
    install.swap = flaky_swap
    try:
        swap_when_free(folder, staged, Timing(lambda: next(clock), sleeps.append))
    finally:
        install.swap = real_swap
    assert len(attempts) == 3
    assert sleeps == [install.RETRY_STEP_S, install.RETRY_STEP_S]
    assert _read(folder) == "v2"


def test_a_folder_still_in_use_after_a_minute_gives_up(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    staged = unpack(_zip(tmp_path / "new.zip", {EXE: b"v2"}), folder, EXE)

    def locked(install_dir, new, now, *, timing=None):
        raise PermissionError("in use")

    monkeypatch.setattr(install, "swap", locked)
    clock = iter(x * 10.0 for x in range(100))
    with pytest.raises(SwapFailed, match="stayed in use"):
        swap_when_free(folder, staged, Timing(lambda: next(clock), lambda _s: None))


def test_leftovers_older_than_40_minutes_are_removed_and_the_rest_kept(tmp_path):
    folder = _install(tmp_path, "v2")
    now = time.time()
    old_aside = tmp_path / "Renar.old-1"
    new_aside = tmp_path / "Renar.old-2"
    old_staged = tmp_path / "Renar.new"
    unmarked_aside = tmp_path / "Renar.old-3"
    for path in (old_aside, new_aside, old_staged):
        path.mkdir()
        (path / MARK_NAME).write_text("mark")
        os.utime(path, (now - LEFTOVER_AGE_S - 60, now - LEFTOVER_AGE_S - 60) if path != new_aside else (now, now))
    unmarked_aside.mkdir()  # old, but not made by the updater: never deleted
    os.utime(unmarked_aside, (now - LEFTOVER_AGE_S - 60, now - LEFTOVER_AGE_S - 60))
    other = tmp_path / "Other"
    other.mkdir()
    os.utime(other, (now - 10 * LEFTOVER_AGE_S, now - 10 * LEFTOVER_AGE_S))

    removed = remove_leftovers(folder, now)

    assert sorted(p.name for p in removed) == ["Renar.new", "Renar.old-1"]
    assert new_aside.exists() and other.exists() and folder.exists() and unmarked_aside.exists()


def test_a_good_zip_is_installed_with_exit_0(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    zip_path = _zip(tmp_path / "renar-0.28.0-windows-x64-portable.zip", {EXE: b"v2"})
    monkeypatch.setattr(install.registration, "record_installed", lambda *a, **k: True)
    job = Replacement(folder, zip_path, _blake3(zip_path), EXE, zip_path.name)
    assert replace_installed(job, Timing(lambda: 0.0, lambda _s: None)) == EXIT_OK
    assert _read(folder) == "v2"


def test_a_wrong_blake3_is_refused_with_exit_2_and_nothing_changes(tmp_path):
    folder = _install(tmp_path, "v1")
    zip_path = _zip(tmp_path / "new.zip", {EXE: b"v2"})
    job = Replacement(folder, zip_path, hashlib.sha256(b"x").hexdigest(), EXE, zip_path.name)
    assert replace_installed(job) == EXIT_REFUSED
    assert _read(folder) == "v1"
    assert not stage_dir(folder).exists()


@pytest.mark.parametrize(
    "error",
    [
        RuntimeError("encrypted member"),
        NotImplementedError("compression"),
        zlib.error("bad stream"),
        lzma.LZMAError("bad"),
    ],
)
def test_a_zip_member_zipfile_cannot_read_is_exit_1_and_nothing_changes(tmp_path, monkeypatch, error):
    folder = _install(tmp_path, "v1")
    zip_path = _zip(tmp_path / "new.zip", {EXE: b"v2"})

    def unreadable(*_args):
        raise error

    monkeypatch.setattr(install, "_extract", unreadable)
    job = Replacement(folder, zip_path, _blake3(zip_path), EXE, zip_path.name)
    assert replace_installed(job) == EXIT_FAILED
    assert _read(folder) == "v1"
    assert not stage_dir(folder).exists()


def test_a_zip_that_cannot_be_unpacked_is_exit_1_and_nothing_changes(tmp_path):
    folder = _install(tmp_path, "v1")
    zip_path = _zip(tmp_path / "new.zip", {"data.txt": b"v2"})
    job = Replacement(folder, zip_path, _blake3(zip_path), EXE, zip_path.name)
    assert replace_installed(job) == EXIT_FAILED
    assert _read(folder) == "v1"


def test_a_failed_swap_is_exit_1_and_the_old_folder_is_back(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    zip_path = _zip(tmp_path / "new.zip", {EXE: b"v2"})

    def refuse(*_args):
        raise SwapFailed("the new copy could not be put in place")

    monkeypatch.setattr(install, "swap_when_free", refuse)
    job = Replacement(folder, zip_path, _blake3(zip_path), EXE, zip_path.name)
    assert replace_installed(job) == EXIT_FAILED
    assert _read(folder) == "v1"
    assert not stage_dir(folder).exists()


def test_the_version_is_read_from_a_downloaded_zip_name():
    downloaded = f"{install.DOWNLOAD_PREFIX}renar-0.28.0-windows-x64-portable.zip"
    assert install.version_of_label(downloaded) == "0.28.0"


def test_the_version_is_read_from_a_release_zip_name():
    assert install.version_of_label("renar-0.28.0-linux-x64-portable.zip") == "0.28.0"


def test_the_folder_just_replaced_survives_the_cleanup_even_when_its_own_mtime_is_old(tmp_path):
    folder = _install(tmp_path, "v1")
    long_ago = time.time() - 2 * LEFTOVER_AGE_S
    os.utime(folder, (long_ago, long_ago))  # a folder nothing has changed in for hours: a rename keeps this mtime
    staged = unpack(_zip(tmp_path / "new.zip", {EXE: b"v2"}), folder, EXE)
    now = time.time()
    aside = swap(folder, staged, now)
    assert remove_leftovers(folder, now) == []
    assert (aside / EXE).read_text() == "v1"


def _fake_time() -> Timing:
    """A timing whose clock moves only when the code sleeps, so a 60 s wait takes no real time."""
    now = [0.0]

    def sleep(seconds: float) -> None:
        now[0] += seconds

    return Timing(lambda: now[0], sleep)


def _placing_fails(folder: Path, staged: Path, *, restore_failures: int, monkeypatch) -> dict:
    """Make the move of the new copy fail, and the first `restore_failures` moves of the old copy back fail too."""
    real_replace = os.replace
    seen = {"restores": 0}

    def replace(src, dst):
        if Path(src) == staged:
            raise PermissionError("the new copy is locked")
        if Path(dst) == folder and Path(src).name.startswith(f"{folder.name}{install.ASIDE_MARK}"):
            seen["restores"] += 1
            if seen["restores"] <= restore_failures:
                raise PermissionError("the old copy is locked")
        return real_replace(src, dst)

    monkeypatch.setattr(install.os, "replace", replace)
    return seen


def test_a_failed_restore_is_retried_until_the_old_copy_is_back(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    staged = unpack(_zip(tmp_path / "new.zip", {EXE: b"v2"}), folder, EXE)
    seen = _placing_fails(folder, staged, restore_failures=2, monkeypatch=monkeypatch)
    with pytest.raises(SwapFailed, match="could not be put in place"):
        swap_when_free(folder, staged, _fake_time())
    assert seen["restores"] == 3
    assert _read(folder) == "v1"


def test_a_restore_that_never_works_names_both_paths_and_leaves_the_install_absent(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    staged = unpack(_zip(tmp_path / "new.zip", {EXE: b"v2"}), folder, EXE)
    _placing_fails(folder, staged, restore_failures=10**9, monkeypatch=monkeypatch)
    with pytest.raises(SwapFailed, match="could not be moved back") as info:
        swap_when_free(folder, staged, _fake_time())
    aside = next(folder.parent.glob("Renar.old-*"))
    assert str(aside) in str(info.value) and str(folder) in str(info.value)
    assert (aside / EXE).read_text() == "v1"
    assert not folder.exists()


def test_a_failed_restore_is_one_error_that_names_both_paths(tmp_path, monkeypatch, caplog):
    folder = _install(tmp_path, "v1")
    zip_path = _zip(tmp_path / "renar-0.28.0-windows-x64-portable.zip", {EXE: b"v2"})
    _placing_fails(folder, stage_dir(folder), restore_failures=10**9, monkeypatch=monkeypatch)
    job = Replacement(folder, zip_path, _blake3(zip_path), EXE, zip_path.name)
    with caplog.at_level(logging.ERROR, logger=LOGGER_NAME):
        assert replace_installed(job, _fake_time()) == EXIT_FAILED
    errors = [record.getMessage() for record in caplog.records if record.levelno == logging.ERROR]
    aside = next(folder.parent.glob("Renar.old-*"))
    assert len(errors) == 1
    assert str(aside) in errors[0] and str(folder) in errors[0]


@pytest.mark.parametrize(
    ("label", "version"),
    [
        ("renar-update-renar-0.29.0-rc1-windows-x64-portable.zip", "0.29.0-rc1"),
        ("renar-update-renar-0.28.0-linux-arm64-portable.zip", "0.28.0"),
        ("renar-0.28.0-macos-arm64-portable.zip", "0.28.0"),
        ("not-a-release-name", "not-a-release-name"),
    ],
)
def test_the_version_keeps_a_pre_release_suffix(label, version):
    assert install.version_of_label(label) == version


def _old_leftover(folder: Path, suffix: str) -> Path:
    leftover = folder.with_name(f"{folder.name}.old-{suffix}")
    leftover.mkdir()
    mark(leftover)
    os.utime(leftover, (0, 0))  # 1970: far older than 40 minutes
    return leftover


def test_a_leftover_that_cannot_be_removed_does_not_stop_the_sweep(tmp_path, monkeypatch, caplog):
    folder = _install(tmp_path, "v1")
    stuck, old = _old_leftover(folder, "1"), _old_leftover(folder, "2")
    real_remove = install.remove_marked

    def remove(path):
        if path == stuck:
            raise PermissionError("in use")
        real_remove(path)

    monkeypatch.setattr(install, "remove_marked", remove)
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        assert remove_leftovers(folder, now=2_000_000_000.0) == [old]
    assert stuck.exists() and not old.exists()
    assert "could not remove the old update leftover" in caplog.text


def test_a_zip_swapped_after_the_hash_is_never_extracted(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    good = _zip(tmp_path / "renar-0.28.0-windows-x64-portable.zip", {EXE: b"v2", "data.txt": b"v2"})
    evil = _zip(tmp_path / "evil.zip", {EXE: b"EVIL", "data.txt": b"EVIL"}).read_bytes()
    monkeypatch.setattr(install.registration, "record_installed", lambda *a, **k: True)
    job = Replacement(folder, good, _blake3(good), EXE, good.name)
    real_zip_file = zipfile.ZipFile

    def swap_then_open(source, *args, **kwargs):
        # the same user replaces the cached zip between the hash and the extraction
        good.write_bytes(evil)
        return real_zip_file(source, *args, **kwargs)

    monkeypatch.setattr(zipfile, "ZipFile", swap_then_open)
    assert replace_installed(job, Timing(lambda: 0.0, lambda _s: None)) == EXIT_OK
    assert _read(folder) == "v2"
    assert (folder / "data.txt").read_text() == "v2"


def test_the_download_is_read_once_and_the_bytes_are_what_gets_extracted(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    good = _zip(tmp_path / "new.zip", {EXE: b"v2"})
    seen = []
    real_read = install.read_download

    def read_once(path):
        data = real_read(path)
        seen.append(data)
        return data

    monkeypatch.setattr(install, "read_download", read_once)
    monkeypatch.setattr(install.registration, "record_installed", lambda *a, **k: True)
    job = Replacement(folder, good, _blake3(good), EXE, good.name)
    assert replace_installed(job, Timing(lambda: 0.0, lambda _s: None)) == EXIT_OK
    assert seen == [good.read_bytes()]
    assert _read(folder) == "v2"


def test_a_download_over_the_release_cap_is_refused_before_it_is_unpacked(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    zip_path = _zip(tmp_path / "new.zip", {EXE: b"v2"})
    monkeypatch.setattr(install, "MAX_RELEASE_BYTES", 16)
    job = Replacement(folder, zip_path, _blake3(zip_path), EXE, zip_path.name)
    assert replace_installed(job) == EXIT_REFUSED
    assert _read(folder) == "v1"
    assert not stage_dir(folder).exists()
