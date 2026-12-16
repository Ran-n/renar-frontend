#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:45:12.703648
Revised: 2026/12/14 03:29:12.815405

The replacement helper (`update/helper.py`) and the choices file (`update/store.py`): the `--replace-installed`
argument handling and exit code, the copy the app runs from (and its working folder), the plain or elevated start, the
restart of the installed exe, and the cleanup of old helper copies.
"""

import logging
import os
import sys
import tempfile
from pathlib import Path

import pytest

from update import LOGGER_NAME, helper
from update.helper import FLAG, HELPER_BOOTSTRAP, HELPER_INTERPRETER, run_from_argv, start_replacement
from update.install import EXIT_FAILED, EXIT_OK, EXIT_REFUSED, Replacement
from update.marked_folders import mark
from update.store import CHOICES_FILENAME, Choices, ChoiceStore


@pytest.fixture(autouse=True)
def _isolate_process(monkeypatch, tmp_path):
    """`run_from_argv` changes the working folder and logs to a file: both are put back after each test."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(helper, "_log_to_temp", lambda: None)


def test_a_helper_call_without_the_runner_name_is_refused_without_restart(tmp_path, monkeypatch):
    restarts: list[Path] = []
    monkeypatch.setattr(helper, "_restart", restarts.append)
    assert run_from_argv([FLAG, str(tmp_path), str(tmp_path / "z.zip"), "00"]) == EXIT_REFUSED
    assert restarts == []


def test_a_runner_name_that_is_a_path_is_refused(tmp_path, monkeypatch):
    restarts: list[Path] = []
    monkeypatch.setattr(helper, "_restart", restarts.append)
    assert run_from_argv([FLAG, str(tmp_path), str(tmp_path / "z.zip"), "00", "..\\evil.exe"]) == EXIT_REFUSED
    assert restarts == []


def test_the_helper_bootstrap_puts_the_copy_code_and_packages_first():
    assert HELPER_INTERPRETER == "python.exe"
    assert "sys.path[0:0]" in HELPER_BOOTSTRAP and "from update.helper import run_from_argv" in HELPER_BOOTSTRAP


def test_a_helper_call_with_missing_values_is_refused_without_restart(monkeypatch):
    restarts: list[Path] = []
    monkeypatch.setattr(helper, "_restart", restarts.append)
    assert run_from_argv(["renar.exe", FLAG, "only-one"]) == EXIT_REFUSED
    assert restarts == []


def test_a_successful_helper_call_deletes_the_download_and_restarts(tmp_path, monkeypatch):
    install_dir, download = tmp_path / "Renar", tmp_path / "renar-0.28.0-windows-x64-portable.zip"
    download.write_bytes(b"zip")
    jobs: list[Replacement] = []
    restarts: list[Path] = []
    monkeypatch.setattr(helper, "replace_installed", lambda job: jobs.append(job) or EXIT_OK)
    monkeypatch.setattr(helper, "_restart", restarts.append)
    monkeypatch.setattr(sys, "executable", str(install_dir / "renar.exe"))

    code = run_from_argv(["renar.exe", FLAG, str(install_dir), str(download), "ab" * 32, "renar-frontend.exe"])

    assert code == EXIT_OK
    assert jobs[0].install_dir == install_dir and jobs[0].blake3_hex == "ab" * 32
    assert jobs[0].exe_name == "renar-frontend.exe"
    assert not download.exists()
    assert restarts == [install_dir / "renar-frontend.exe"]


def test_a_refused_helper_call_keeps_the_download_and_still_restarts(tmp_path, monkeypatch):
    install_dir, download = tmp_path / "Renar", tmp_path / "z.zip"
    download.write_bytes(b"zip")
    restarts: list[Path] = []
    monkeypatch.setattr(helper, "replace_installed", lambda job: EXIT_REFUSED)
    monkeypatch.setattr(helper, "_restart", restarts.append)
    monkeypatch.setattr(sys, "executable", str(install_dir / "renar.exe"))

    assert (
        run_from_argv(["renar.exe", FLAG, str(install_dir), str(download), "00", "renar-frontend.exe"]) == EXIT_REFUSED
    )
    assert download.exists()
    assert restarts == [install_dir / "renar-frontend.exe"]


