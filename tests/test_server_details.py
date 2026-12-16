#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 18:39:50.000321
Revised: 2026/12/14 18:35:23.458829

The server's error details reach the screen translated: every detail the app
can show (i18n/server_details.py) is a key in every translation table, and,
when a renar-backend checkout sits next to this repository, every literal
detail the backend sends outside the admin panel is either in that list or
named as one the app never shows.
"""

import ast
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from i18n import LANGUAGES, get_lang, show_lang
from i18n.server_details import NOT_SHOWN, SERVER_DETAIL_ALIASES, SERVER_DETAIL_PATTERNS, SERVER_DETAILS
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


# Backend helpers whose last positional argument is the detail an answer carries (not a `detail=` keyword).
_REFUSAL_HELPERS = {"_rejected", "WatchDateError"}


def _literal(value: ast.AST, constants: dict[str, str]) -> str | None:
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return value.value
    if isinstance(value, ast.Name):
        return constants.get(value.id)
    return None


def _detail_values(node: ast.AST) -> list[ast.AST]:
    if isinstance(node, ast.keyword) and node.arg == "detail":
        return [node.value]
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _REFUSAL_HELPERS
        and node.args
    ):
        return [node.args[-1]]
    return []


def _details_in(tree: ast.AST) -> set[str]:
    constants = _constants(tree)
    found = (_literal(value, constants) for node in ast.walk(tree) for value in _detail_values(node))
    return {detail for detail in found if detail is not None}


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
    listed = set(SERVER_DETAILS) | set(NOT_SHOWN) | set(SERVER_DETAIL_ALIASES)
    unlisted = sorted(
        detail
        for detail in _backend_details() - listed
        if not any(pattern.fullmatch(detail) for pattern, _key in SERVER_DETAIL_PATTERNS)
    )
    assert not unlisted, f"add these to i18n/server_details.py and translate them: {unlisted}"


def test_every_alias_and_pattern_text_is_translated_everywhere():
    shown = set(SERVER_DETAIL_ALIASES.values()) | {key for _pattern, key in SERVER_DETAIL_PATTERNS}
    for lang, table in TRANSLATIONS.items():
        missing = sorted(shown - set(table))
        assert not missing, f"[{lang}] untranslated shown lines: {missing}"


_IMPORT_LIMITS = _BACKEND / "users" / "import_limits.py"


@pytest.mark.skipif(not _BACKEND.is_dir(), reason="no renar-backend checkout next to this repository")
def test_the_import_refusals_are_listed():
    """An upload's refusal is a message the import reader raises; the answer carries it as its detail, which the
    literal scan above can't see."""
    tree = ast.parse(_IMPORT_LIMITS.read_text(encoding="utf-8"))
    messages = {
        node.args[0].value
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "__init__"
        and node.args
        and isinstance(node.args[0], ast.Constant)
        and isinstance(node.args[0].value, str)
    }
    assert messages, "found no refusal messages: the scan is broken"
    listed = set(SERVER_DETAILS) | set(NOT_SHOWN) | set(SERVER_DETAIL_ALIASES)
    unlisted = sorted(messages - listed)
    assert not unlisted, f"add these to i18n/server_details.py and translate them: {unlisted}"


# The app's languages as the backend's lang pattern (schemas/media.py APP_LANGUAGE) takes them.
_BACKEND_LANGUAGE = re.compile(r"en|gl|pt|es|eo")
_BACKEND_SCHEMA = _BACKEND / "schemas" / "media.py"


@pytest.mark.skipif(not _BACKEND.is_dir(), reason="no renar-backend checkout next to this repository")
def test_the_backend_language_pattern_is_the_app_languages():
    match = re.search(r'APP_LANGUAGE = r"\^\(([a-z|]+)\)\$"', _BACKEND_SCHEMA.read_text(encoding="utf-8"))
    assert match, "APP_LANGUAGE not found: the scan is broken"
    assert set(match.group(1).split("|")) == set(LANGUAGES)


@pytest.mark.parametrize("code", sorted(LANGUAGES))
def test_each_app_locale_is_a_language_the_backend_takes(code):
    page = SimpleNamespace()
    show_lang(page, code)
    assert get_lang(page) == code
    assert _BACKEND_LANGUAGE.fullmatch(get_lang(page))


@pytest.mark.parametrize("stored", ["pt-BR", "gl_ES", "en-US", "fr", "", "EN"])
def test_a_regional_or_unknown_locale_is_sent_as_one_the_backend_takes(stored):
    page = SimpleNamespace()
    show_lang(page, stored)
    assert _BACKEND_LANGUAGE.fullmatch(get_lang(page))
