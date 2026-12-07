#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 03:02:57.998852
Revised: 2026/12/07 16:22:47.796843

i18n completeness: every user-facing string must exist in every locale.

Three invariants:
 - all locale tables share one key set (no language lags behind),
 - every `_("...")` literal in the source is a key in every table,
 - a translation keeps exactly the `{placeholder}` tokens of its source.
"""

import ast
import re

from conftest import SRC

from i18n.translations import TRANSLATIONS

_PLACEHOLDER = re.compile(r"\{[a-z_]+\}")


def _sourced_strings() -> set[str]:
    """All string literals passed to the translation function `_()`."""
    found = set()
    for py in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(py.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)  # noqa: PLR0916 until BACKLOG B63 splits it
                and isinstance(node.func, ast.Name)
                and node.func.id == "_"
                and len(node.args) == 1
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                found.add(node.args[0].value)
    return found


def test_all_locales_share_one_key_set():
    union = set().union(*(set(t) for t in TRANSLATIONS.values()))
    for lang, table in TRANSLATIONS.items():
        missing = union - set(table)
        assert not missing, f"[{lang}] missing keys: {sorted(missing)}"


def test_every_sourced_string_is_translated_everywhere():
    sourced = _sourced_strings()
    assert sourced, "AST scan found no _() strings — scan is broken"
    for lang, table in TRANSLATIONS.items():
        missing = sourced - set(table)
        assert not missing, f"[{lang}] missing keys: {sorted(missing)}"


def test_translations_keep_source_placeholders():
    for lang, table in TRANSLATIONS.items():
        for source, translated in table.items():
            expected = set(_PLACEHOLDER.findall(source))
            got = set(_PLACEHOLDER.findall(translated))
            assert expected == got, f"[{lang}] {source!r} -> {translated!r}: placeholders {expected} != {got}"
