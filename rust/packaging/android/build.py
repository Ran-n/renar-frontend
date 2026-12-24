#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/24 09:41:14.697858
Revised: 2026/12/24 19:21:13.051481

Builds the Android test APK: dx's release build, the window coloured like the app, signed with a debug key.

    python packaging/android/build.py [--target x86_64-linux-android] [--out <apk>]

`RENAR_API_URL` and `RENAR_EXTRA_CA` are baked in (crates/platform/api). Never a release: it is signed with the
Android debug key and carries the test version's own id, `app.renar.rust`.
"""

import argparse
import os
import re
import shutil
import subprocess
from pathlib import Path

from ndk_link import newest_ndk

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "crates" / "app" / "renar"
SDK = Path(os.environ.get("ANDROID_HOME") or Path.home() / "Android" / "sdk")
LIGHT, DARK = "#fbf1c7", "#282828"  # ui/shared/src/styles.css, --bg


def theme_window(project: Path) -> None:
    """dx's always-light theme made to follow the phone, with the window and system bars in the app's colours."""
    res = project / "app" / "src" / "main" / "res"
    items = {
        "android:windowBackground": "@color/renar_window",
        "android:statusBarColor": "@color/renar_window",
        "android:navigationBarColor": "@color/renar_window",
        "android:windowLightStatusBar": "@bool/renar_light",
    }
    lines = "".join(f'        <item name="{name}">{value}</item>\n' for name, value in items.items())
    (res / "values" / "styles.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n'
        f'    <style name="AppTheme" parent="Theme.AppCompat.DayNight.NoActionBar">\n{lines}    </style>\n'
        "</resources>\n",
        encoding="utf-8",
    )
    for folder, colour, light in (("values", LIGHT, "true"), ("values-night", DARK, "false")):
        (res / folder).mkdir(parents=True, exist_ok=True)
        (res / folder / "renar_window.xml").write_text(
            '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n'
            f'    <color name="renar_window">{colour}</color>\n    <bool name="renar_light">{light}</bool>\n'
            "</resources>\n",
            encoding="utf-8",
        )


def clear_webview(project: Path) -> None:
    """The WebView see-through until its first frame, so the window's colour shows and not white."""
    activity = next(project.rglob("MainActivity.kt"))
    activity.write_text(
        "package dev.dioxus.main\n\nimport android.graphics.Color\nimport android.webkit.WebView\n\n"
        "typealias BuildConfig = app.renar.rust.BuildConfig\n\n"
        "class MainActivity : WryActivity() {\n"
        "    override fun onWebViewCreate(webView: WebView) = webView.setBackgroundColor(Color.TRANSPARENT)\n}\n",
        encoding="utf-8",
    )


def allow_plain_http(project: Path) -> None:
    """Lets the WebView load pictures over http: only for a timing build whose server is this PC over USB."""
    manifest = project / "app" / "src" / "main" / "AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    if "usesCleartextTraffic" not in text:
        text = text.replace("<application", '<application android:usesCleartextTraffic="true"', 1)
        manifest.write_text(text, encoding="utf-8")


def sign(unsigned: Path, out: Path) -> None:
    tools = max((SDK / "build-tools").iterdir(), key=lambda p: [int(n) for n in re.findall(r"\d+", p.name)])
    aligned = out.with_suffix(".aligned")
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([tools / "zipalign", "-f", "-p", "4", unsigned, aligned], check=True)
    key = Path.home() / ".android" / "debug.keystore"
    java = Path(os.environ["JAVA_HOME"]) / "bin" / "java"
    jar = tools / "lib" / "apksigner.jar"
    subprocess.run(
        [java, "-jar", jar, "sign", "--ks", key, "--ks-pass", "pass:android", "--out", out, aligned], check=True
    )
    aligned.unlink()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default="x86_64-linux-android")
    parser.add_argument("--out", type=Path, default=ROOT / "target" / "renar-rust.apk")
    args = parser.parse_args()
    target_dir = Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "target"))
    project = target_dir / "dx" / "renar-rust" / "release" / "android" / "app"
    env = {
        **os.environ,
        "ANDROID_HOME": str(SDK),
        "ANDROID_NDK_HOME": str(newest_ndk()),
        "GRADLE_OPTS": "-Dorg.gradle.jvmargs=-Xmx2g",
    }
    shutil.rmtree(project / "app" / "src" / "main" / "assets", ignore_errors=True)
    subprocess.run(
        ["dx", "build", "--platform", "android", "--release", "--target", args.target], cwd=APP, check=True, env=env
    )
    theme_window(project)
    clear_webview(project)
    if env.get("RENAR_API_URL", "").startswith("http://127.0.0.1:"):
        allow_plain_http(project)
    gradle = str(project / ("gradlew.bat" if os.name == "nt" else "gradlew"))
    try:
        subprocess.run([gradle, "assembleRelease", "--quiet"], cwd=project, check=True, env=env)
    finally:
        subprocess.run([gradle, "--stop", "--quiet"], cwd=project, check=False, env=env)
    built = next((project / "app" / "build" / "outputs" / "apk" / "release").glob("*.apk"))
    sign(built, args.out)
    print(args.out, f"{args.out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
