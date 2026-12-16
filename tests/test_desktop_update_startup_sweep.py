#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 03:22:16.384999
Revised: 2026/12/14 17:33:03.556621

The start-up sweeps of the desktop updater (`update/runtime.py`): the old helper copies and the swap leftovers beside
the install folder. One failing never stops the other, and an install folder that needs administrator rights is not
swept by an unelevated app.
"""

import logging
import os
from pathlib import Path

import pytest

from update import LOGGER_NAME, install, runtime
from update.marked_folders import mark


@pytest.fixture
def install_dir(tmp_path, monkeypatch) -> Path:
    monkeypatch.setattr(runtime, "remove_old_helpers", lambda: 0)
    monkeypatch.setattr(runtime, "needs_elevation", lambda _folder: False)
    folder = tmp_path / "Renar"
    folder.mkdir()
    return folder


def _old_leftover(folder: Path, suffix: str) -> Path:
    leftover = folder.with_name(f"{folder.name}.old-{suffix}")
    leftover.mkdir()
    mark(leftover)
    os.utime(leftover, (0, 0))  # 1970: far older than 40 minutes
    return leftover


def test_each_start_sweeps_the_marked_leftovers_beside_the_install(install_dir):
    leftover = _old_leftover(install_dir, "1")
    runtime._sweep_old_copies(install_dir)
    assert not leftover.exists()


def test_a_failing_helper_sweep_does_not_stop_the_leftover_sweep(install_dir, monkeypatch, caplog):
    leftover = _old_leftover(install_dir, "1")

    def broken():
        raise OSError("temp folder gone")

    monkeypatch.setattr(runtime, "remove_old_helpers", broken)
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        runtime._sweep_old_copies(install_dir)
    assert not leftover.exists()
    assert "could not sweep the old update helper copies" in caplog.text


def test_a_failing_leftover_sweep_is_logged_and_never_raised(install_dir, monkeypatch, caplog):
    def broken(_folder, _now):
        raise OSError("listing failed")

    monkeypatch.setattr(install, "remove_leftovers", broken)
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        runtime._sweep_old_copies(install_dir)
    assert "could not clean up the old update leftovers" in caplog.text


def test_an_install_that_needs_administrator_rights_is_not_swept_by_an_unelevated_app(install_dir, monkeypatch):
    monkeypatch.setattr(runtime, "needs_elevation", lambda _folder: True)
    leftover = _old_leftover(install_dir, "1")
    runtime._sweep_old_copies(install_dir)
    assert leftover.exists()
