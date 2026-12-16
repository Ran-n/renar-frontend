#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 17:46:33.887719
Revised: 2026/12/13 07:47:10.225575

Build-side collection of the Python packages' notices: the installed distributions
that the app's `[project].dependencies` pull in, each with the license files its
distribution ships.
"""

import re
import tomllib
from importlib import metadata
from pathlib import Path

from license_data import (
    APACHE,
    LICENSE_FILE,
    PROJECT,
    PROJECT_ROOT,
    MissingLicenseError,
    Notice,
    by_name,
    fallback_license,
    identify_license,
)

# Packages whose distribution ships no license file (see license_data.fallback_license).
# flet-apk-installer is part of this repository.
_FALLBACKS = {
    "flet": APACHE,
    "flet-apk-installer": PROJECT,
    "flet-barcode-scanner": PROJECT,
    "flet-splash-theme": PROJECT,
}


def _installed_closure(requirements: list[str]) -> list[metadata.Distribution]:
    """The installed distributions the requirements need, transitively. Extras and markers
    that don't hold for this interpreter (the dev group, other platforms) are skipped; a
    required package that isn't installed stops the build."""
    # Build-time only: the packaged app reads stamps, so `packaging` is never needed there.
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name

    found: dict[str, metadata.Distribution] = {}
    pending = list(requirements)
    while pending:
        req = Requirement(pending.pop())
        key = canonicalize_name(req.name)
        if key in found or (req.marker is not None and not req.marker.evaluate()):
            continue
        try:
            dist = metadata.distribution(req.name)
        except metadata.PackageNotFoundError:
            raise MissingLicenseError(f"{req.name}: required but not installed, so its license can't be read") from None
        found[key] = dist
        pending.extend(dist.requires or [])
    return list(found.values())


def _declared_license(dist_metadata) -> str:
    expression = (dist_metadata.get("License-Expression") or "").strip()
    if expression:
        return expression
    value = (dist_metadata.get("License") or "").strip()
    return value if value and "\n" not in value and len(value) <= 60 else ""


def _dist_license_text(dist: metadata.Distribution) -> str:
    texts = []
    for file in dist.files or []:
        if LICENSE_FILE.search(str(file)):
            texts.append(dist.locate_file(file).read_text(encoding="utf-8").strip())
    return "\n\n".join(text for text in texts if text)


def _normalised(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _python_notice(dist: metadata.Distribution) -> Notice:
    name, version = dist.metadata["Name"], dist.version
    text = _dist_license_text(dist)
    if text:
        return Notice(name, version, _declared_license(dist.metadata) or identify_license(text), text)
    kind = _FALLBACKS.get(_normalised(name))
    if kind is None:
        raise MissingLicenseError(f"{name} {version}: its distribution has no license file")
    fallback_name, fallback_text = fallback_license(kind)
    return Notice(name, version, _declared_license(dist.metadata) or fallback_name, fallback_text)


def python_licenses(pyproject: Path = PROJECT_ROOT / "pyproject.toml") -> list[Notice]:
    """One notice per installed package the `[project].dependencies` need, sorted by name."""
    requirements = tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["dependencies"]
    notices = [_python_notice(dist) for dist in _installed_closure(requirements)]
    return sorted(notices, key=by_name)
