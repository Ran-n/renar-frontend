#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/24 09:41:14.697858
Revised: 2026/12/29 01:20:03.389903

Builds the Android test APK: dx's release build, the window coloured like the app, signed with a debug key.

    python packaging/android/build.py [--target x86_64-linux-android] [--out <apk>] [--as-update <build number>]

`RENAR_API_URL` and `RENAR_EXTRA_CA` are baked in (crates/platform/api). Never a release: it is signed with the
Android debug key and carries the test version's own id, `app.renar.rust`. `--as-update` gives it the released app's id
and that build number, to try on an emulator how it takes the place of a released app signed again with the debug key.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from activity import clear_activity, install_activity
from libraries import gradlew, packed, refuse_unlisted
from ndk_link import newest_ndk
from sdk_level import APP_BUILD
from splash import BEHAVIOUR, ICON, add_splash

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "crates" / "app" / "renar"
SDK = Path(os.environ.get("ANDROID_HOME") or Path.home() / "Android" / "sdk")
RELEASED_ID, RELEASED_NAME = "app.renar", "Renar"
LIGHT, DARK = "#fbf1c7", "#282828"  # the page's colour before signing in (ui/shared/src/theme.rs)


def theme_window(project: Path) -> None:
    """dx's always-light theme made to follow the phone, with the window and system bars in the app's colours, and the
    launch splash of every theme (splash.py)."""
    res = project / "app" / "src" / "main" / "res"
    items = {
        "android:windowBackground": "@color/renar_window",
        "android:statusBarColor": "@color/renar_window",
        "android:navigationBarColor": "@color/renar_window",
        "android:windowLightStatusBar": "@bool/renar_light",
        "android:windowSplashScreenBackground": "@color/renar_window",
        "android:windowSplashScreenAnimatedIcon": f"@drawable/{ICON}",
        **{f"android:{name}": value for name, value in BEHAVIOUR.items()},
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
    add_splash(res)


def allow_plain_http(project: Path) -> None:
    """Lets the WebView load pictures over http: only for a timing build whose server is this PC over USB."""
    manifest = project / "app" / "src" / "main" / "AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    if "usesCleartextTraffic" not in text:
        text = text.replace("<application", '<application android:usesCleartextTraffic="true"', 1)
        manifest.write_text(text, encoding="utf-8")


def take_the_place_of_the_release(project: Path, number: int) -> None:
    """The released app's id and name, and the build number `number`; dx writes them again on its next build."""
    build = project / APP_BUILD
    text = build.read_text(encoding="utf-8")
    text, ids = re.subn(r'applicationId = "[^"]+"', f'applicationId = "{RELEASED_ID}"', text)
    text, numbers = re.subn(r"versionCode = \d+", f"versionCode = {number}", text)
    if (ids, numbers) != (1, 1):
        raise SystemExit(f"{build}: no single id and build number, dx changed its Gradle project")
    build.write_text(text, encoding="utf-8")
    strings = project / "app" / "src" / "main" / "res" / "values" / "strings.xml"
    text, names = re.subn(
        r'(<string name="app_name">)[^<]*', rf"\g<1>{RELEASED_NAME}", strings.read_text(encoding="utf-8")
    )
    if names != 1:
        raise SystemExit(f"{strings}: no single app name, dx changed its Gradle project")
    strings.write_text(text, encoding="utf-8")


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


def environment(target_dir: Path) -> dict[str, str]:
    """What dx and Gradle run with. The daemon registry is this project's own: `gradlew --stop` ends every daemon it
    finds in the shared one, other builds' too."""
    daemons = (target_dir / "gradle-daemons").as_posix()
    return {
        **os.environ,
        "ANDROID_HOME": str(SDK),
        "ANDROID_NDK_HOME": str(newest_ndk()),
        "GRADLE_OPTS": f"-Dorg.gradle.jvmargs=-Xmx2g -Dorg.gradle.daemon.registry.base={daemons}",
    }


def stop_daemon(project: Path, env: dict[str, str]) -> None:
    """Stops the Gradle daemon of `project`, if there is one."""
    command = gradlew(project)
    if Path(command[-1]).exists():
        subprocess.run([*command, "--stop", "--quiet"], cwd=project, check=False, env=env)


def assemble(project: Path, env: dict[str, str]) -> Path:
    """The unsigned release APK of the Gradle `project`, once every library in it is in the list of licenses."""
    try:
        refuse_unlisted(packed(project, env))
        subprocess.run([*gradlew(project), "assembleRelease", "--quiet"], cwd=project, check=True, env=env)
    finally:
        stop_daemon(project, env)
    return next((project / "app" / "build" / "outputs" / "apk" / "release").glob("*.apk"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default="x86_64-linux-android")
    parser.add_argument("--out", type=Path, default=ROOT / "target" / "renar-rust.apk")
    parser.add_argument("--as-update", type=int, metavar="NUMBER")
    args = parser.parse_args()
    target_dir = Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "target"))
    project = target_dir / "dx" / "renar-rust" / "release" / "android" / "app"
    env = environment(target_dir)
    shutil.rmtree(project / "app" / "src" / "main" / "assets", ignore_errors=True)
    clear_activity(project)
    args.out.unlink(missing_ok=True)  # a failed build leaves no older one to be taken for it
    # the app shows every package's license; the list isn't in the repository
    subprocess.run([sys.executable, ROOT / "scripts" / "app_licenses.py"], check=True)
    subprocess.run(
        ["dx", "build", "--platform", "android", "--release", "--target", args.target], cwd=APP, check=True, env=env
    )
    theme_window(project)
    install_activity(project)
    if args.as_update:
        take_the_place_of_the_release(project, args.as_update)
    if env.get("RENAR_API_URL", "").startswith("http://127.0.0.1:"):
        allow_plain_http(project)
    sign(assemble(project, env), args.out)
    print(args.out, f"{args.out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
