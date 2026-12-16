#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 17:46:34.295585
Revised: 2026/12/13 07:47:10.162084

Build-side collection of the Flutter packages' notices: every package in the
flet build's pubspec.lock (from the pub cache, or a local path), and the Flutter
SDK's own LICENSE, which covers every `sdk` package.
"""

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from license_data import (
    APACHE,
    LICENSE_FILE,
    PROJECT,
    MissingLicenseError,
    Notice,
    by_name,
    fallback_license,
    identify_license,
)

# Packages whose folder has no LICENSE file (see license_data.fallback_license):
# flet_secure_storage and flet_webview are flet's Dart side (Apache-2.0); flet_apk_installer,
# flet_barcode_scanner, flet_splash_theme and icon_theme_switcher live in this repository.
_FALLBACKS = {
    "flet_apk_installer": PROJECT,
    "flet_barcode_scanner": PROJECT,
    "flet_splash_theme": PROJECT,
    "flet_secure_storage": APACHE,
    "flet_webview": APACHE,
    "icon_theme_switcher": PROJECT,
}


@dataclass(frozen=True)
class _Locked:
    name: str
    version: str
    source: str
    url: str
    path: str


def _yaml_scalar(raw: str) -> str:
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] == '"':
        return value[1:-1].replace("\\\\", "\\")
    return value


def _packages_lines(text: str) -> list[str]:
    """The indented lines under the top-level `packages:` key of a pubspec.lock."""
    lines: list[str] = []
    in_packages = False
    for line in text.splitlines():
        if not line.startswith(" "):
            in_packages = line.rstrip() == "packages:"
        elif in_packages:
            lines.append(line)
    return lines


@dataclass
class _PackageParse:
    """The packages read so far, and whether the line being read is inside a package's `description`."""

    entries: list[dict] = field(default_factory=list)
    in_description: bool = False


# Size reason: over the limits until BACKLOG B67 splits it.
def _package_field(parse: _PackageParse, indent: int, key: str, value: str) -> None:
    """Files one indented line of the `packages:` block: a new package, one of its fields, or a field of its
    `description` (the lines that follow a `description:` key until the next field)."""
    if indent == 2:
        parse.entries.append({"name": key, "description": {}})
        parse.in_description = False
    elif indent == 4 and parse.entries:
        parse.in_description = key == "description" and not value.strip()
        if not parse.in_description:
            parse.entries[-1][key] = _yaml_scalar(value)
    elif indent == 6 and parse.in_description and parse.entries:
        parse.entries[-1]["description"][key] = _yaml_scalar(value)


def _packages_block(text: str) -> list[dict]:
    """One dict per package: its own fields, and its `description` as a dict. Pub writes the
    file in a fixed layout (two spaces per nesting level), so only these fields are read."""
    parse = _PackageParse()
    for line in _packages_lines(text):
        indent = len(line) - len(line.lstrip(" "))
        key, _sep, value = line.strip().partition(":")
        _package_field(parse, indent, key, value)
    return parse.entries


def _parse_lock(text: str) -> list[_Locked]:
    return [_locked(entry) for entry in _packages_block(text)]


def _locked(entry: dict) -> _Locked:
    description = entry["description"] if isinstance(entry.get("description"), dict) else {}
    return _Locked(
        name=entry["name"],
        version=entry.get("version", ""),
        source=entry.get("source", ""),
        url=description.get("url", ""),
        path=description.get("path", ""),
    )


def _folder_license_text(folder: Path | None) -> str:
    if folder is None or not folder.is_dir():
        return ""
    names = sorted(p for p in folder.iterdir() if p.is_file() and LICENSE_FILE.search(p.name))
    return "\n\n".join(p.read_text(encoding="utf-8").strip() for p in names)


def _package_folder(package: _Locked, base: Path, pub_cache: Path) -> Path | None:
    if package.source == "hosted":
        host = urlparse(package.url).netloc or "pub.dev"
        return pub_cache / "hosted" / host / f"{package.name}-{package.version}"
    if package.source == "path":
        return (base / package.path).resolve()
    return None


def _flutter_notice(package: _Locked, base: Path, pub_cache: Path) -> Notice:
    own = _folder_license_text(_package_folder(package, base, pub_cache))
    if own:
        return Notice(package.name, package.version, identify_license(own), own)
    kind = _FALLBACKS.get(package.name)
    if kind is None:
        raise MissingLicenseError(f"{package.name} {package.version}: no LICENSE file in its package folder")
    fallback_name, fallback_text = fallback_license(kind)
    return Notice(package.name, package.version, fallback_name, fallback_text)


def _sdk_notice(sdk_root: Path | None) -> Notice:
    if sdk_root is None:
        raise MissingLicenseError("the Flutter SDK's location is unknown, so its LICENSE can't be read")
    text = _folder_license_text(sdk_root)
    if not text:
        raise MissingLicenseError(f"no LICENSE file in the Flutter SDK at {sdk_root}")
    version_file = sdk_root / "version"
    version = version_file.read_text(encoding="utf-8").strip() if version_file.is_file() else sdk_root.name
    return Notice("Flutter SDK", version, identify_license(text), text)


def flutter_licenses(pubspec_lock: Path, pub_cache: Path, sdk_root: Path | None = None) -> list[Notice]:
    """One notice per package of the pubspec.lock (hosted, or a local path), plus one notice
    for the Flutter SDK that supplies every `sdk` package. Sorted by name."""
    base = pubspec_lock.parent
    notices: list[Notice] = []
    uses_sdk = False
    for package in _parse_lock(pubspec_lock.read_text(encoding="utf-8")):
        if package.source == "sdk":
            uses_sdk = True
        else:
            notices.append(_flutter_notice(package, base, pub_cache))
    if uses_sdk:
        notices.append(_sdk_notice(sdk_root))
    return sorted(notices, key=by_name)


def stale_packages(pubspec_lock: Path, pub_cache: Path) -> list[str]:
    """The hosted packages of a pubspec.lock whose folder isn't in the pub cache, as
    "name version". A lock left by an older build names versions the cache has moved past;
    a lock the flet pass has just written names none."""
    return [
        f"{package.name} {package.version}"
        for package in _parse_lock(pubspec_lock.read_text(encoding="utf-8"))
        if package.source == "hosted" and not _package_folder(package, pubspec_lock.parent, pub_cache).is_dir()
    ]


def flutter_sdk_root(build_dir: Path) -> Path | None:
    """The Flutter SDK the build used: `flutter.sdk` in build/flutter/android/local.properties
    (written by the flet build), else FLUTTER_ROOT, else `flutter` on PATH."""
    props = build_dir / "android" / "local.properties"
    if props.is_file():
        for line in props.read_text(encoding="utf-8").splitlines():
            if line.startswith("flutter.sdk="):
                return Path(line.partition("=")[2].strip().replace("\\\\", "\\"))
    if os.environ.get("FLUTTER_ROOT"):
        return Path(os.environ["FLUTTER_ROOT"])
    which = shutil.which("flutter")
    return Path(which).resolve().parents[1] if which else None


def default_pub_cache() -> Path:
    """Where pub keeps its packages: PUB_CACHE, else %LOCALAPPDATA%\\Pub\\Cache on Windows, else ~/.pub-cache."""
    if os.environ.get("PUB_CACHE"):
        return Path(os.environ["PUB_CACHE"])
    local = os.environ.get("LOCALAPPDATA")
    if os.name == "nt" and local:
        return Path(local) / "Pub" / "Cache"
    return Path.home() / ".pub-cache"
