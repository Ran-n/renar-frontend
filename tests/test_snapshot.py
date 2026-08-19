#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:18:08.838726
Revised: 2026/08/19 12:15:35.133599

Snapshot tests: a derived value is compared against a checked-in baseline
in tests/snapshots/ instead of hand-written expected data. Complements
test_translations.py's per-key completeness checks with a coarser view —
an entire language table shrinking or disappearing, or ApiClient's public
method surface changing — that a per-key diff wouldn't call out as clearly.
An intentional change is accepted by re-running with UPDATE_SNAPSHOTS=1,
which rewrites the baseline for review in the same diff as the change that
caused it.
"""

import json
import os
from pathlib import Path

import pytest

from api_client import ApiClient
from i18n.translations import TRANSLATIONS

pytestmark = pytest.mark.snapshot

_SNAP_DIR = Path(__file__).parent / "snapshots"
_UPDATE = os.environ.get("UPDATE_SNAPSHOTS") == "1"


def _check(name: str, value) -> None:
    path = _SNAP_DIR / f"{name}.json"
    serialized = json.dumps(value, indent=2, sort_keys=True) + "\n"
    if _UPDATE:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(serialized, encoding="utf-8")
        return
    if not path.exists():
        pytest.fail(f"no snapshot baseline at {path} — run with UPDATE_SNAPSHOTS=1 to create it")
    expected = path.read_text(encoding="utf-8")
    assert serialized == expected, f"snapshot {name!r} changed — if intentional, re-run with UPDATE_SNAPSHOTS=1"


def test_locale_table_sizes_snapshot():
    _check("locale_table_sizes", {lang: len(table) for lang, table in TRANSLATIONS.items()})


def test_api_client_public_methods_snapshot():
    methods = sorted(
        name for name in vars(ApiClient) if not name.startswith("_") and callable(getattr(ApiClient, name))
    )
    _check("api_client_public_methods", methods)
