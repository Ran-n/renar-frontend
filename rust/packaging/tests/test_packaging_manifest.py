#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/27 23:00:13.524934
Revised: 2026/12/27 23:00:13.524934

What the Android build adds to the manifest dx writes.
"""

import xml.etree.ElementTree as ET
from pathlib import Path

import activity
import pytest

ANDROID = "{http://schemas.android.com/apk/res/android}"
DX = """<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application android:hasCode="true"%s>
    </application>
</manifest>
"""


def written(folder: Path, attributes: str = "") -> Path:
    manifest = folder / "AndroidManifest.xml"
    manifest.write_text(DX % attributes, encoding="utf-8")
    return manifest


def test_the_app_s_files_stay_out_of_the_cloud_backup(tmp_path: Path) -> None:
    manifest = written(tmp_path)
    activity.extend_manifest(manifest)
    activity.extend_manifest(manifest)  # dx doesn't always write its project again
    (application,) = ET.parse(manifest).getroot().iter("application")
    assert application.get(f"{ANDROID}allowBackup") == "false"
    assert application.get(f"{ANDROID}hasCode") == "true"
    assert len(list(application.iter("provider"))) == 1


def test_a_backup_rule_of_dx_s_own_stops_the_build(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="allowBackup"):
        activity.extend_manifest(written(tmp_path, ' android:allowBackup="true"'))
