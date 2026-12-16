#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 02:05:00.000000
Revised: 2026/12/14 03:22:14.148873

The desktop update's folder marks and size cap (`update/install.py`, marks in `update/marked_folders.py`): only folders
the updater made are unpacked over or deleted, the installed copy is never marked, and a zip that unpacks past the cap
is refused before it is written.
"""

import io
import logging
import os
import time
import zipfile
from pathlib import Path

import pytest

from update import install, marked_folders
from update.install import (
    LEFTOVER_AGE_S,
    _copy_capped,
    remove_leftovers,
    stage_dir,
    swap,
    unpack,
)
from update.marked_folders import MARK_NAME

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
    (folder / EXE).write_text(text)
    return folder


def test_an_unmarked_staging_folder_in_the_way_is_refused_and_left_alone(tmp_path):
    folder = _install(tmp_path, "v1")
    in_the_way = stage_dir(folder)
    in_the_way.mkdir()
    (in_the_way / "precious.txt").write_text("someone else's")
    zip_path = _zip(tmp_path / "new.zip", {EXE: b"v2"})
    with pytest.raises(FileExistsError, match="not made by the updater"):
        unpack(zip_path, folder, EXE)
    assert (in_the_way / "precious.txt").read_text() == "someone else's"


def test_an_empty_staging_folder_left_by_a_stop_mid_removal_is_replaced(tmp_path):
    # the mark is removed just before the folder: a stop in between leaves it empty and unmarked
    folder = _install(tmp_path, "v1")
    stage_dir(folder).mkdir()
    staged = unpack(_zip(tmp_path / "new.zip", {EXE: b"v2"}), folder, EXE)
    assert (staged / EXE).read_bytes() == b"v2"
    assert (staged / MARK_NAME).is_file()


def test_a_link_in_the_way_is_refused_and_its_marked_target_kept(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    target = tmp_path / "elsewhere"
    target.mkdir()
    (target / MARK_NAME).write_text("mark")
    (target / "precious.txt").write_text("keep")
    link = stage_dir(folder)
    link.mkdir()  # stands in for the link: creating real symlinks needs a privilege on Windows
    monkeypatch.setattr(Path, "is_symlink", lambda self: self == link)
    (link / MARK_NAME).write_text("mark")
    (link / "precious.txt").write_text("keep")
    with pytest.raises(FileExistsError, match="not made by the updater"):
        unpack(_zip(tmp_path / "new.zip", {EXE: b"v2"}), folder, EXE)
    assert (link / "precious.txt").read_text() == "keep"


def test_a_marked_staging_folder_from_an_interrupted_run_is_replaced(tmp_path):
    folder = _install(tmp_path, "v1")
    stale = stage_dir(folder)
    stale.mkdir()
    (stale / MARK_NAME).write_text("mark")
    (stale / "old.txt").write_text("left over")
    staged = unpack(_zip(tmp_path / "new.zip", {EXE: b"v2"}), folder, EXE)
    assert (staged / EXE).read_bytes() == b"v2"
    assert not (staged / "old.txt").exists()
    assert (staged / MARK_NAME).is_file()


def test_the_staged_folder_carries_the_mark_until_it_is_installed(tmp_path):
    folder = _install(tmp_path, "v1")
    staged = unpack(_zip(tmp_path / "new.zip", {EXE: b"v2"}), folder, EXE)
    assert (staged / MARK_NAME).is_file()
    aside = swap(folder, staged, now=1_700_000_000.0)
    assert not (folder / MARK_NAME).exists()  # the installed copy is never a leftover
    assert (aside / MARK_NAME).is_file()  # the copy moved aside is one the updater may delete


def test_a_failed_swap_restores_the_old_folder_without_a_mark(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    staged = unpack(_zip(tmp_path / "new.zip", {EXE: b"v2"}), folder, EXE)

    def refuse(src, dst):
        raise OSError("held open")

    real_replace = install.os.replace

    def replace(src, dst):
        if Path(src) == staged:
            refuse(src, dst)
        real_replace(src, dst)

    monkeypatch.setattr(install.os, "replace", replace)
    with pytest.raises(install.SwapFailed):
        swap(folder, staged, now=1_700_000_000.0)
    assert (folder / EXE).read_text() == "v1"
    assert not (folder / MARK_NAME).exists()


def test_a_leftover_the_updater_did_not_make_is_logged_and_kept(tmp_path, caplog):
    folder = _install(tmp_path, "v2")
    unmarked = tmp_path / "Renar.new"
    unmarked.mkdir()
    old = time.time() - LEFTOVER_AGE_S - 60
    install.os.utime(unmarked, (old, old))
    with caplog.at_level(logging.WARNING):
        assert remove_leftovers(folder, time.time()) == []
    assert unmarked.exists()
    assert "not an update leftover" in caplog.text


def test_a_zip_declaring_more_than_the_cap_is_refused_before_anything_is_written(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    monkeypatch.setattr(install, "MAX_UNPACKED_BYTES", 10)
    zip_path = _zip(tmp_path / "big.zip", {EXE: b"x" * 64})
    with pytest.raises(ValueError, match="byte limit"):
        unpack(zip_path, folder, EXE)
    assert not stage_dir(folder).exists()


def test_copying_counts_the_bytes_it_writes_and_stops_past_the_budget():
    sink = io.BytesIO()
    assert _copy_capped(io.BytesIO(b"abcdef"), sink, 6) == 6
    assert sink.getvalue() == b"abcdef"
    with pytest.raises(ValueError, match="byte limit"):
        _copy_capped(io.BytesIO(b"abcdefg"), io.BytesIO(), 6)


def test_a_zip_may_not_carry_the_updater_mark(tmp_path):
    folder = _install(tmp_path, "v1")
    zip_path = _zip(tmp_path / "mark.zip", {EXE: b"v2", MARK_NAME: b"spoof"})
    with pytest.raises(ValueError, match="writes outside"):
        unpack(zip_path, folder, EXE)
    assert not stage_dir(folder).exists()


def _held_folder(path: Path) -> Path:
    """A marked folder with one file that cannot be deleted (the unlink of `held.dll` is refused)."""
    path.mkdir()
    (path / MARK_NAME).write_text("mark")
    (path / "free.txt").write_text("free")
    (path / "held.dll").write_text("held")
    return path


def _refuse_held(monkeypatch) -> None:
    real_unlink = os.unlink

    def unlink(path, *args, **kwargs):
        if Path(path).name == "held.dll":
            raise PermissionError(13, "held open by another process", str(path))
        return real_unlink(path, *args, **kwargs)

    monkeypatch.setattr(os, "unlink", unlink)


def test_a_partial_delete_keeps_the_mark_so_a_later_unpack_finishes_it(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    staged = _held_folder(stage_dir(folder))
    zip_path = _zip(tmp_path / "new.zip", {EXE: b"v2"})
    _refuse_held(monkeypatch)
    with pytest.raises(OSError, match="could not be deleted"):
        unpack(zip_path, folder, EXE)
    assert (staged / MARK_NAME).is_file()  # the mark outlives the partial delete
    assert (staged / "held.dll").exists() and not (staged / "free.txt").exists()
    monkeypatch.undo()
    assert unpack(zip_path, folder, EXE) == staged
    assert (staged / EXE).read_bytes() == b"v2"


def test_a_partial_delete_leaves_a_folder_the_sweep_finishes_once_free(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v2")
    aside = _held_folder(tmp_path / "Renar.old-1")
    _refuse_held(monkeypatch)
    with pytest.raises(OSError):
        marked_folders.remove_marked(aside)
    assert (aside / MARK_NAME).is_file()
    monkeypatch.undo()
    now = time.time()
    os.utime(aside, (now - LEFTOVER_AGE_S - 60, now - LEFTOVER_AGE_S - 60))
    assert remove_leftovers(folder, now) == [aside]
    assert not aside.exists()


def _refuse_rmdir(monkeypatch) -> None:
    def rmdir(path):
        raise PermissionError(32, "folder in use", str(path))

    monkeypatch.setattr(type(Path()), "rmdir", rmdir)


def test_a_folder_whose_removal_fails_is_marked_again_so_the_next_unpack_finishes_it(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    staged = stage_dir(folder)
    staged.mkdir()
    (staged / MARK_NAME).write_text("mark")
    (staged / "old.txt").write_text("left over")
    zip_path = _zip(tmp_path / "new.zip", {EXE: b"v2"})
    _refuse_rmdir(monkeypatch)
    with pytest.raises(PermissionError):
        unpack(zip_path, folder, EXE)
    assert (staged / MARK_NAME).is_file()  # without the mark the folder would block every later unpack
    monkeypatch.undo()
    assert unpack(zip_path, folder, EXE) == staged
    assert (staged / EXE).read_bytes() == b"v2"
    assert not (staged / "old.txt").exists()


def test_a_removal_that_cannot_be_re_marked_is_logged_and_its_error_still_goes_up(tmp_path, monkeypatch, caplog):
    folder = tmp_path / "Renar.new"
    folder.mkdir()
    (folder / MARK_NAME).write_text("mark")
    _refuse_rmdir(monkeypatch)

    def no_mark(path):
        raise OSError("disk full")

    monkeypatch.setattr(marked_folders, "mark", no_mark)
    with caplog.at_level(logging.ERROR), pytest.raises(PermissionError):
        marked_folders.remove_marked(folder)
    assert "again after its removal failed" in caplog.text
    assert folder.is_dir()


def test_a_swap_whose_old_copy_cannot_go_back_keeps_it_unmarked_and_names_both_paths(tmp_path, monkeypatch):
    folder = _install(tmp_path, "v1")
    staged = unpack(_zip(tmp_path / "new.zip", {EXE: b"v2"}), folder, EXE)
    now = 1_700_000_000.0
    aside = tmp_path / f"Renar{install.ASIDE_MARK}{int(now)}"
    real_replace = install.os.replace

    def replace(src, dst):
        if Path(src) in (staged, aside):  # the new copy into place, and the old one back, both refused
            raise OSError("held open")
        real_replace(src, dst)

    monkeypatch.setattr(install.os, "replace", replace)
    with pytest.raises(install.SwapFailed, match="stays at") as info:
        swap(folder, staged, now=now)
    assert str(aside) in str(info.value) and str(folder) in str(
        info.value
    )  # replace_installed logs this once, at ERROR
    assert (aside / EXE).read_text() == "v1"
    assert not folder.exists()
    assert not (aside / MARK_NAME).exists()  # unmarked: the updater never counts it as a leftover
    monkeypatch.undo()
    far_future = now + LEFTOVER_AGE_S + 60
    assert remove_leftovers(folder, far_future) == []
    assert (aside / EXE).read_text() == "v1"
