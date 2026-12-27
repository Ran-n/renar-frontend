#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/24 21:54:42.397607
Revised: 2026/12/27 23:00:19.723151

Renar's own Android parts, put into the Gradle project dx writes on every build, before Gradle runs (build.py):

- every Kotlin file of this folder, beside dx's; MainActivity.kt replaces the one dx wrote, and WryActivity.kt lets an
  activity run no app (tao starts once in a process);
- the manifest: no backup in the cloud, configuration changes taken in place, the camera, ReopenActivity.kt in a process
  of its own, ScanActivity.kt, and the FileProvider shared pictures go through (authority `<package>.files`);
- its icon and the entries that show it on the home screen (launcher_icon.py);
- the links to renar.app it opens (links.py);
- the libraries the barcode camera uses, and the API level (sdk_level.py).

dx's network config stays as it is: it allows plain HTTP only to 127.0.0.1, and Dioxus sends every page update over
`ws://127.0.0.1`, so without it a release opens on a blank window.
"""

import re
import shutil
from pathlib import Path

from launcher_icon import add_launcher
from links import add_links
from sdk_level import APP_BUILD, raise_sdk

HERE = Path(__file__).resolve().parent
MAIN = Path("app") / "src" / "main"
GENERATED = MAIN / "kotlin" / "dev" / "dioxus" / "main" / "MainActivity.kt"
WRY_ACTIVITY = GENERATED.with_name("WryActivity.kt")
MANIFEST = MAIN / "AndroidManifest.xml"
PATHS = MAIN / "res" / "xml" / "renar_shared_files.xml"

# CameraX 1.5 is the newest line dx's Kotlin 2.0 can read
CAMERA = "1.5.3"
LIBRARIES = (
    f"androidx.camera:camera-camera2:{CAMERA}",
    f"androidx.camera:camera-lifecycle:{CAMERA}",
    f"androidx.camera:camera-view:{CAMERA}",
    "com.google.zxing:core:3.6.0",
)

# the camera is not required: a tablet without one types the ISBN. Installing is the in-app updater's, and the Play
# bundle goes without it (play.py)
USES = """    <uses-permission android:name="android.permission.CAMERA" />
    <uses-feature android:name="android.hardware.camera.any" android:required="false" />
    <uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" />
"""

# Android would copy the app's folder to the owner's Google account: the settings are this device's alone, and the rest
# is in the no-backup folder already (docs/design-decisions.md, "Nothing of the app goes to Google's backup")
NO_BACKUP = 'android:allowBackup="false"'

IN_APPLICATION = """
        <provider android:name="androidx.core.content.FileProvider"
            android:authorities="${applicationId}.files"
            android:exported="false"
            android:grantUriPermissions="true">
            <meta-data android:name="android.support.FILE_PROVIDER_PATHS"
                android:resource="@xml/renar_shared_files" />
        </provider>
        <activity android:name="dev.dioxus.main.ReopenActivity"
            android:process=":reopen"
            android:excludeFromRecents="true"
            android:exported="false" />
        <activity android:name="dev.dioxus.main.ScanActivity"
            android:exported="false" />
    """

# WryActivity.kt's calls into tao, each made only by an activity that runs the app
TAO_CALLS = (
    "create(this)",
    "start()",
    "resume()",
    "pause()",
    "stop()",
    "focus(hasFocus)",
    "save()",
    "memory()",
)
# tao's teardown, taken out: it aborts the app's threads on a destroyed mutex, and the process ends soon after anyway
TAO_TEARDOWN = "        super.onDestroy()\n        destroy()\n        onActivityDestroy()\n"
WRY_OPEN = "    open val handleBackNavigation: Boolean = true\n"
RUNS_APP = "    open val runsApp: Boolean = true\n"

PATHS_XML = """<?xml version="1.0" encoding="utf-8"?>
<!-- what Renar hands to other apps: shared pictures (MainActivity.shareFile) -->
<paths>
    <cache-path name="shared" path="shared/" />
