#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 19:21:15.852018
Revised: 2026/12/08 19:21:15.852018

Every setting the app reads from the environment is documented in .env.example.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src" / "renar_frontend"

_NAME = re.compile(r"[\"']((?:RENAR|FLET)_[A-Z0-9_]+)[\"']")

# Set by Flet's own runtime for the app to read, never by whoever runs it.
_SET_BY_FLET = frozenset({
    "FLET_APP_STORAGE_CACHE",
    "FLET_APP_STORAGE_DATA",
    "FLET_APP_STORAGE_TEMP",
    "FLET_SERVER_UDS_PATH",
})


def _names_read_by_the_app() -> set[str]:
    names: set[str] = set()
    for path in SOURCE.rglob("*.py"):
        names.update(_NAME.findall(path.read_text(encoding="utf-8")))
    return names - _SET_BY_FLET


def test_every_setting_is_in_env_example() -> None:
    documented = (ROOT / ".env.example").read_text(encoding="utf-8")
    missing = sorted(name for name in _names_read_by_the_app() if name not in documented)
    assert not missing, f"not documented in .env.example: {missing}"


def test_the_scan_finds_the_settings() -> None:
    names = _names_read_by_the_app()
    assert {"RENAR_API_URL", "RENAR_STALL_LOG", "FLET_SECRET_KEY"} <= names
