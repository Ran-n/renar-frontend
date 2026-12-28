#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 06:30:26.676878
Revised: 2026/12/28 06:30:26.676878

The libraries Gradle adds to the Android app are in the list of licenses its reader sees.
"""

import json

import pytest
from activity import LIBRARIES

import licenses

APACHE = "Apache License\nVersion 2.0"


def test_every_library_of_the_camera_is_in_the_android_list() -> None:
    listed = licenses.gradle("android", APACHE)
    assert [(row["name"], row["version"]) for row in listed] == [
        (f"{'ZXing' if 'zxing' in group else 'CameraX'} ({name})", version)
        for group, name, version in (library.split(":") for library in LIBRARIES)
    ]
    for row in json.loads(licenses.rendered(listed))["packages"]:
        assert row["license"] == "Apache-2.0"
        assert row["texts"], row["name"]
    assert all(row["texts"][-1] == APACHE and row["texts"][0].startswith("Copyright") for row in listed)


def test_what_a_library_s_notice_asks_for_is_passed_on() -> None:
    (scanner,) = (row for row in licenses.gradle("android", APACHE) if "ZXing" in row["name"])
    assert any("Barcode4J" in text for text in scanner["texts"])


def test_windows_has_no_camera_to_name() -> None:
    assert licenses.gradle("windows", APACHE) == []


def test_a_library_nobody_looked_up_stops_the_packaging() -> None:
    with pytest.raises(SystemExit, match="is new"):
        licenses.from_gradle("org.example:new:1.0", APACHE)