</paths>
"""

# Every configuration change the activity takes in place. Android destroys and recreates an activity for one it doesn't
# declare, and tao can't survive that: the process aborts, so a SIM change, a new language, dark mode or the font size
# would each kill the app. The WebView follows them by itself. `assetsPaths` (new wallpaper colours, the navigation
# style) needs compileSdk 36, and older phones honour it all the same.
CONFIG_CHANGES = (
    "mcc|mnc|locale|touchscreen|keyboard|keyboardHidden|navigation|screenLayout|fontScale|uiMode|orientation"
    "|density|screenSize|smallestScreenSize|layoutDirection|colorMode|fontWeightAdjustment|grammaticalGender"
    "|assetsPaths"
)


def clear_activity(project: Path) -> None:
    """Takes an earlier build's Kotlin files out: dx builds its project once itself, without the libraries they need."""
    for source in HERE.glob("*.kt"):
        (project / GENERATED).with_name(source.name).unlink(missing_ok=True)


def install_activity(project: Path) -> None:
    """Puts everything above into dx's Gradle `project`. Safe to repeat on one dx didn't write again."""
    target, manifest, wry_activity = (project / path for path in (GENERATED, MANIFEST, WRY_ACTIVITY))
    for needed in (target, manifest, wry_activity):
        if not needed.exists():
            raise SystemExit(f"{needed} is missing: dx changed its Gradle project")
    for source in HERE.glob("*.kt"):
        shutil.copyfile(source, target.parent / source.name)
    run_the_app_once(wry_activity)
    take_config_changes(manifest)
    extend_manifest(manifest)
    add_launcher(project)
    add_links(project)
    paths = project / PATHS
    paths.parent.mkdir(parents=True, exist_ok=True)
    paths.write_text(PATHS_XML, encoding="utf-8")
    add_libraries(project / APP_BUILD)
    raise_sdk(project)


def run_the_app_once(wry_activity: Path) -> None:
    """WryActivity.kt calls tao only for an activity that runs the app (`runsApp`, MainActivity.kt's to say), and leaves
    out tao's teardown; once (wry writes the file only when it is built again)."""
    text = wry_activity.read_text(encoding="utf-8")
    if RUNS_APP in text:
        return
    calls = [f"        {call}\n" for call in TAO_CALLS]
    if any(text.count(line) != 1 for line in (WRY_OPEN, TAO_TEARDOWN, *calls)):
        raise SystemExit(f"{wry_activity}: wry changed its activity")
    text = text.replace(WRY_OPEN, WRY_OPEN + RUNS_APP).replace(TAO_TEARDOWN, "        super.onDestroy()\n")
    for line in calls:
        text = text.replace(line, f"        if (runsApp) {line.lstrip()}")
    wry_activity.write_text(text, encoding="utf-8")


def take_config_changes(manifest: Path) -> None:
    """The activity's `android:configChanges` set to [`CONFIG_CHANGES`], whatever dx wrote."""
    text = manifest.read_text(encoding="utf-8")
    activity = re.search(r'<activity\b[^>]*android:name="dev\.dioxus\.main\.MainActivity"[^>]*>', text, re.DOTALL)
    if activity is None:
        raise SystemExit(f"{manifest}: no dev.dioxus.main.MainActivity, dx changed its manifest")
    tag = re.sub(r'\s*android:configChanges="[^"]*"', "", activity.group())
    tag = tag.replace("<activity", f'<activity android:configChanges="{CONFIG_CHANGES}"', 1)
    manifest.write_text(text[: activity.start()] + tag + text[activity.end() :], encoding="utf-8")


def extend_manifest(manifest: Path) -> None:
    """The camera, no backup, and what `IN_APPLICATION` declares, in `manifest`, once."""
    text = manifest.read_text(encoding="utf-8")
    if "dev.dioxus.main.ScanActivity" in text:
        return
    if text.count("<application") != 1 or text.count("</application>") != 1:
        raise SystemExit(f"{manifest}: expected one <application>, dx changed its manifest")
    if "android:allowBackup" in text:
        raise SystemExit(f"{manifest}: dx writes allowBackup itself now")
    text = text.replace("<application", f"{USES.strip()}\n    <application {NO_BACKUP}")
    text = text.replace("</application>", f"{IN_APPLICATION.lstrip(chr(10))}</application>")
    manifest.write_text(text, encoding="utf-8")


def add_libraries(build: Path) -> None:
    """The libraries of `LIBRARIES` among the dependencies of `build`, once."""
    text = build.read_text(encoding="utf-8")
    if LIBRARIES[0] in text:
        return
    if text.count("\ndependencies {\n") != 1:
        raise SystemExit(f"{build}: expected one dependencies block, dx changed its Gradle project")
    lines = "".join(f'    implementation("{library}")\n' for library in LIBRARIES)
    build.write_text(text.replace("\ndependencies {\n", f"\ndependencies {{\n{lines}"), encoding="utf-8")
