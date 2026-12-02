#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 22:29:47.980475
Revised: 2026/11/29 22:29:47.980475

The upload sweep of a file picker: it runs on a worker thread, deletes only the uploads
nobody is waiting for, and a failure is logged rather than raised into the thread.
"""

import logging
import os
from unittest.mock import MagicMock, patch

import views.file_intake as file_intake


def test_the_sweep_is_started_on_a_worker_thread(tmp_path):
    page = MagicMock()
    file_intake.sweep_in_background(page, tmp_path)
    page.run_thread.assert_called_once_with(file_intake._sweep_logged, tmp_path)


def test_a_failing_sweep_is_logged_and_not_raised(tmp_path, caplog):
    with (
        patch.object(file_intake, "sweep_stale_uploads", side_effect=RuntimeError("disk")),
        caplog.at_level(logging.WARNING, logger="views.file_intake"),
    ):
        file_intake._sweep_logged(tmp_path)
    assert "could not sweep stale uploads" in caplog.text
    assert any(record.exc_info for record in caplog.records)


def test_a_sweep_removes_only_the_stale_uploads(tmp_path):
    old = tmp_path / ("0" * 32)
    old.write_bytes(b"x")
    os.utime(old, (0, 0))
    fresh = tmp_path / ("1" * 32)
    fresh.write_bytes(b"y")
    other = tmp_path / "notes.txt"
    other.write_bytes(b"z")
    os.utime(other, (0, 0))
    assert file_intake.sweep_stale_uploads(tmp_path) == 1
    assert not old.exists()
    assert fresh.exists()
    assert other.exists()
