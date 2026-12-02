#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/11/29 16:25:50.750348

Abandoned web uploads are swept from the shared uploads folder: a file whose
upload URL has expired (and that nobody is writing) goes, while a fresh one, a
file the app did not name, and a folder are left alone.
"""

import os
import uuid

import pytest

from views.file_intake import _UPLOAD_URL_TTL_S, sweep_stale_uploads


def _stored(folder, age_s: float, now: float):
    path = folder / uuid.uuid4().hex
    path.write_bytes(b"partial")
    os.utime(path, (now - age_s, now - age_s))
    return path


@pytest.fixture
def now() -> float:
    return 1_800_000_000.0


def test_an_expired_upload_is_removed(tmp_path, now):
    stale = _stored(tmp_path, _UPLOAD_URL_TTL_S + 60, now)
    assert sweep_stale_uploads(tmp_path, now=now) == 1
    assert not stale.exists()


def test_a_fresh_upload_is_kept(tmp_path, now):
    fresh = _stored(tmp_path, _UPLOAD_URL_TTL_S - 60, now)
    assert sweep_stale_uploads(tmp_path, now=now) == 0
    assert fresh.exists()


def test_a_file_the_app_did_not_name_is_never_touched(tmp_path, now):
    keep = tmp_path / "notes.txt"
    keep.write_bytes(b"x")
    os.utime(keep, (now - 10 * _UPLOAD_URL_TTL_S, now - 10 * _UPLOAD_URL_TTL_S))
    assert sweep_stale_uploads(tmp_path, now=now) == 0
    assert keep.exists()


def test_a_subfolder_is_never_removed(tmp_path, now):
    folder = tmp_path / ("a" * 32)
    folder.mkdir()
    os.utime(folder, (now - 10 * _UPLOAD_URL_TTL_S, now - 10 * _UPLOAD_URL_TTL_S))
    assert sweep_stale_uploads(tmp_path, now=now) == 0
    assert folder.exists()


def test_only_the_stale_ones_go_when_both_are_present(tmp_path, now):
    stale = _stored(tmp_path, _UPLOAD_URL_TTL_S * 2, now)
    fresh = _stored(tmp_path, 5, now)
    assert sweep_stale_uploads(tmp_path, now=now) == 1
    assert not stale.exists()
    assert fresh.exists()


def test_a_missing_folder_is_logged_not_raised(tmp_path, caplog):
    missing = tmp_path / "gone"
    assert sweep_stale_uploads(missing) == 0
    assert "could not list" in caplog.text
