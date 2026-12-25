#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:52:31.264803
Revised: 2026/12/25 13:52:31.264803

dx's Gradle project during a release build: where it is, the libraries Gradle packs, the id and numbers it writes, and
running Gradle itself. What is built, and in which order, is release.py's.
"""

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import release_env  # packaging/, found through the path above
import stamps
from build import ROOT, environment, take_the_place_of_the_release
from sdk_level import APP_BUILD

TRIPLES = {
    "armeabi-v7a": "armv7-linux-androideabi",
    "arm64-v8a": "aarch64-linux-android",
    "x86_64": "x86_64-linux-android",
}
LINK_API = 28  # the API level the libraries are linked for, as in the link-*.cmd wrappers


@dataclass(frozen=True)
class Build:
    """One run: the folders it works in and what it builds with."""

    project: Path  # dx's Gradle project
    stage: Path  # where each channel's libraries wait for Gradle
    env: dict[str, str]
    version: str

    @classmethod
    def here(cls) -> Build:
        target_dir = Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "target"))
        env = environment(target_dir)
        if os.name != "nt":
            env.update(unix_linkers(Path(env["ANDROID_NDK_HOME"])))
        return cls(
            project=target_dir / "dx" / "renar-rust" / "release" / "android" / "app",
            stage=target_dir / "android-release",
            env=release_env.release_env(env),
            version=stamps.workspace_version(),
        )

    @property
    def jni_libs(self) -> Path:
        return self.project / "app" / "src" / "main" / "jniLibs"


def unix_linkers(ndk_root: Path) -> dict[str, str]:
    """Cargo's settings that name the NDK's own linkers, for a build off Windows: `.cargo/config.toml` names wrappers
    that only Windows runs."""
    found = sorted((ndk_root / "toolchains" / "llvm" / "prebuilt").glob("*/bin"))
    if not found:
        raise SystemExit(f"{ndk_root}: no toolchains/llvm/prebuilt/<host>/bin, so no linker")
    return {
        f"CARGO_TARGET_{triple.upper().replace('-', '_')}_LINKER": str(
            found[0] / f"{triple.replace('armv7-', 'armv7a-')}{LINK_API}-clang"
        )
        for triple in TRIPLES.values()
    }


def keep_library(build: Build, abi: str, channel: str) -> None:
    """The library dx just built for `abi`, kept in the stage without this machine's paths."""
    built = build.jni_libs / abi / "libmain.so"
    if not built.exists():
        raise SystemExit(f"{built} is missing: dx changed where it puts the library")
    folder = build.stage / channel / abi
    folder.mkdir(parents=True)
    shutil.copy2(built, folder / "libmain.so")
    release_env.scrub(folder / "libmain.so")


def use_libraries(build: Build, abis: Iterable[str], channel: str) -> None:
    """The Gradle project's jniLibs holding exactly `abis`, built for `channel`."""
    shutil.rmtree(build.jni_libs, ignore_errors=True)
    for abi in abis:
        shutil.copytree(build.stage / channel / abi, build.jni_libs / abi)


def set_version(project: Path, number: int, version: str) -> None:
    """The released app's id, `number` and `version` in the Gradle project."""
    take_the_place_of_the_release(project, number)
    gradle_file = project / APP_BUILD
    text, names = re.subn(
        r'versionName = "[^"]*"', f'versionName = "{version}"', gradle_file.read_text(encoding="utf-8")
    )
    if names != 1:
        raise SystemExit(f"{gradle_file}: no single version name, dx changed its Gradle project")
    gradle_file.write_text(text, encoding="utf-8")


def gradlew(project: Path) -> list[str]:
    """The project's Gradle wrapper; off Windows through `sh`: dx writes it without the execute permission."""
    if os.name == "nt":
        return [str(project / "gradlew.bat")]
    return ["sh", str(project / "gradlew")]


def gradle(build: Build, task: str) -> Path:
    """Runs `task` and returns the unsigned file it made."""
    outputs = build.project / "app" / "build" / "outputs"
    shutil.rmtree(outputs, ignore_errors=True)
    subprocess.run([*gradlew(build.project), task, "--quiet"], cwd=build.project, check=True, env=build.env)
    pattern = "bundle/release/*.aab" if task == "bundleRelease" else "apk/release/*.apk"
    found = sorted(outputs.glob(pattern))
    if len(found) != 1:
        raise SystemExit(f"gradle {task} made {[p.name for p in found]}, expected one file")
    return found[0]


def stop_gradle(build: Build) -> None:
    """Stops this build's Gradle daemon, if the project was made."""
    command = gradlew(build.project)
    if Path(command[-1]).exists():
        subprocess.run([*command, "--stop", "--quiet"], cwd=build.project, check=False, env=build.env)
