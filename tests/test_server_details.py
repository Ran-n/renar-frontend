#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 18:39:50.000321
Revised: 2026/12/08 18:39:50.000321

The server's error details reach the screen translated: every detail the app
can show (i18n/server_details.py) is a key in every translation table, and,
when a renar-backend checkout sits next to this repository, every literal
detail the backend sends outside the admin panel is either in that list or
named as one the app never shows.
"""

import ast
from pathlib import Path

import pytest

from i18n.server_details import NOT_SHOWN, SERVER_DETAILS
from i18n.translations import TRANSLATIONS

_BACKEND = Path(__file__).resolve().parents[2] / "renar-backend" / "src" / "renar_backend"
# Only the admin panel and the release upload answer with these files' details.
_ADMIN_ONLY = ("routers/admin/", "app_releases.py", "routers/app_releases.py")


def test_every_server_detail_is_translated_everywhere():
    for lang, table in TRANSLATIONS.items():
        missing = [detail for detail in SERVER_DETAILS if detail not in table]
        assert not missing, f"[{lang}] untranslated server details: {missing}"


def test_the_lists_dont_overlap_or_repeat():
    assert len(set(SERVER_DETAILS)) == len(SERVER_DETAILS)
    assert not set(SERVER_DETAILS) & set(NOT_SHOWN)


def _constants(tree: ast.AST) -> dict[str, str]:
    found = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            found.update({t.id: node.value.value for t in node.targets if isinstance(t, ast.Name) and t.id.isupper()})
    return found


def _details_in(tree: ast.AST) -> set[str]:
    constants = _constants(tree)
    details = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg == "detail":
            value = node.value
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                details.add(value.value)
            elif isinstance(value, ast.Name) and value.id in constants:
                details.add(constants[value.id])
    return details


def _backend_details() -> set[str]:
    """Literal details from every backend file the app's routes can answer with."""
    details = set()
    for path in _BACKEND.rglob("*.py"):
        if path.relative_to(_BACKEND).as_posix().startswith(_ADMIN_ONLY):
            continue
        details |= _details_in(ast.parse(path.read_text(encoding="utf-8")))
    return details


@pytest.mark.skipif(not _BACKEND.is_dir(), reason="no renar-backend checkout next to this repository")
def test_the_list_holds_every_detail_the_backend_sends_the_app():
    unlisted = sorted(_backend_details() - set(SERVER_DETAILS) - set(NOT_SHOWN))
    assert not unlisted, f"add these to i18n/server_details.py and translate them: {unlisted}"
