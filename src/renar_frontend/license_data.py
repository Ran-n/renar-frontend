#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 17:46:33.561841
Revised: 2026/11/29 22:29:48.002040

The license data model for Profile → About: the notices and the app's own license,
their JSON stamp, the license names found in a notice's text, and the standard
texts shipped for packages that omit theirs.

Nothing here touches the network or a build tool: the packaged app only reads the
stamp, and the build side (license_python.py, license_flutter.py, licenses.py)
only writes it.
"""

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parents[1]
STAMP = PACKAGE_DIR / "_licenses.json"
# The app's own license, stamped on its own so the About screen's title never parses the whole notice stamp.
APP_STAMP = PACKAGE_DIR / "_app_license.json"

# Files of a distribution or package folder that carry a notice: anything under a
# `licenses/` folder, or a LICENSE / COPYING / NOTICE file at its top level.
LICENSE_FILE = re.compile(r"(^|/)(licenses/|(licen[cs]e|copying|notice)(\.(txt|md|rst))?$)", re.IGNORECASE)

APACHE = "apache-2.0"
PROJECT = "project"
_APACHE_TEXT = PACKAGE_DIR / "assets" / "licenses" / "apache-2.0.txt"

# Phrases that name a license when a package doesn't. Order matters: the three-clause
# BSD text contains the two-clause one's sentence, so it is checked first.
_PHRASES = (
    ("Apache License", "Apache-2.0"),
    ("Mozilla Public License", "MPL-2.0"),
    ("GNU LESSER GENERAL PUBLIC LICENSE", "LGPL"),
    ("GNU GENERAL PUBLIC LICENSE", "GPL"),
    ("Permission is hereby granted, free of charge", "MIT"),
    ("Permission to use, copy, modify, and/or distribute", "ISC"),
    ("Neither the name of", "BSD-3-Clause"),
    ("Redistribution and use in source and binary forms", "BSD-2-Clause"),
)

_VERSION_LINE = re.compile(r"^Version (\S+)\s*$", re.MULTILINE)


class MissingLicenseError(ValueError):
    """A bundled package has no license text, so its notice can't be shipped."""


@dataclass(frozen=True)
class Notice:
    name: str
    version: str
    license: str
    text: str


@dataclass(frozen=True)
class AppLicense:
    name: str
    version: str
    text: str


@dataclass(frozen=True)
class Licenses:
    app: AppLicense
    python: list[Notice]
    flutter: list[Notice]


def by_name(notice: Notice) -> str:
    return notice.name.lower()


def identify_license(text: str) -> str:
    """The license named by a notice's text, or "" when no known phrase matches."""
    for phrase, name in _PHRASES:
        if phrase in text:
            return name
    return ""


def app_license(root: Path = PROJECT_ROOT) -> AppLicense:
    """The project's LICENSE: its name (first line), the `Version X.Y` line and the full text."""
    path = root / "LICENSE"
    text = path.read_text(encoding="utf-8")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    match = _VERSION_LINE.search(text)
    if not lines or match is None:
        raise ValueError(f"{path}: needs a name line and a 'Version X.Y' line")
    return AppLicense(name=lines[0], version=match.group(1), text=text)


def fallback_license(kind: str) -> tuple[str, str]:
    """(license name, text) for a package that ships no text of its own: the standard
    Apache-2.0 text, or the project's own LICENSE."""
    if kind == APACHE:
        return "Apache-2.0", _APACHE_TEXT.read_text(encoding="utf-8")
    app = app_license()
    return f"{app.name} v{app.version}", app.text


def stamp_text(licenses: Licenses) -> str:
    return json.dumps(asdict(licenses), ensure_ascii=False, indent=1) + "\n"


def app_stamp_text(app: AppLicense) -> str:
    return json.dumps(asdict(app), ensure_ascii=False, indent=1) + "\n"


def app_license_from_json(text: str) -> AppLicense:
    return AppLicense(**json.loads(text))


def licenses_from_json(text: str) -> Licenses:
    data = json.loads(text)
    return Licenses(
        app=AppLicense(**data["app"]),
        python=[Notice(**item) for item in data["python"]],
        flutter=[Notice(**item) for item in data["flutter"]],
    )
