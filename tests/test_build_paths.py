#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 21:47:20.685868
Revised: 2026/11/30 21:47:20.685868

The build output check: the build machine's user folder name is found in
plain files and in zips inside zips, in any case, without matching ordinary
words for a short name, and the message never prints the name.
"""

import io
import zipfile

import pytest

from renar_frontend import build_paths
from renar_frontend.build_paths import files_with_name, leak_message, name_pattern, neutral_temp

NAME = "someuser"


def _zip_bytes(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buf.getvalue()


def test_a_name_in_a_plain_file_is_found(tmp_path):
    (tmp_path / "lib.so").write_bytes(b"\x00C:/Users/someuser/AppData/x.py\x00")
    (tmp_path / "clean.txt").write_bytes(b"nothing here")
    assert files_with_name(tmp_path, NAME) == ["lib.so"]


def test_a_name_in_a_zip_is_found(tmp_path):
    (tmp_path / "app.apk").write_bytes(_zip_bytes({"a.pyc": b"/home/someuser/x", "b.pyc": b"clean"}))
    assert files_with_name(tmp_path, NAME) == ["app.apk!a.pyc"]


def test_a_name_in_a_zip_inside_a_zip_is_found(tmp_path):
    inner = _zip_bytes({"site/mod.pyc": b"C:/Users/someuser/Temp/mod.py"})
    (tmp_path / "app.apk").write_bytes(_zip_bytes({"assets/app.zip": inner}))
    assert files_with_name(tmp_path, NAME) == ["app.apk!assets/app.zip!site/mod.pyc"]


def test_the_name_is_found_in_another_case(tmp_path):
    (tmp_path / "x.bin").write_bytes(b"C:/Users/SomeUser/x")
    assert files_with_name(tmp_path, NAME) == ["x.bin"]


def test_the_name_in_a_file_path_is_found(tmp_path):
    (tmp_path / "someuser-notes.txt").write_bytes(b"clean")
    assert files_with_name(tmp_path, NAME) == ["someuser-notes.txt"]


def test_no_hit_in_clean_output(tmp_path):
    (tmp_path / "app.apk").write_bytes(_zip_bytes({"a.pyc": b"clean", "dir/": b""}))
    assert files_with_name(tmp_path, NAME) == []


def test_a_short_name_only_matches_as_a_whole_path_component(tmp_path):
    (tmp_path / "word.txt").write_bytes(b"jo is in jog and enjoy")
    (tmp_path / "path.txt").write_bytes(b"C:\\Users\\jo\\AppData")
    assert files_with_name(tmp_path, "jo") == ["path.txt"]
    assert name_pattern("jo").search(b"/home/JO/x")


def test_an_unreadable_zip_counts_as_a_plain_file(tmp_path):
    (tmp_path / "broken.zip").write_bytes(b"PK\x03\x04 not a zip at all, but C:/Users/someuser/x")
    assert files_with_name(tmp_path, NAME) == ["broken.zip"]


def test_the_message_names_up_to_five_files_and_never_the_name():
    hits = [f"app.apk!lib/{i}.pyc" for i in range(7)]
    message = leak_message(hits)
    assert "lib/4.pyc" in message
    assert "lib/5.pyc" not in message
    assert "2 more" in message
    assert "7 file(s)" in message
    assert "RENAR_BUILD_TMP" in message
    assert NAME not in message.lower()


def test_neutral_temp_is_none_when_unset(monkeypatch):
    monkeypatch.delenv(build_paths.TEMP_ENV, raising=False)
    assert neutral_temp() is None


def test_neutral_temp_creates_the_folder(monkeypatch, tmp_path):
    target = tmp_path / "neutral" / "tmp"
    monkeypatch.setenv(build_paths.TEMP_ENV, str(target))
    assert neutral_temp() == target
    assert target.is_dir()


@pytest.mark.parametrize("blank", ["", "   "])
def test_a_blank_setting_counts_as_unset(monkeypatch, blank):
    monkeypatch.setenv(build_paths.TEMP_ENV, blank)
    assert neutral_temp() is None