def _fake_start(monkeypatch, elevated: bool, calls: list):
    monkeypatch.setattr(helper, "_copy_of_install", lambda folder: Path(folder).parent / "copy")
    monkeypatch.setattr(helper, "needs_elevation", lambda folder: elevated)
    monkeypatch.setattr(helper, "_launch_detached", lambda exe, args, cwd: calls.append(("plain", exe, args, cwd)))
    monkeypatch.setattr(helper, "start_elevated", lambda exe, args, cwd: calls.append(("elevated", exe, args, cwd)))


def test_a_user_folder_is_replaced_by_a_plain_start_of_the_copy(tmp_path, monkeypatch):
    calls: list = []
    _fake_start(monkeypatch, elevated=False, calls=calls)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "renar.exe"))
    start_replacement(tmp_path / "Renar", tmp_path / "z.zip", "ff")
    kind, exe, args, cwd = calls[0]
    assert cwd == tmp_path / "copy"  # the helper starts from its copy, never the installed folder
    assert kind == "plain"
    assert exe == tmp_path / "copy" / "app" / HELPER_INTERPRETER
    assert args == [
        "-I",
        "-c",
        HELPER_BOOTSTRAP,
        FLAG,
        str(tmp_path / "Renar"),
        str(tmp_path / "z.zip"),
        "ff",
        "renar.exe",
    ]


def test_an_all_users_folder_is_replaced_by_the_elevated_helper(tmp_path, monkeypatch):
    calls: list = []
    _fake_start(monkeypatch, elevated=True, calls=calls)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "renar.exe"))
    start_replacement(tmp_path / "Renar", tmp_path / "z.zip", "ff")
    assert calls[0][0] == "elevated"


def test_a_writable_folder_needs_no_elevation(tmp_path):
    assert helper.needs_elevation(tmp_path / "Renar") is False


