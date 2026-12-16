#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:05:48.978823
Revised: 2026/12/14 01:05:48.978823

The desktop updater's remembered choices (`update/store.py`): saved whole, so a failed write keeps the choices that
were there before, logs one ERROR, and leaves no temporary file behind.
"""

import logging

import pytest

from update import LOGGER_NAME
from update import store as store_module
from update.store import CHOICES_FILENAME, Choices, ChoiceStore

pytestmark = pytest.mark.regression


def _names(folder):
    return sorted(path.name for path in folder.iterdir())


def test_choices_round_trip_through_the_file(tmp_path):
    store = ChoiceStore(tmp_path / "updates" / CHOICES_FILENAME)
    store.save(Choices(auto=False, skipped="0.28.0", server="0.29.0"))
    assert store.load() == Choices(auto=False, skipped="0.28.0", server="0.29.0")


def test_a_save_leaves_only_the_choices_file_beside_it(tmp_path):
    folder = tmp_path / "updates"
    ChoiceStore(folder / CHOICES_FILENAME).save(Choices())
    assert _names(folder) == [CHOICES_FILENAME]


def test_a_failed_save_keeps_the_old_choices_logs_once_and_leaves_no_temp_file(tmp_path, monkeypatch, caplog):
    folder = tmp_path / "updates"
    store = ChoiceStore(folder / CHOICES_FILENAME)
    store.save(Choices(auto=True))

    def locked(src, dst):
        raise PermissionError("the choices file is open elsewhere")

    monkeypatch.setattr(store_module.os, "replace", locked)
    with caplog.at_level(logging.ERROR, logger=LOGGER_NAME):
        store.save(Choices(auto=False))

    assert store.load() == Choices(auto=True)
    assert _names(folder) == [CHOICES_FILENAME]
    errors = [record for record in caplog.records if record.levelno == logging.ERROR]
    assert len(errors) == 1
