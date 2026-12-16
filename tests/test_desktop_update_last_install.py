#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 11:23:52.531848
Revised: 2026/12/10 11:36:54.033655

The "not installed" marker: a replacement that exits 1 or 2 leaves `last-install.json` for the next start,
which reads it once and deletes it. A marker that cannot be read is logged and ignored.
"""

import logging

from update import LOGGER_NAME
from update.last_install import LAST_INSTALL_NAME, record_not_installed, take_not_installed


def test_the_marker_names_the_version_once_and_is_then_deleted(tmp_path):
    record_not_installed(tmp_path, "0.28.0", 1)
    assert (tmp_path / LAST_INSTALL_NAME).is_file()
    assert take_not_installed(tmp_path) == "0.28.0"
    assert not (tmp_path / LAST_INSTALL_NAME).exists()
    assert take_not_installed(tmp_path) is None


def test_no_marker_means_nothing_to_show(tmp_path):
    assert take_not_installed(tmp_path) is None


def test_an_unreadable_marker_is_logged_deleted_and_ignored(tmp_path, caplog):
    (tmp_path / LAST_INSTALL_NAME).write_text("not json", encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        assert take_not_installed(tmp_path) is None
    assert not (tmp_path / LAST_INSTALL_NAME).exists()
    assert any("it is ignored" in record.getMessage() for record in caplog.records)


def test_a_marker_without_a_text_version_is_ignored(tmp_path):
    (tmp_path / LAST_INSTALL_NAME).write_text('{"version": 3, "code": 1}', encoding="utf-8")
    assert take_not_installed(tmp_path) is None


def test_a_marker_that_cannot_be_written_is_logged_not_raised(tmp_path, caplog):
    blocked = tmp_path / "a-file"  # a file where the updates folder should be
    blocked.write_text("", encoding="utf-8")
    with caplog.at_level(logging.ERROR, logger=LOGGER_NAME):
        record_not_installed(blocked, "0.28.0", 2)
    assert any("was not installed" in record.getMessage() for record in caplog.records)
