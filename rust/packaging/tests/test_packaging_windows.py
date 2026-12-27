#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:45:50.217789
Revised: 2026/12/27 23:00:19.874321

The Windows installer's rules that need no build: one name for the target everywhere, and what renar.iss is given.
"""

import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import build_installer
import portable
import publish_forges
import pytest
import release_notes
import stamps

SCRIPT = build_installer.SCRIPT.read_text(encoding="utf-8")
CODE = build_installer.SCRIPT.with_name("update.iss").read_text(encoding="utf-8")
GALICIAN = build_installer.SCRIPT.with_name("Galician.isl")
UPDATER = stamps.ROOT / "crates" / "platform" / "update" / "src"


def isl_messages(file: Path) -> dict[str, str]:
    """An Inno Setup language file's messages, each under its section and key; not its [LangOptions]."""
    messages, section = {}, ""
    for line in file.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("["):
            section = line
        elif "=" in line and not line.startswith(";") and section != "[LangOptions]":
            key, text = line.split("=", 1)
            messages[f"{section} {key}"] = text
    return messages


def inno_messages() -> dict[str, str]:
    """The messages of the installed Inno Setup, in English; skips the test where there is none."""
    try:
        default = build_installer.find_iscc().with_name("Default.isl")
    except SystemExit:
        pytest.skip("Inno Setup is not installed")
    if not default.is_file():
        pytest.skip(f"no Default.isl beside {default.parent}'s compiler")
    return isl_messages(default)


def stage(folder: Path) -> Path:
    """A staged program without assets."""
    folder.mkdir()
    (folder / portable.PROGRAM).write_bytes(b"MZ made-up program")
    (folder / "LICENSE.txt").write_text("© made-up", encoding="utf-8")
    return folder


def test_the_program_carries_renar_s_icon_and_name() -> None:
    bundle = tomllib.loads((portable.APP / "Dioxus.toml").read_text(encoding="utf-8"))["bundle"]
    icons = [(portable.APP / icon).resolve() for icon in bundle["icon"]]
    assert icons == [build_installer.SCRIPT.with_name("renar.ico").resolve()]
    assert icons[0].is_file()
    assert bundle["short_description"] == "Renar"


def test_the_updater_asks_for_the_file_the_build_makes() -> None:
    rust = (UPDATER / "target.rs").read_text(encoding="utf-8")
    assert f'pub const WINDOWS: &str = "{portable.TARGET}";' in rust
    assert 'format!("renar-{version}-{WINDOWS}-setup.exe")' in rust
    assert build_installer.setup_base("0.31.0") == "renar-0.31.0-windows-x86_64-setup"


def test_a_release_needs_the_setup_and_the_zip_and_takes_the_old_copy_along(tmp_path: Path) -> None:
    made = [f"{build_installer.setup_base('0.31.0')}.exe", portable.zip_name("0.31.0")]
    assert publish_forges.windows_names("0.31.0", tmp_path) == made
    old = portable.old_updater_name("0.31.0")
    (tmp_path / old).write_bytes(b"made-up")
    assert publish_forges.windows_names("0.31.0", tmp_path) == [*made, old]


def test_the_release_s_text_names_the_files_it_has() -> None:
    text = release_notes.INSTALL.format(version="0.31.0")
    assert f"{build_installer.setup_base('0.31.0')}.exe" in text
    assert portable.zip_name("0.31.0") in text


def test_the_installer_gets_every_value_its_script_asks_for(tmp_path: Path) -> None:
    staged = stage(tmp_path / "app")
    values = build_installer.defines("0.31.0", staged, tmp_path)
    assert "AssetsFolder" not in values
    (staged / "assets").mkdir()
    values = build_installer.defines("0.31.0", staged, tmp_path)
    assert set(re.findall(r"\{#(\w+)\}", SCRIPT)) == set(re.findall(r"\{#(\w+)", SCRIPT)) == set(values)
    command = build_installer.compile_command(Path("ISCC.exe"), values)
    assert command[0] == "ISCC.exe"
    assert "/DAppVersion=0.31.0" in command
    assert command[-1].endswith("renar.iss")


def test_the_license_is_marked_as_utf_8_for_inno_setup(tmp_path: Path) -> None:
    text = build_installer.license_for_inno(stage(tmp_path / "app"))
    assert text.read_bytes().startswith(b"\xef\xbb\xbf\xc2\xa9")


