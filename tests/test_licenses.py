#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 17:46:36.080336
Revised: 2026/11/30 08:44:07.943802

Tests for licenses.py and license_data.py: the Profile labels of the build
channels, the stamp the build writes and the app reads, the app's LICENSE, and
the license names identified from a notice's text. The collection from
installed packages and pub is in test_license_sources.py.
"""

import logging

import pytest
from hypothesis import given
from hypothesis import strategies as st

import license_data
import licenses
from license_data import AppLicense, Licenses, Notice, identify_license
from licenses import build_label, load_licenses

MIT_TEXT = "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy"
BSD_TEXT = (
    "Redistribution and use in source and binary forms, with or without modification,\n"
    "Neither the name of the copyright holder nor the names of its contributors may be used"
)
APACHE_HEAD = "Apache License\nVersion 2.0, January 2004\n"


def _identity(text: str) -> str:
    return text


class TestBuildLabel:
    @pytest.mark.parametrize(
        ("channel", "label"),
        [
            ("apk", "Sideloaded APK"),
            ("aab", "Google Play"),
            ("web", "Web"),
            ("source", "Built from source"),
        ],
    )
    def test_each_known_channel_has_its_label(self, channel, label):
        assert build_label(channel, _identity) == label

    def test_an_unknown_stamped_value_is_title_cased(self):
        assert build_label("windows", _identity) == "Windows"

    def test_the_unset_stamp_reads_unknown(self):
        assert build_label("unknown", _identity) == "Unknown"

    def test_a_blank_channel_reads_unknown(self):
        assert build_label("   ", _identity) == "Unknown"

    def test_labels_go_through_the_translator(self):
        seen = []

        def translate(text):
            seen.append(text)
            return f"<{text}>"

        assert build_label("apk", translate) == "<Sideloaded APK>"
        assert seen == ["Sideloaded APK"]

    @given(st.text())
    def test_any_channel_string_maps_to_a_non_empty_label(self, channel):
        assert build_label(channel, _identity).strip()


class TestStamp:
    def test_a_stamp_round_trips_every_part(self, tmp_path):
        original = Licenses(
            app=AppLicense("PayBack License (PBL)", "2.0", "text of the license"),
            python=[Notice("httpx", "0.28.1", "BSD-3-Clause", "BSD text")],
            flutter=[Notice("alpha", "1.0.0", "MIT", MIT_TEXT)],
        )
        stamp = tmp_path / "_licenses.json"
        stamp.write_text(license_data.stamp_text(original), encoding="utf-8")
        assert load_licenses(stamp) == original

    def test_a_stamp_is_read_instead_of_the_checkout(self, tmp_path):
        stamp = tmp_path / "_licenses.json"
        stamped = Licenses(AppLicense("Stamped", "9.9", "stamped text"), [], [])
        stamp.write_text(license_data.stamp_text(stamped), encoding="utf-8")
        assert load_licenses(stamp).app.version == "9.9"

    def test_a_malformed_stamp_raises(self, tmp_path):
        stamp = tmp_path / "_licenses.json"
        stamp.write_text("{}", encoding="utf-8")
        with pytest.raises(KeyError):
            load_licenses(stamp)

    def test_from_source_the_app_and_python_parts_are_read_live(self, tmp_path, caplog):
        with caplog.at_level(logging.INFO, logger="licenses"):
            loaded = load_licenses(tmp_path / "missing.json")
        assert loaded.app.version == "2.0"
        assert loaded.app.name == "PayBack License (PBL)"
        assert loaded.flutter == []
        names = {notice.name for notice in loaded.python}
        assert {"flet", "httpx"} <= names
        assert all(notice.text.strip() for notice in loaded.python)
        assert any("no license stamp" in record.getMessage() for record in caplog.records)

    def test_a_stamp_for_the_app_license_is_read_alone(self, tmp_path):
        stamp = tmp_path / "_app_license.json"
        stamp.write_text(license_data.app_stamp_text(AppLicense("Only", "1.0", "text")), encoding="utf-8")
        assert licenses.load_app_license(stamp) == AppLicense("Only", "1.0", "text")


class TestAppLicense:
    def test_the_name_and_version_lines_are_read(self, tmp_path):
        (tmp_path / "LICENSE").write_text("Example License\r\nVersion 3.1\r\n\r\nbody\r\n", encoding="utf-8")
        app = license_data.app_license(tmp_path)
        assert (app.name, app.version) == ("Example License", "3.1")
        assert "\r" not in app.text

    def test_a_license_without_a_version_line_is_refused(self, tmp_path):
        (tmp_path / "LICENSE").write_text("Name only\n", encoding="utf-8")
        with pytest.raises(ValueError, match="Version X.Y"):
            license_data.app_license(tmp_path)

    def test_the_app_license_name_is_read_from_the_license_file(self):
        licenses.app_license_name.cache_clear()
        assert licenses.app_license_name() == "PayBack License (PBL) v2.0"


class TestIdentifyLicense:
    @pytest.mark.parametrize(
        ("text", "name"),
        [
            (APACHE_HEAD, "Apache-2.0"),
            (MIT_TEXT, "MIT"),
            (BSD_TEXT, "BSD-3-Clause"),
            ("Redistribution and use in source and binary forms, only.", "BSD-2-Clause"),
            ("Something else entirely", ""),
        ],
    )
    def test_the_license_named_by_the_text(self, text, name):
        assert identify_license(text) == name
