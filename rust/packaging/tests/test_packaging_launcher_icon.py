#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 14:48:05.403521
Revised: 2026/12/25 14:48:05.403521

The launcher's entries: under the Flet app's names, so an update keeps Renar on the home screen.
"""

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import build
import launcher_icon
import pytest

ANDROID = "{http://schemas.android.com/apk/res/android}"
KOTLIN = Path(launcher_icon.__file__).parent

# what dx writes, without what the launcher doesn't touch
DX = f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application android:hasCode="true" {launcher_icon.DX_ICON}>
        <activity android:exported="true" android:name="dev.dioxus.main.MainActivity">
{launcher_icon.FILTER}        </activity>
    </application>
</manifest>
"""


@pytest.fixture
def project(tmp_path: Path) -> Path:
    manifest = tmp_path / launcher_icon.MANIFEST
    manifest.parent.mkdir(parents=True)
    manifest.write_text(DX, encoding="utf-8")
    return tmp_path


def test_the_home_screen_finds_the_flet_app_s_entries_and_no_other(project: Path) -> None:
    launcher_icon.add_launcher(project)
    launcher_icon.add_launcher(project)  # dx doesn't always write its project again
    application = ET.parse(project / launcher_icon.MANIFEST).getroot().find("application")
    assert application is not None
    assert application.get(f"{ANDROID}icon") == "@mipmap/renar_icon"
    shown = {
        entry.get(f"{ANDROID}name"): entry.get(f"{ANDROID}enabled")
        for entry in application
        if entry.find("intent-filter") is not None
    }
    # these names are on people's home screens already: they never change
    assert shown == {
        "com.breren.icon_theme_switcher.IconAliasDark": "true",
        "com.breren.icon_theme_switcher.IconAliasLight": "false",
    }


def test_the_kotlin_side_uses_the_same_names() -> None:
    opens = (KOTLIN / "IconLaunchActivity.kt").read_text(encoding="utf-8")
    swaps = (KOTLIN / "LauncherIcon.kt").read_text(encoding="utf-8")
    assert f'"{launcher_icon.ENTRIES}.AppEntry"' in opens
    assert f'"{launcher_icon.ENTRIES}.IconAlias"' in swaps


def test_every_picture_an_entry_names_is_there(project: Path) -> None:
    launcher_icon.add_launcher(project)
    res = project / launcher_icon.RES
    for mode in ("light", "dark"):
        assert len(list(res.glob(f"mipmap-*/ic_launcher_{mode}.png"))) == 5
    assert (res / "drawable-xxxhdpi" / "renar_icon_mark.png").exists()


def test_a_manifest_dx_changed_stops_the_build(project: Path) -> None:
    manifest = project / launcher_icon.MANIFEST
    manifest.write_text(DX.replace(launcher_icon.FILTER, ""), encoding="utf-8")
    with pytest.raises(SystemExit):
        launcher_icon.add_launcher(project)


def test_a_release_is_called_renar(tmp_path: Path) -> None:
    gradle = tmp_path / build.APP_BUILD
    strings = tmp_path / launcher_icon.RES / "values" / "strings.xml"
    for path in (gradle, strings):
        path.parent.mkdir(parents=True, exist_ok=True)
    gradle.write_text('applicationId = "app.renar.rust"\nversionCode = 1\n', encoding="utf-8")
    strings.write_text('<resources>\n    <string name="app_name">RenarRust</string>\n</resources>\n', encoding="utf-8")
    build.take_the_place_of_the_release(tmp_path, 7001)
    assert re.findall(r'"app_name">([^<]*)<', strings.read_text(encoding="utf-8")) == ["Renar"]
    assert gradle.read_text(encoding="utf-8") == 'applicationId = "app.renar"\nversionCode = 7001\n'