def test_a_missing_compiler_is_said_with_the_way_to_get_it(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(build_installer.shutil, "which", lambda _name: None)
    for name in ("LOCALAPPDATA", "PROGRAMFILES(X86)"):
        monkeypatch.setenv(name, str(tmp_path))
    with pytest.raises(SystemExit, match="winget install"):
        build_installer.find_iscc()


def test_an_update_keeps_the_mode_and_folder_a_copy_has() -> None:
    for line in (
        "PrivilegesRequired=admin",
        "PrivilegesRequiredOverridesAllowed=dialog",
        "UsePreviousPrivileges=yes",
        r"DefaultDirName={autopf}\Renar",
    ):
        assert f"\n{line}\n" in SCRIPT, line


def test_every_message_is_in_every_language_of_the_installer() -> None:
    languages = re.findall(r'^Name: "(\w+)"; MessagesFile', SCRIPT, re.MULTILINE)
    assert languages == ["english", "galician", "spanish", "portuguese", "brazilian"]
    for message in re.findall(r"CustomMessage\('(\w+)'\)", CODE):
        for language in languages:
            assert f"\n{language}.{message}=" in SCRIPT, f"{language}.{message}"


def test_the_script_compiles(tmp_path: Path) -> None:
    try:
        iscc = build_installer.find_iscc()
    except SystemExit:
        pytest.skip("Inno Setup is not installed")
    staged = stage(tmp_path / "app")
    build_installer.license_for_inno(staged)
    command = build_installer.compile_command(iscc, build_installer.defines("0.31.0", staged, tmp_path))
    subprocess.run(command, check=True, capture_output=True)
    assert (tmp_path / f"{build_installer.setup_base('0.31.0')}.exe").is_file()


def test_the_folder_of_a_copy_for_all_users_is_closed_before_any_file_is_copied() -> None:
    assert "if (CurStep = ssInstall) and IsAdminInstallMode then\n    KeepToAdministrators(" in CODE


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' own rights")
def test_the_rights_setup_gives_leave_others_reading_and_nothing_more(tmp_path: Path) -> None:
    folder = tmp_path / "Renar"
    (folder / "assets").mkdir(parents=True)
    old = folder / "assets" / "old.txt"
    old.write_text("made-up", encoding="utf-8")
    icacls = Path(os.environ["SYSTEMROOT"]) / "System32" / "icacls.exe"

    def rights(path: Path, *change: str) -> str:
        done = subprocess.run([icacls, path, *change], check=True, capture_output=True, text=True, errors="replace")
        return done.stdout

    rights(folder, "/grant", "*S-1-1-0:(OI)(CI)M")  # everybody writes, as on the root of a second drive
    assert "(M)" in rights(old)
    (last,) = re.findall(r"'(/inheritance:r [^']+)'", CODE)
    try:
        rights(folder, "/reset")
        rights(folder, *last.split())
        for path in (folder, old):
            given = re.findall(r":((?:\(\w+\))+)", rights(path))
            assert sorted(entry.rsplit("(", 1)[1] for entry in given) == ["F)", "F)", "RX)"], path
    finally:
        rights(folder, "/reset")  # the owner may still give them back, so the test can delete its folder


def test_setup_knows_the_galician_file_by_windows_own_number_for_it() -> None:
    assert GALICIAN.read_bytes().startswith(b"\xef\xbb\xbf")
    text = GALICIAN.read_text(encoding="utf-8-sig")
    assert "\nLanguageName=Galego\nLanguageID=$0456\n" in text


def test_the_galician_file_has_every_message_of_inno_setup() -> None:
    assert isl_messages(GALICIAN).keys() == inno_messages().keys()


def test_the_galician_messages_keep_the_placeholders_and_marks_of_the_english_ones() -> None:
    marks = re.compile(r"%\d|%n|\[(?:name(?:/ver)?|gb|mb)\]|&")
    galician = isl_messages(GALICIAN)
    for key, english in inno_messages().items():
        text = galician.get(key, "")
        assert sorted(marks.findall(text)) == sorted(marks.findall(english)), key
        # Setup adds the final period itself where the English message has none
        assert text.endswith(".") == english.endswith("."), key
