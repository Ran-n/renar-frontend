#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/27 06:31:23.531588
Revised: 2026/12/28 05:34:29.072582

Links to a title's page on renar.app open the app, put into the Gradle project dx writes on every build (activity.py).

Android only sends them here after it has read https://renar.app/.well-known/assetlinks.json, which must name the app
and the certificate it is signed with. `python packaging/android/links.py <sha256>...` prints that file; the APKs'
certificate and the one Google Play signs with are two. Without the file the links open in the browser.
"""

import json
import re
import sys
from pathlib import Path

SITE_FILE = Path(__file__).resolve().parents[3] / "landing" / ".well-known" / "assetlinks.json"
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


def plain(certificate: str) -> str:
    """A certificate's SHA-256 as apksigner prints it: small letters, no colons."""
    return certificate.replace(":", "").lower()


def published_certificates(file: Path = SITE_FILE) -> frozenset[str]:
    """The certificates the website's file names for the app: what a released APK is signed with."""
    try:
        statements = json.loads(file.read_text(encoding="utf-8"))
        targets = [statement["target"] for statement in statements]
        named = [
            one for target in targets for one in target["sha256_cert_fingerprints"] if target["package_name"] == APP
        ]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f"{file} doesn't name the released app's certificate: {error!r}") from error
    prints = frozenset(map(plain, named))
    if not prints or not all(re.fullmatch(r"[0-9a-f]{64}", one) for one in prints):
        raise SystemExit(f"{file} names no SHA-256 for {APP}")
    return prints


if __name__ == "__main__":
    if len(sys.argv) == 1:
        raise SystemExit(__doc__)
    sys.stdout.write(f"{asset_links(sys.argv[1:])}\n")
