#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:21:11.854991
Revised: 2026/12/14 18:34:27.892387

The pending marker of a replacement: the app writes it before the helper starts, the helper clears it once it has an
outcome, and a helper that dies before that leaves it behind. The next start names such an install as not installed,
once the marker is older than a few minutes and the running version is still the one it replaced.
"""

import json
import logging
import time

import pytest
from test_desktop_update_controller import _fetch_ok, _run_download, _updater

from update import LOGGER_NAME, download_job, helper
from update.controller import InstallProblem
from update.helper import FLAG, run_from_argv
from update.install import EXIT_FAILED, EXIT_OK
from update.last_install import (
    PENDING_GRACE_S,
    PENDING_NAME,
    mark_pending_install,
    take_abandoned_install,
    take_not_installed,
)

pytestmark = pytest.mark.usefixtures("trust_test_key")

NOW = 1_000_000.0
ZIP = "renar-update-renar-0.28.0-windows-x64-portable.zip"


def _marker(folder, *, version="0.28.0", replaced="0.27.5", started=NOW):
    folder.mkdir(parents=True, exist_ok=True)
    payload = {"version": version, "from": replaced, "time": started}
    (folder / PENDING_NAME).write_text(json.dumps(payload), encoding="utf-8")
    return folder / PENDING_NAME


def test_marking_names_the_new_version_the_replaced_one_and_the_time(tmp_path):
    mark_pending_install(tmp_path, "0.28.0", "0.27.5")
    data = json.loads((tmp_path / PENDING_NAME).read_text(encoding="utf-8"))
    assert (data["version"], data["from"]) == ("0.28.0", "0.27.5")
    assert abs(data["time"] - time.time()) < 60


def test_an_old_marker_for_the_running_version_is_reported_once_and_deleted(tmp_path):
    path = _marker(tmp_path, started=NOW - PENDING_GRACE_S - 1)
    assert take_abandoned_install(tmp_path, "0.27.5", now=NOW) == "0.28.0"
    assert not path.exists()
    assert take_abandoned_install(tmp_path, "0.27.5", now=NOW) is None


def test_a_marker_from_the_future_is_reported_not_waited_for(tmp_path):
    path = _marker(tmp_path, started=NOW + 3600)  # the clock was set back since it was written
    assert take_abandoned_install(tmp_path, "0.27.5", now=NOW) == "0.28.0"
    assert not path.exists()


def test_a_young_marker_is_left_for_a_helper_that_may_still_be_running(tmp_path):
    path = _marker(tmp_path, started=NOW - 10)
    assert take_abandoned_install(tmp_path, "0.27.5", now=NOW) is None
    assert path.exists()


def test_a_marker_for_an_install_that_went_through_is_deleted_silently(tmp_path):
    path = _marker(tmp_path, started=NOW - PENDING_GRACE_S - 1)
    assert take_abandoned_install(tmp_path, "0.28.0", now=NOW) is None
    assert not path.exists()


def test_an_unreadable_marker_is_logged_deleted_and_ignored(tmp_path, caplog):
    (tmp_path / PENDING_NAME).write_text("not json", encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        assert take_abandoned_install(tmp_path, "0.27.5", now=NOW) is None
    assert not (tmp_path / PENDING_NAME).exists()
    assert any("it is ignored" in record.getMessage() for record in caplog.records)


def test_no_marker_means_nothing_to_report(tmp_path):
    assert take_abandoned_install(tmp_path, "0.27.5", now=NOW) is None


def test_the_marker_is_written_before_the_helper_starts_and_cleared_when_the_start_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(download_job, "fetch", _fetch_ok)
    updates = tmp_path / "cache" / "updates"
    seen: list[bool] = []

    def refused(*_args):
        seen.append((updates / PENDING_NAME).is_file())
        raise PermissionError("refused")

    updater = _updater(tmp_path, install=refused)
    updater.check_now()
    _run_download(updater)
    assert updater.install_now() is InstallProblem.NO_PERMISSION
    assert seen == [True]
    assert not (updates / PENDING_NAME).exists()


def test_a_start_that_fails_with_an_os_error_leaves_no_marker(tmp_path, monkeypatch):
    monkeypatch.setattr(download_job, "fetch", _fetch_ok)

    def missing(*_args):
        raise OSError("no helper")

    updater = _updater(tmp_path, install=missing)
    updater.check_now()
    _run_download(updater)
    assert updater.install_now() is InstallProblem.START_FAILED
    assert not (tmp_path / "cache" / "updates" / PENDING_NAME).exists()


def test_the_next_start_names_an_install_whose_helper_never_finished(tmp_path):
    _marker(tmp_path / "cache" / "updates", started=time.time() - PENDING_GRACE_S - 60)
    assert _updater(tmp_path).snapshot().not_installed == "0.28.0"
    assert _updater(tmp_path).snapshot().not_installed is None


def test_the_next_start_does_not_name_a_young_marker(tmp_path):
    _marker(tmp_path / "cache" / "updates", started=time.time() - 10)
    assert _updater(tmp_path).snapshot().not_installed is None


@pytest.fixture
def helper_run(tmp_path, monkeypatch):
    """`run_from_argv` with the working folder, log and restart put aside; returns the updates folder and the zip."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(helper, "_log_to_temp", lambda: None)
    monkeypatch.setattr(helper, "_restart", lambda _exe: None)
    updates = tmp_path / "updates"
    updates.mkdir()
    download = updates / ZIP
    download.write_bytes(b"zip")
    return updates, download


def _call(download):
    return run_from_argv([FLAG, "C:/Renar", str(download), "00" * 32, "renar.exe"])


def test_a_successful_helper_clears_the_marker(helper_run, monkeypatch):
    updates, download = helper_run
    mark_pending_install(updates, "0.28.0", "0.27.5")
    monkeypatch.setattr(helper, "replace_installed", lambda _job: EXIT_OK)
    assert _call(download) == EXIT_OK
    assert not (updates / PENDING_NAME).exists()
    assert take_not_installed(updates) is None


def test_a_failed_helper_replaces_the_marker_with_the_record(helper_run, monkeypatch):
    updates, download = helper_run
    mark_pending_install(updates, "0.28.0", "0.27.5")
    monkeypatch.setattr(helper, "replace_installed", lambda _job: EXIT_FAILED)
    assert _call(download) == EXIT_FAILED
    assert not (updates / PENDING_NAME).exists()
    assert take_not_installed(updates) == "0.28.0"


def test_a_helper_that_dies_before_its_outcome_leaves_the_marker_for_the_next_start(helper_run, monkeypatch):
    updates, download = helper_run
    mark_pending_install(updates, "0.28.0", "0.27.5")

    def dies(_job):
        raise ImportError("broken copy")

    monkeypatch.setattr(helper, "replace_installed", dies)
    with pytest.raises(ImportError):
        _call(download)
    assert (updates / PENDING_NAME).is_file()
    assert take_abandoned_install(updates, "0.27.5", now=time.time() + PENDING_GRACE_S + 1) == "0.28.0"
