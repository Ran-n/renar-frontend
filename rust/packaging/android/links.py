#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/27 06:31:23.531588
Revised: 2026/12/27 06:31:23.531588

Links to a title's page on renar.app open the app, put into the Gradle project dx writes on every build (activity.py).

Android only sends them here after it has read https://renar.app/.well-known/assetlinks.json, which must name the app
and the certificate it is signed with. `python packaging/android/links.py <sha256>...` prints that file; the APKs'
certificate and the one Google Play signs with are two. Without the file the links open in the browser.
"""

import json
import re
import sys
from pathlib import Path

MANIFEST = Path("app") / "src" / "main" / "AndroidManifest.xml"
ACTIVITY = "dev.dioxus.main.LinkActivity"
APP = "app.renar"

# it shows nothing: it keeps the address and opens the app (LinkActivity.kt)
IN_APPLICATION = f"""
        <activity android:name="{ACTIVITY}"
            android:excludeFromRecents="true"
            android:exported="true"
            android:noHistory="true"
            android:taskAffinity=""
            android:theme="@android:style/Theme.NoDisplay">
            <intent-filter android:autoVerify="true">
                <action android:name="android.intent.action.VIEW" />
                <category android:name="android.intent.category.DEFAULT" />
                <category android:name="android.intent.category.BROWSABLE" />
                <data android:scheme="https" android:host="renar.app" android:pathPrefix="/t/" />
            </intent-filter>
        </activity>
    """


def add_links(project: Path) -> None:
    """The activity in dx's Gradle `project`. Safe to repeat on one dx didn't write again."""
    manifest = project / MANIFEST
    text = manifest.read_text(encoding="utf-8")
    if ACTIVITY in text:
        return
    if text.count("</application>") != 1:
        raise SystemExit(f"{manifest}: expected one <application>, dx changed its manifest")
    text = text.replace("</application>", f"{IN_APPLICATION.lstrip(chr(10))}</application>")
    manifest.write_text(text, encoding="utf-8")


def asset_links(certificates: list[str]) -> str:
    """The file renar.app serves, for an app signed with any of `certificates` (SHA-256, with or without colons)."""
    prints = []
    for certificate in certificates:
        digits = certificate.replace(":", "").upper()
        if not re.fullmatch(r"[0-9A-F]{64}", digits):
            raise SystemExit(f"not a SHA-256: {certificate}")
        prints.append(":".join(re.findall("..", digits)))
    target = {"namespace": "android_app", "package_name": APP, "sha256_cert_fingerprints": prints}
    return json.dumps([{"relation": ["delegate_permission/common.handle_all_urls"], "target": target}], indent=2)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        raise SystemExit(__doc__)
    sys.stdout.write(f"{asset_links(sys.argv[1:])}\n")
