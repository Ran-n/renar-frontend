#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 22:00:00.000000
Revised: 2026/12/08 21:13:56.070007

What a downloaded update is judged to be: damaged when its size or SHA-256
differs from the release, unsigned when the bytes are the release's but no
release key signed them, and intact otherwise. Each verdict deletes the file
and reaches its own message.
"""

import hashlib
import threading

import httpx
import pytest
from app_update_download import Downloader, DownloadSetup
from app_update_release import Verdict, file_problem, file_verdict
from tests_support_signing import signature_fields
from tests_support_update import APK, FakeApi, make, release, run_download

from renar_frontend.app_update import DownloadResult, State

OTHER = b"some other build's bytes " * 500

# every release here is signed with the test key, which the tests trust
pytestmark = pytest.mark.usefixtures("trust_test_key")


def signed_for_other_bytes(version="0.23.0"):
    """A release whose checksum is the APK's but whose signature is for other bytes: the bytes are the release's,
    yet no release key signed them."""
    rel = release(version=version)
    rel.update(signature_fields(OTHER, version, "arm64-v8a"))
    return rel


def write(path, data):
    path.write_bytes(data)
    return path


def test_the_release_bytes_are_intact(tmp_path):
    rel = release()
    assert file_verdict(rel, write(tmp_path / "a.apk", APK), "arm64-v8a") == (Verdict.INTACT, None)


def test_bytes_with_another_checksum_are_damaged(tmp_path):
    verdict, problem = file_verdict(release(), write(tmp_path / "a.apk", OTHER), "arm64-v8a")
    assert verdict is Verdict.DAMAGED
    assert "sha256" in problem


def test_the_release_checksum_with_another_signature_is_unsigned(tmp_path):
    verdict, problem = file_verdict(signed_for_other_bytes(), write(tmp_path / "a.apk", APK), "arm64-v8a")
    assert verdict is Verdict.UNSIGNED
    assert problem


def test_file_problem_is_none_only_for_an_intact_file(tmp_path):
    assert file_problem(release(), write(tmp_path / "a.apk", APK), "arm64-v8a") is None
    assert file_problem(release(), write(tmp_path / "b.apk", OTHER), "arm64-v8a") is not None


def test_a_wrong_size_is_damaged_before_any_hash(tmp_path):
    rel = release()
    transport = httpx.MockTransport(lambda request: httpx.Response(200, content=APK[:100]))
    setup = DownloadSetup(lambda: httpx.Client(transport=transport), "arm64-v8a")
    verdict = Downloader(FakeApi(), setup).fetch(rel, tmp_path / "a.apk.part", threading.Event(), lambda p: None)
    assert verdict is Verdict.DAMAGED


@pytest.mark.parametrize(
    ("release_for", "body", "result"),
    [
        (release, OTHER, DownloadResult.DAMAGED),
        (signed_for_other_bytes, APK, DownloadResult.UNSIGNED),
    ],
)
def test_the_controller_reports_each_verdict_and_deletes_the_file(tmp_path, release_for, body, result):
    rel = release_for()
    if len(body) != rel["size_bytes"]:
        rel["size_bytes"] = len(body)  # the size matches, so the verdict is the one under test
    ctl = make(tmp_path, FakeApi(), handler=lambda request: httpx.Response(200, content=body))
    ctl._release = rel
    ctl._state = State.AVAILABLE
    assert run_download(ctl) is result
    assert ctl.snapshot().state is State.AVAILABLE
    assert not (tmp_path / "updates" / "renar-0.23.0-arm64-v8a.apk.part").exists()
    assert not (tmp_path / "updates" / "renar-0.23.0-arm64-v8a.apk").exists()


def test_an_intact_download_is_kept(tmp_path):
    ctl = make(tmp_path, FakeApi(), handler=lambda request: httpx.Response(200, content=APK))
    ctl._release = release()
    ctl._state = State.AVAILABLE
    assert run_download(ctl) is DownloadResult.OK
    assert ctl.snapshot().apk_path.read_bytes() == APK
    assert hashlib.sha256(APK).hexdigest() == release()["sha256"]
