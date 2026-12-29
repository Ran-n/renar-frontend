#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 06:30:26.676878
Revised: 2026/12/29 01:20:03.449614

The libraries Gradle adds to the Android app are in the list of licenses its reader sees, and the packaging stops when
the app would hold others.
"""

import json

import app_licenses
import gradle_licenses
import pytest
from activity import LIBRARIES
from libraries import license_of, listed, refuse_unlisted

APACHE = "Apache License\nVersion 2.0"
BY_DX = ("androidx.webkit:webkit", "androidx.appcompat:appcompat", "com.google.android.material:material")


def android() -> dict[str, dict]:
    return {row["name"]: row for row in app_licenses.gradle("android", APACHE)}


def test_every_library_gradle_packs_is_in_the_android_list() -> None:
    shown = json.loads(app_licenses.rendered(list(android().values())))["packages"]
    assert len(shown) == len(listed())
    assert sorted(row["version"] for row in shown) == sorted(library.rpartition(":")[2] for library in listed())
    for row in shown:
        assert row["license"].startswith("Apache-2.0"), row["name"]
        assert row["texts"], row["name"]
    assert all(row["texts"][-1] == APACHE and row["texts"][0].startswith("Copyright") for row in android().values())


def test_the_list_has_what_the_app_asks_for_by_name() -> None:
    assert set(LIBRARIES) <= listed().keys()
    assert set(BY_DX) <= {library.rpartition(":")[0] for library in listed()}


def test_what_a_library_asks_for_beside_its_license_is_passed_on() -> None:
    assert any("Barcode4J" in text for text in android()["ZXing (core)"]["texts"])
    camera = android()["CameraX (camera-core)"]
    assert camera["license"] == "Apache-2.0 AND BSD-3-Clause"
    assert any("LibYuv" in text for text in camera["texts"])


def test_windows_has_none_of_them() -> None:
    assert app_licenses.gradle("windows", APACHE) == []


@pytest.mark.parametrize(
    ("library", "license", "reason"),
    [
        ("org.example:new:1.0", "Apache-2.0", "is new"),
        ("androidx.core:core:9.0", "MIT", "add that license's text"),
        ("androidx.core:core:9.0", "Apache-2.0 AND BSD-3-Clause", "add that license's text"),
    ],
)
def test_a_library_nobody_looked_up_stops_the_list(library: str, license: str, reason: str) -> None:
    with pytest.raises(SystemExit, match=reason):
        gradle_licenses.from_gradle(library, license, APACHE)


def test_a_license_is_the_one_the_library_names() -> None:
    both = ["The Apache Software License, Version 2.0", "BSD License"]
    assert license_of("a:b:1", both) == "Apache-2.0 AND BSD-3-Clause"
    assert license_of("com.google.auto.value:auto-value-annotations:1.6.3", []) == "Apache-2.0"
    with pytest.raises(SystemExit, match="names no license"):
        license_of("a:b:1", [])
    with pytest.raises(SystemExit, match="nobody looked up"):
        license_of("a:b:1", ["Some License"])


def test_the_packaging_stops_when_gradle_packs_something_else() -> None:
    refuse_unlisted(listed())
    missing = dict(list(listed().items())[1:])
    changed = listed() | {"androidx.core:core:1.13.0": "MIT"}
    for packed in (missing, changed, listed() | {"org.example:new:1.0": "Apache-2.0"}):
        with pytest.raises(SystemExit, match="out of date"):
            refuse_unlisted(packed)