def test_old_helper_copies_are_removed_after_40_minutes(tmp_path, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    old, fresh = tmp_path / f"{helper.HELPER_PREFIX}old", tmp_path / f"{helper.HELPER_PREFIX}new"
    old.mkdir()
    fresh.mkdir()
    now = 2_000_000_000.0
    import os

    os.utime(old, (now - helper.HELPER_AGE_S - 5, now - helper.HELPER_AGE_S - 5))
    os.utime(fresh, (now, now))
    assert helper.remove_old_helpers(now) == 1
    assert not old.exists() and fresh.exists()


def test_a_missing_installed_exe_is_logged_and_not_started(tmp_path, monkeypatch):
    started: list = []
    monkeypatch.setattr(helper.subprocess, "Popen", lambda *a, **k: started.append(a))
    helper._restart(tmp_path / "missing.exe")
    assert started == []


def test_choices_default_to_auto_and_round_trip(tmp_path):
    store = ChoiceStore(tmp_path / CHOICES_FILENAME)
    assert store.load() == Choices()
    store.save(Choices(auto=False, skipped="0.28.0"))
    assert ChoiceStore(tmp_path / CHOICES_FILENAME).load() == Choices(auto=False, skipped="0.28.0")


def test_an_unreadable_choices_file_gives_the_defaults(tmp_path):
    path = tmp_path / CHOICES_FILENAME
    path.write_text("{not json", encoding="utf-8")
    assert ChoiceStore(path).load() == Choices()


def test_the_helper_logs_its_argv_executable_and_exit_code(tmp_path, monkeypatch, caplog):
    install_dir, download = tmp_path / "Renar", tmp_path / "z.zip"
    download.write_bytes(b"zip")
    monkeypatch.setattr(helper, "replace_installed", lambda job: EXIT_REFUSED)
    monkeypatch.setattr(helper, "_restart", lambda exe: None)
    monkeypatch.setattr(sys, "executable", str(install_dir / "renar.exe"))
    argv = ["renar.exe", FLAG, str(install_dir), str(download), "00", "renar-frontend.exe"]

    with caplog.at_level("INFO", logger=LOGGER_NAME):
        run_from_argv(argv)

    messages = [record.getMessage() for record in caplog.records]
    assert any(m.startswith("update helper started: argv=") and str(install_dir) in m for m in messages)
    assert any(f"executable={install_dir / 'renar.exe'}" in m for m in messages)
    assert "update helper exits with code 2" in messages


def test_old_helper_copies_that_cannot_be_removed_are_logged_and_the_rest_are_removed(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    now = 2_000_000_000.0
    stuck, old = tmp_path / f"{helper.HELPER_PREFIX}stuck", tmp_path / f"{helper.HELPER_PREFIX}old"
    for copy in (stuck, old):
        copy.mkdir()
        os.utime(copy, (now - helper.HELPER_AGE_S - 5, now - helper.HELPER_AGE_S - 5))
    real_rmtree = helper.shutil.rmtree

    def rmtree(path, *args, **kwargs):
        if Path(path) == stuck:
            raise PermissionError("in use")
        return real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(helper.shutil, "rmtree", rmtree)
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        assert helper.remove_old_helpers(now) == 1
    assert stuck.exists() and not old.exists()
    assert "could not remove the old update helper copy" in caplog.text


def test_a_temp_folder_that_cannot_be_listed_is_logged_and_nothing_raises(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))

    def unlistable(self, pattern):
        raise PermissionError("denied")

    monkeypatch.setattr(Path, "glob", unlistable)
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        assert helper.remove_old_helpers(2_000_000_000.0) == 0
    assert "could not list the temporary folder" in caplog.text


def test_after_a_failed_replacement_the_old_copy_is_started_when_the_install_is_missing(tmp_path, monkeypatch):
    install_dir = tmp_path / "Renar"  # missing: the old copy could not be moved back
    aside = tmp_path / "Renar.old-1700000000"
    aside.mkdir()
    (aside / "renar-frontend.exe").write_text("v1")
    restarts: list = []
    monkeypatch.setattr(helper, "replace_installed", lambda job: EXIT_FAILED)
    monkeypatch.setattr(helper, "_restart", restarts.append)
    download = tmp_path / "renar-update-renar-0.28.0-windows-x64-portable.zip"
    code = run_from_argv([FLAG, str(install_dir), str(download), "00", "renar-frontend.exe"])
    assert code == EXIT_FAILED
    assert restarts == [aside / "renar-frontend.exe"]


def test_the_installed_exe_is_started_before_any_old_copy(tmp_path):
    install_dir = tmp_path / "Renar"
    install_dir.mkdir()
    (install_dir / "renar-frontend.exe").write_text("v2")
    old = tmp_path / "Renar.old-9"
    old.mkdir()
    (old / "renar-frontend.exe").write_text("v1")
    assert helper._launch_target(install_dir, "renar-frontend.exe") == install_dir / "renar-frontend.exe"


def test_the_newest_unmarked_old_copy_is_chosen_and_a_marked_one_never(tmp_path):
    install_dir = tmp_path / "Renar"  # missing
    for stamp in ("100", "200", "300"):
        (tmp_path / f"Renar.old-{stamp}").mkdir()
        (tmp_path / f"Renar.old-{stamp}" / "renar-frontend.exe").write_text("v")
    mark(tmp_path / "Renar.old-300")  # marked: a leftover the sweep deletes, so never started
    chosen = helper._launch_target(install_dir, "renar-frontend.exe")
    assert chosen == tmp_path / "Renar.old-200" / "renar-frontend.exe"


def test_with_no_old_copy_the_installed_path_is_named_so_its_restart_logs_it_missing(tmp_path):
    install_dir = tmp_path / "Renar"
    assert helper._launch_target(install_dir, "renar-frontend.exe") == install_dir / "renar-frontend.exe"


def test_a_folder_not_named_by_the_swap_is_never_started(tmp_path):
    install_dir = tmp_path / "Renar"  # missing
    other = tmp_path / "Renar.old-backup"  # someone's own copy: no swap time in its name
    other.mkdir()
    (other / "renar-frontend.exe").write_text("v0")
    assert helper._launch_target(install_dir, "renar-frontend.exe") == install_dir / "renar-frontend.exe"


def test_a_link_named_like_an_old_copy_is_never_started(tmp_path, monkeypatch):
    install_dir = tmp_path / "Renar"  # missing
    link = tmp_path / "Renar.old-500"
    link.mkdir()
    (link / "renar-frontend.exe").write_text("elsewhere")
    monkeypatch.setattr(Path, "is_symlink", lambda self: self == link)  # real links need a privilege on Windows
    assert helper._launch_target(install_dir, "renar-frontend.exe") == install_dir / "renar-frontend.exe"
