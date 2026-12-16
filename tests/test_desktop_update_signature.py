#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:45:13.002423
Revised: 2026/12/13 22:26:02.519102

The checks on a downloaded desktop zip (`update/signature.py`): the signed file passes, a changed file is damaged, a
signature that doesn't hold or names another file or version is unsigned, and a build without blake3 says so. The
minisign form itself is covered by test_update_signature.py.
"""

import sys

import pytest
from tests_support_desktop_update import TARGET, VERSION, ZIP_BYTES, release, signed_assets

from update import signature
from update.check import Offer
from update.signature import Problem, verify_file

pytestmark = pytest.mark.usefixtures("trust_test_key")
ZIP = f"renar-{VERSION}-{TARGET}-portable.zip"


def _offer(files=None) -> Offer:
    files = files or signed_assets()
    rel = release(assets=files)
    return Offer(rel, rel.assets[ZIP], files[f"{ZIP}.b3"].split()[0], files[f"{ZIP}.minisig"])


def _file(tmp_path, body=ZIP_BYTES):
    path = tmp_path / "z.zip"
    path.write_bytes(body)
    return path


def test_the_signed_zip_passes(tmp_path):
    assert verify_file(_file(tmp_path), _offer()) == (None, "")


def test_changed_bytes_are_damaged(tmp_path):
    problem, detail = verify_file(_file(tmp_path, ZIP_BYTES + b"!"), _offer())
    assert problem is Problem.DAMAGED
    assert "expected" in detail


def test_a_statement_for_another_version_is_unsigned(tmp_path):
    files = signed_assets()
    other = signed_assets(version="0.28.1")
    files[f"{ZIP}.minisig"] = other["renar-0.28.1-windows-x64-portable.zip.minisig"]
    problem, _detail = verify_file(_file(tmp_path), _offer(files))
    assert problem is Problem.UNSIGNED


def test_a_signature_by_no_release_key_is_unsigned(tmp_path, monkeypatch):
    import update_signature

    monkeypatch.setattr(update_signature, "RELEASE_KEYS", ())
    problem, detail = verify_file(_file(tmp_path), _offer())
    assert problem is Problem.UNSIGNED
    assert "unknown key id" in detail


def test_a_build_without_blake3_refuses_to_verify(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "blake3", None)  # makes `import blake3` raise ImportError
    problem, detail = verify_file(_file(tmp_path), _offer())
    assert problem is Problem.NO_BLAKE3
    assert "no blake3" in detail


def test_file_digests_are_blake3_and_blake2b_of_the_same_bytes(tmp_path):
    import hashlib

    import blake3

    path = _file(tmp_path)
    b3, b2 = signature.file_digests(path)
    assert b3 == blake3.blake3(ZIP_BYTES).hexdigest()
    assert b2 == hashlib.blake2b(ZIP_BYTES, digest_size=64).digest()
