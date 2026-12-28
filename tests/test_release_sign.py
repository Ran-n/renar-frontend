#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:26:19.619888
Revised: 2026/12/28 05:34:31.566849

renar-sign and --publish signing: keygen never overwrites; a signed APK
verifies with the app's own checks; a misnamed asset or a key the app doesn't
trust is refused; --publish refuses to start without the key and sends each
APK's signature with its upload.
"""

import hashlib
import tomllib
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from tests_support_signing import TEST_SECRET

import release_sign
import renar_frontend.launcher as launcher_mod
import update_signature

pytestmark = pytest.mark.usefixtures("trust_test_key")


def _apk(tmp_path: Path, name: str = "renar-1.2.3-arm64-v8a.apk", data: bytes = b"apk bytes" * 1000) -> Path:
    path = tmp_path / name
    path.write_bytes(data)
    return path


def test_keygen_writes_a_key_and_never_overwrites(tmp_path, capsys):
    path = tmp_path / "k.key"
    release_sign.main(["keygen", str(path)])
    assert "minisign form:" in capsys.readouterr().out
    first = path.read_text()
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        release_sign.main(["keygen", str(path)])
    assert path.read_text() == first


def test_a_signed_asset_passes_both_checks_the_app_makes(tmp_path):
    apk = _apk(tmp_path)
    Path(f"{apk}.minisig").write_text(release_sign.signature_text(TEST_SECRET, apk, "1.2.3"), encoding="utf-8")
    release_sign.verify_asset(apk, "1.2.3")


def test_changed_bytes_fail_the_file_check(tmp_path):
    apk = _apk(tmp_path)
    Path(f"{apk}.minisig").write_text(release_sign.signature_text(TEST_SECRET, apk, "1.2.3"), encoding="utf-8")
    apk.write_bytes(b"other")
    with pytest.raises(update_signature.SignatureError):
        release_sign.verify_asset(apk, "1.2.3")


def test_an_asset_of_another_version_is_refused(tmp_path):
    with pytest.raises(SystemExit, match="renar-1.2.4-"):
        release_sign.signature_text(TEST_SECRET, _apk(tmp_path), "1.2.4")


def test_a_key_the_app_does_not_trust_is_refused(tmp_path):
    with pytest.raises(SystemExit, match="not one of the app's built-in release keys"):
        release_sign.signature_text(hashlib.sha256(b"stranger").digest(), _apk(tmp_path), "1.2.3")


@pytest.mark.parametrize(("text", "reason"), [("zz", "not hex"), ("ab" * 31, "32 bytes")])
def test_a_bad_secret_is_named(text, reason):
    with pytest.raises(SystemExit, match=reason):
        release_sign.parse_secret(text)


def test_the_signing_key_is_named_and_never_looked_for(monkeypatch, tmp_path):
    monkeypatch.delenv(release_sign.KEY_ENV, raising=False)
    assert release_sign.KEY_ENV in release_sign.signing_key_problem()
    with pytest.raises(SystemExit, match=release_sign.KEY_ENV):
        release_sign.decrypt_signing_key()
    monkeypatch.setenv(release_sign.KEY_ENV, str(tmp_path / "absent.key.gpg"))
    assert "absent.key.gpg is missing" in release_sign.signing_key_problem()


def test_publish_refuses_without_the_signing_key(tmp_path):
    assert "missing" in release_sign.signing_key_problem(tmp_path / "absent.key.gpg")


def test_publish_sends_each_apks_signature(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "1.2.3"\n', encoding="utf-8")
    apk_dir = tmp_path / "build" / "apk"
    apk_dir.mkdir(parents=True)
    for abi in ("arm64-v8a", "armeabi-v7a", "x86_64"):
        (apk_dir / f"renar-1.2.3-{abi}.apk").write_bytes(abi.encode() * 100)
    monkeypatch.setattr(launcher_mod, "decrypt_signing_key", lambda: TEST_SECRET)
    monkeypatch.setenv("RENAR_BUILD_API_URL", "https://api.example.com")
    client = MagicMock()
    client.post.return_value = MagicMock(status_code=201)
    launcher_mod._publish_apks(None, launcher_mod.PublishTarget("/admin", "tok"), client=client)
    assert client.post.call_count == 3
    for call in client.post.call_args_list:
        data = call.kwargs["data"]
        abi = data["platform"].removeprefix("android-")
        sig = update_signature.parse(data["signature"])
        assert sig.trusted_comment.startswith(f"renar-release-v2 version:1.2.3 file:renar-1.2.3-{abi}.apk blake3:")


def test_checkout_version_reads_the_repo_pyproject_from_any_folder(tmp_path, monkeypatch):
    # The working folder holds no pyproject.toml (or another project's).
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "9.9.9"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    root = Path(release_sign.__file__).resolve().parents[2]
    with (root / "pyproject.toml").open("rb") as f:
        expected = tomllib.load(f)["project"]["version"]
    assert release_sign.checkout_version() == expected


def test_launcher_names_the_android_targets_once():
    source = Path(launcher_mod.__file__).read_text(encoding="utf-8")
    assert source.count("_ANDROID_TARGETS =") == 1
    assert {"apk", "aab"} == launcher_mod._ANDROID_TARGETS
