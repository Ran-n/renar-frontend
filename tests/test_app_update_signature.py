#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:16:18.451841
Revised: 2026/12/08 21:40:50.283207

The in-app updater offers and installs only releases signed with a release
key: an unsigned, foreign or mismatched signature means no offer and a log
line saying why, and a download whose bytes are not the signed ones is
discarded, as is such a file left by an earlier run.
"""

import hashlib
import logging

import pytest
from test_app_update import APK, FakeApi, download_sync, make, release
from tests_support_signing import signature_fields

from renar_frontend.app_update import DownloadResult, State, apk_filename

pytestmark = pytest.mark.usefixtures("trust_test_key")

_STRANGER = hashlib.sha256(b"someone else's key").digest()


def _offered(tmp_path, rel, caplog) -> bool:
    caplog.set_level(logging.WARNING)
    ctl = make(tmp_path, FakeApi(rel))
    ctl.check_now()
    return ctl.snapshot().state is State.AVAILABLE


def test_a_signed_release_is_offered(tmp_path, caplog):
    assert _offered(tmp_path, release(), caplog)
    assert "not offered" not in caplog.text


@pytest.mark.parametrize("missing", ["signature", "blake3"])
def test_a_release_without_a_signature_is_not_offered(tmp_path, caplog, missing):
    rel = release()
    del rel[missing]
    assert not _offered(tmp_path, rel, caplog)
    assert "not offered: the server sent no release signature" in caplog.text


def test_a_release_signed_by_a_stranger_is_not_offered(tmp_path, caplog):
    """Signed with another secret under the trusted key's id: the id proves nothing."""
    rel = release(**signature_fields(APK, "0.23.0", "arm64-v8a", secret=_STRANGER))
    assert not _offered(tmp_path, rel, caplog)
    assert "not signed with a release key" in caplog.text


def test_a_signature_for_another_abi_is_not_offered(tmp_path, caplog):
    rel = release(**signature_fields(APK, "0.23.0", "x86_64"))
    assert not _offered(tmp_path, rel, caplog)
    assert "another release" in caplog.text


def test_a_signature_for_another_version_is_not_offered(tmp_path, caplog):
    rel = release(**signature_fields(APK, "0.23.1", "arm64-v8a"))
    assert not _offered(tmp_path, rel, caplog)
    assert "another release" in caplog.text


def test_unreadable_signature_text_is_not_offered(tmp_path, caplog):
    assert not _offered(tmp_path, release(signature="not a signature"), caplog)
    assert "unreadable signature" in caplog.text


def test_a_download_that_is_not_the_signed_file_is_discarded(tmp_path, caplog):
    """The statement is genuine (for other bytes), the served bytes match the
    announced size and SHA-256, but they are not what was signed: UNSIGNED, not DAMAGED."""
    rel = release(**signature_fields(b"the bytes that were signed", "0.23.0", "arm64-v8a"))
    ctl = make(tmp_path, FakeApi(rel))
    ctl.check_now()
    assert download_sync(ctl) is DownloadResult.UNSIGNED
    assert "not the signed release" in caplog.text
    assert not (tmp_path / "updates" / apk_filename("0.23.0", "arm64-v8a")).exists()
    assert ctl.snapshot().state is State.AVAILABLE


def test_a_signed_download_is_ready(tmp_path):
    ctl = make(tmp_path, FakeApi(release()))
    ctl.check_now()
    assert download_sync(ctl) is DownloadResult.OK
    assert ctl.snapshot().state is State.READY


def test_an_earlier_download_that_is_not_the_signed_file_is_not_ready(tmp_path, caplog):
    rel = release(**signature_fields(b"the bytes that were signed", "0.23.0", "arm64-v8a"))
    updates = tmp_path / "updates"
    updates.mkdir()
    (updates / apk_filename("0.23.0", "arm64-v8a")).write_bytes(APK)  # right size and SHA-256
    ctl = make(tmp_path, FakeApi(rel))
    ctl.check_now()
    assert ctl.snapshot().state is State.AVAILABLE
    assert "is not the signed release" in caplog.text
