#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:52:31.130925
Revised: 2026/12/25 13:52:31.130925

What Google Play asks of the bundle: an app from there never installs apps itself, so its manifest must not ask to
(https://support.google.com/googleplay/android-developer/answer/9888379). The APKs keep whatever the manifest says.
"""

import zipfile
from pathlib import Path

INSTALLS = "android.permission.REQUEST_INSTALL_PACKAGES"


def without_installs(manifest_text: str) -> str:
    """`manifest_text` without the line that asks to install apps."""
    lines = manifest_text.splitlines(keepends=True)
    return "".join(line for line in lines if not ("<uses-permission" in line and INSTALLS in line))


def asks_to_install(built: Path) -> bool:
    """Whether the merged manifest in `built` asks to install apps: an APK's is binary XML (its texts UTF-8 or
    UTF-16), a bundle's a protocol buffer (UTF-8)."""
    with zipfile.ZipFile(built) as archive:
        (path,) = (n for n in archive.namelist() if n in {"AndroidManifest.xml", "base/manifest/AndroidManifest.xml"})
        manifest = archive.read(path)
    return INSTALLS.encode() in manifest or INSTALLS.encode("utf-16-le") in manifest
