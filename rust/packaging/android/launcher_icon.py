#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 14:47:48.268062
Revised: 2026/12/25 14:47:48.268062

Renar's icon on the phone, put into the Gradle project dx writes on every build (activity.py).

The home screen shows a light or a dark icon with the phone's mode. Android has nothing of its own for that on every
phone, so the app has two launcher entries, of which one is enabled at a time (LauncherIcon.kt). Both open
IconLaunchActivity.kt, which opens the app through `AppEntry`: Android closes whatever was opened through an entry that
is then disabled.

The names of the three entries are the Flet app's and never change. A home screen keeps its shortcut by that name, and
Android keeps which entry is enabled by it: under any other name an update takes Renar off people's home screens.

`launcher/` holds the pictures. `renar_icon` is the app's own icon, which Android's settings and its installer show.
"""

import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
PICTURES = HERE / "launcher"
MAIN = Path("app") / "src" / "main"
MANIFEST = MAIN / "AndroidManifest.xml"
RES = MAIN / "res"

ENTRIES = "com.breren.icon_theme_switcher"
XML = '<?xml version="1.0" encoding="utf-8"?>\n'

FILTER = """            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
"""
DX_ICON = 'android:icon="@mipmap/ic_launcher"'


def _entry(mode: str, enabled: bool) -> str:
    return f"""        <activity-alias android:name="{ENTRIES}.IconAlias{mode.capitalize()}"
            android:targetActivity="dev.dioxus.main.IconLaunchActivity"
            android:icon="@mipmap/ic_launcher_{mode}"
            android:roundIcon="@mipmap/ic_launcher_{mode}"
            android:enabled="{str(enabled).lower()}"
            android:exported="true">
{FILTER}        </activity-alias>
"""


# the dark one is there until the app is first opened, and sets it by the phone's mode
IN_APPLICATION = f"""
        <activity android:name="dev.dioxus.main.IconLaunchActivity"
            android:excludeFromRecents="true"
            android:exported="false"
            android:noHistory="true"
            android:taskAffinity=""
            android:theme="@android:style/Theme.NoDisplay" />
        <activity-alias android:name="{ENTRIES}.AppEntry"
            android:targetActivity="dev.dioxus.main.MainActivity"
            android:exported="false" />
{_entry("dark", enabled=True)}{_entry("light", enabled=False)}    """

# Android 8 and newer cut the icon to the phone's shape; older ones get the dark one as it is
RESOURCES = {
    "mipmap-anydpi-v26/renar_icon.xml": f"""{XML}<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/renar_icon_page" />
    <foreground android:drawable="@drawable/renar_icon_mark" />
</adaptive-icon>
""",
    "values/renar_icon.xml": f"""{XML}<resources>
    <color name="renar_icon_page">#282828</color>
    <item name="renar_icon" type="mipmap">@mipmap/ic_launcher_dark</item>
</resources>
""",
}


def add_launcher(project: Path) -> None:
    """The entries and the icon in dx's Gradle `project`. Safe to repeat on one dx didn't write again."""
    shutil.copytree(PICTURES, project / RES, dirs_exist_ok=True)
    for name, text in RESOURCES.items():
        path = project / RES / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    manifest = project / MANIFEST
    text = manifest.read_text(encoding="utf-8")
    if f"{ENTRIES}.AppEntry" not in text:
        manifest.write_text(_with_entries(text, manifest), encoding="utf-8")


def _with_entries(text: str, manifest: Path) -> str:
    """The manifest `text` with the entries, and without the one dx gave the activity."""
    if any(text.count(part) != 1 for part in (FILTER, DX_ICON, "</application>")):
        raise SystemExit(f"{manifest}: no single launcher entry and icon, dx changed its manifest")
    text = text.replace(FILTER, "").replace(DX_ICON, 'android:icon="@mipmap/renar_icon"')
    return text.replace("</application>", f"{IN_APPLICATION.lstrip(chr(10))}</application>")
