#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:52:33.075582
Revised: 2026/12/29 02:12:10.761318

The release's rules that need no build: numbers, names, stamps, the notes and what may be uploaded where.
"""

import sys
import zipfile
from pathlib import Path

import links
import play
import portable
import publish_backend
import publish_forges
import pytest
import release
import release_env
import release_files
import release_notes
import signing
import stamps


def test_build_numbers_go_on_from_the_flet_releases() -> None:
    assert stamps.base_number("0.30.0") == 3000
    assert stamps.build_number("0.30.0", "arm64-v8a") == 5000
    assert stamps.build_number("0.30.0", "x86_64") == 7000
    assert stamps.build_number("1.0.0", None) == 10000


@pytest.mark.parametrize("version", ["0.100.0", "0.1.100", "1.2", "1.2.3-rc1"])
def test_a_version_the_number_cannot_hold_stops_the_build(version: str) -> None:
    with pytest.raises(SystemExit):
        stamps.base_number(version)


def test_a_version_android_would_not_take_as_an_update_is_refused() -> None:
    with pytest.raises(SystemExit, match="refuse it as an update"):
        stamps.refuse_no_update("0.30.0")
    stamps.refuse_no_update("0.30.1")


@pytest.mark.parametrize("url", ["", "http://api.example.com", "ftp://x", "127.0.0.1:8000"])
def test_a_trial_is_only_built_against_an_https_server(url: str) -> None:
    with pytest.raises(SystemExit, match="https://"):
        stamps.trial_url({stamps.API_URL_ENV: url})


@pytest.mark.parametrize("env", [{}, {stamps.API_URL_ENV: " "}, {stamps.API_URL_ENV: f"{stamps.PRODUCTION}/"}])
def test_a_release_talks_to_the_production_server_without_being_told(env: dict[str, str]) -> None:
    assert stamps.release_url(env) == stamps.PRODUCTION


@pytest.mark.parametrize("url", ["https://api.dev.example.com", "https://localhost", "http://api.renar.app"])
def test_a_release_for_any_other_server_is_refused(url: str) -> None:
    with pytest.raises(SystemExit):
        stamps.release_url({stamps.API_URL_ENV: url})


def test_the_production_server_is_the_one_the_website_sends_links_to() -> None:
    redirects = (stamps.ROOT.parent / "landing" / "_redirects").read_text(encoding="utf-8")
    assert f"/t/* {stamps.PRODUCTION}/t/:splat 302" in redirects


def test_every_program_of_an_artifact_must_hold_the_server_s_address(tmp_path: Path) -> None:
    right, wrong = b"\0" + stamps.PRODUCTION.encode() + b"\0", b"\0https://api.dev.example.com\0"
    artifact = tmp_path / "renar.apk"

    def pack(**programs: bytes) -> None:
        with zipfile.ZipFile(artifact, "w") as archive:
            archive.writestr("assets/app.css", b"body {}")
            for abi, content in programs.items():
                archive.writestr(f"lib/{abi}/libmain.so", content)

    pack(arm=right, x86=right)
    release_env.check_server(artifact, stamps.PRODUCTION)
    pack(arm=right, x86=wrong)
    with pytest.raises(SystemExit, match=r"lib/x86/libmain\.so"):
        release_env.check_server(artifact, stamps.PRODUCTION)
    pack()
    with pytest.raises(SystemExit, match="no program"):
        release_env.check_server(artifact, stamps.PRODUCTION)


def test_a_release_that_is_signed_later_still_needs_the_production_server(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(stamps.API_URL_ENV, "https://api.dev.example.com")
    monkeypatch.setattr("sys.argv", ["portable.py", "--unsigned"])
    with pytest.raises(SystemExit, match="--trial"):
        portable.settle(portable.arguments())
    monkeypatch.setattr("sys.argv", ["portable.py", "--trial"])
    assert portable.settle(portable.arguments()) == ("https://api.dev.example.com", None)


@pytest.mark.parametrize("words", ["Signer #1 certificate", "V3.0 Signer: certificate", "V2 Signer: certificate"])
def test_the_signer_is_read_in_the_words_of_every_apksigner(words: str) -> None:
    ours, other, apk = "ab" * 32, "cd" * 32, Path("renar.apk")
    line = f"{words} SHA-256 digest: {ours}\n"
    others = f"V3.0 Signer: public key SHA-256 digest: {other}\n"
    around = f"{others}Source Stamp Signer certificate SHA-256 digest: {other}\n"
    assert signing.signer(around + line, apk) == ours
    with pytest.raises(SystemExit, match="no signer"):
        signing.signer(around, apk)
    with pytest.raises(SystemExit, match="several signers"):
        signing.signer(line + line.replace(ours, other), apk)


def test_an_apk_is_signed_with_a_certificate_the_website_names(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    named = release.expected_certificates(None, trial=False)
    assert named == links.published_certificates()
    found = next(iter(named))
    monkeypatch.setattr(release, "certificate", lambda _apk: found)
    release.check_certificate([tmp_path / "renar.apk"], named)
    monkeypatch.setattr(release, "certificate", lambda _apk: "0" * 64)
    with pytest.raises(SystemExit, match="is signed with 0000"):
        release.check_certificate([tmp_path / "renar.apk"], named)
    assert release.expected_certificates(None, trial=True) == frozenset()
    assert release.expected_certificates("AB:CD", trial=True) == {"abcd"}


@pytest.mark.parametrize("text", ["", "[]", "{}", '[{"target": {"package_name": "app.renar"}}]'])
def test_a_website_file_without_the_certificate_stops_the_build(text: str, tmp_path: Path) -> None:
    file = tmp_path / "assetlinks.json"
    file.write_text(text, encoding="utf-8")
    with pytest.raises(SystemExit):
        links.published_certificates(file)


@pytest.mark.parametrize("url", ["https://localhost:8443", "https://127.0.0.1", "https://[::1]:8000/"])
def test_a_release_is_never_built_for_this_computer(url: str) -> None:
    with pytest.raises(SystemExit, match="this computer"):
        stamps.trial_url({stamps.API_URL_ENV: url})


def test_a_program_that_listens_to_a_test_is_never_released(tmp_path: Path) -> None:
    seam = Path(__file__).resolve().parents[2] / "crates" / "platform" / "vault" / "src" / "rehearsal.rs"
    name = release_env.TEST_VARIABLE
    assert f'"{name}"' in seam.read_text(encoding="utf-8")
    artifact = tmp_path / "renar.zip"
    with zipfile.ZipFile(artifact, "w") as archive:
        archive.writestr("renar.exe", b"\0" + name.encode() + b"\0")
    with pytest.raises(SystemExit, match="is no release build"):
        release_env.check(artifact)


def test_the_server_address_is_stamped_without_its_last_slash() -> None:
    assert stamps.trial_url({stamps.API_URL_ENV: "https://api.example.com/"}) == "https://api.example.com"
    with pytest.raises(SystemExit, match="RENAR_EXTRA_CA"):
        stamps.trial_url({stamps.API_URL_ENV: "https://api.example.com", "RENAR_EXTRA_CA": "ca.pem"})


def test_the_bundle_s_manifest_loses_only_the_permission_to_install() -> None:
    manifest = (
        '<manifest>\n    <uses-permission android:name="android.permission.CAMERA" />\n'
        f'    <uses-permission android:name="{play.INSTALLS}" />\n    <application />\n</manifest>\n'
    )
    cleaned = play.without_installs(manifest)
    assert play.INSTALLS not in cleaned
    assert "android.permission.CAMERA" in cleaned
    assert play.without_installs(cleaned) == cleaned


def test_a_built_file_that_asks_to_install_is_noticed_in_either_encoding(tmp_path: Path) -> None:
    for number, text in enumerate((play.INSTALLS.encode(), play.INSTALLS.encode("utf-16-le"), b"nothing")):
        built = tmp_path / f"{number}.apk"
        with zipfile.ZipFile(built, "w") as archive:
            archive.writestr("AndroidManifest.xml", b"\x03\x00" + text)
        assert play.asks_to_install(built) is (text != b"nothing")


def test_the_zip_holds_the_program_at_its_root_and_is_the_same_each_time(tmp_path: Path) -> None:
    exe = tmp_path / "app" / "renar-rust.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"MZ made-up program")
    zips = []
    for name in ("one.zip", "two.zip"):
        stage = tmp_path / f"stage-{name}"
        zips.append(portable.write_zip(portable.staged(exe, stage), stage, tmp_path / name))
    with zipfile.ZipFile(zips[0]) as archive:
        assert sorted(archive.namelist()) == ["LICENSE.txt", portable.PROGRAM]
    assert zips[0].read_bytes() == zips[1].read_bytes()


def test_only_the_flet_copies_file_keeps_the_old_target_name() -> None:
    assert portable.zip_name("0.31.0") == "renar-0.31.0-windows-x86_64-portable.zip"
    assert portable.old_updater_name("0.31.0") == "renar-0.31.0-windows-x64-portable.zip"
    assert portable.PROGRAM == "renar-frontend.exe"


def test_a_checksum_is_what_b3sum_reads(tmp_path: Path) -> None:
    file = tmp_path / "renar-0.31.0-arm64-v8a.apk"
    file.write_bytes(b"made-up")
    line = release_files.write_checksum(file).read_text(encoding="utf-8")
    digest, name = line.split()
    assert (len(digest), name) == (64, file.name)
    assert publish_forges.checksum_holds(file)
    file.write_bytes(b"changed")
    assert not publish_forges.checksum_holds(file)


def test_the_signing_key_is_never_looked_for(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(release_files.KEY_ENV, raising=False)
    with pytest.raises(SystemExit, match="--key"):
        release_files.release_key()


def test_the_notes_are_the_version_s_section() -> None:
    changelog = "# Changelog\n\n## [Unreleased]\n\n## [0.31.0] - 2027-01-02\n\n### Added\n- One\n\n## [0.30.0]\n- Old\n"
    assert release_notes.section(changelog, "0.31.0") == "### Added\n- One\n"
    with pytest.raises(release_notes.ReleaseError):
        release_notes.section(changelog, "0.32.0")
    with pytest.raises(release_notes.ReleaseError):
        release_notes.version_of("v0.31", "0.31.0")


def test_a_release_is_complete_only_with_every_file_and_proof(tmp_path: Path) -> None:
    names = [*publish_forges.android_names("0.31.0"), *publish_forges.windows_names("0.31.0", tmp_path)]
    assert len(names) == 5
    assert not any(name.endswith(".aab") for name in names)
    for name in names:
        (tmp_path / name).write_bytes(name.encode())
        release_files.write_checksum(tmp_path / name)
        (tmp_path / f"{name}.minisig").write_text("made-up", encoding="utf-8")
    assert len(publish_forges.complete("0.31.0", tmp_path)) == 15
    (tmp_path / "renar-0.31.0-x86_64.apk.minisig").unlink()
    with pytest.raises(SystemExit, match=r"x86_64\.apk\.minisig"):
        publish_forges.complete("0.31.0", tmp_path)


def test_nothing_goes_to_the_server_with_a_signature_that_doesn_t_hold(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for name in ("renar-0.31.0-arm64-v8a.apk", "renar-0.31.0-x86_64.apk"):
        (tmp_path / name).write_bytes(b"made-up")
        (tmp_path / f"{name}.minisig").write_text("made-up", encoding="utf-8")
    monkeypatch.setenv(release_files.TOOL_ENV, f'"{Path(sys.executable).as_posix()}" -c "raise SystemExit(1)"')
    with pytest.raises(SystemExit, match="publish nothing"):
        publish_backend.release_files(tmp_path, "0.31.0")
    monkeypatch.setenv(release_files.TOOL_ENV, f'"{Path(sys.executable).as_posix()}" -c "pass"')
    assert len(publish_backend.release_files(tmp_path, "0.31.0")) == 2


@pytest.mark.parametrize("url", ["http://api.example.com", "api.example.com", ""])
def test_the_admin_token_only_travels_over_https(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(stamps.API_URL_ENV, url)
    with pytest.raises(SystemExit, match="https://"):
        publish_backend.server()


def test_a_server_on_this_computer_may_be_plain_http(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(stamps.API_URL_ENV, "http://127.0.0.1:8000/")
    assert publish_backend.server() == "http://127.0.0.1:8000"


def test_the_server_s_answers_are_told_apart() -> None:
    assert publish_backend.refusal(201, "") is None
    assert publish_backend.refusal(200, "") is None
    assert "raise the version" in publish_backend.refusal(409, "")
    assert "Cloudflare Access" in publish_backend.refusal(302, "")
    assert "HTTP 500" in publish_backend.refusal(500, "boom")
