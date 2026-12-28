#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 03:02:57.998852
Revised: 2026/12/28 06:59:52.901326

i18n completeness: every user-facing string must exist in every locale.

Four invariants:
 - all locale tables share one key set (no language lags behind),
 - every `_("...")` literal in the source is a key in every table,
 - a translation keeps exactly the `{placeholder}` tokens of its source,
 - no text has an em-dash in it.
"""

import ast
import re
from pathlib import Path

import pytest

from i18n.translations import TRANSLATIONS

# the app's source folder; not `from conftest import SRC`, which is ambiguous once tests/rendered/ is collected
SRC = Path(__file__).resolve().parent.parent / "src" / "renar_frontend"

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


# Prose-looking strings in label tables that aren't shown as written: lookup
# keys from TMDB (their displayed values are translated) and the brand name.
_NOT_LABELS = frozenset({"Returning Series", "In Production", "Pilot", "Renar"})
_PROSE = re.compile(r"^(?=.*[a-z])(?:[A-Z][a-z]|.*\s)")


def _calls_translation_on_a_variable(tree: ast.Module) -> bool:
    return any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "_"
        and len(node.args) == 1
        and not isinstance(node.args[0], ast.Constant)
        for node in ast.walk(tree)
    )


def _table_labels() -> set[str]:
    """Labels kept in module-level tables (KIND_RECAP, _CATEGORIES, ...) and
    translated through `_(label)`, which the literal scan can't see: the
    prose-looking strings of every module-level dict/list/tuple/set in a
    module that calls `_()` on a variable."""
    found = set()
    for py in SRC.rglob("*.py"):
        tree = ast.parse(py.read_text(encoding="utf-8"))
        translates_here = _calls_translation_on_a_variable(tree)
        for node in tree.body:
            target = node.targets[0] if isinstance(node, ast.Assign) else getattr(node, "target", None)
            name = getattr(target, "id", "")
            value = getattr(node, "value", None)
            if name.startswith("__") or not isinstance(value, ast.Dict | ast.List | ast.Tuple | ast.Set):
                continue
            if not translates_here and not (name.endswith("_STYLES") or name == "THEMES"):
                # the theme and style tables (THEMES, PROGRESS_STYLES, ...) live in themes.py and are translated by
                # the views
                continue
            found |= {
                const.value
                for const in ast.walk(value)
                if isinstance(const, ast.Constant) and isinstance(const.value, str) and _PROSE.match(const.value)
            }
    return found - _NOT_LABELS


def test_every_table_label_is_translated_everywhere():
    labels = _table_labels()
    assert "Rewatches recorded" in labels, "table scan found no import recap labels: scan is broken"
    assert "Capsule bar" in labels, "table scan found no style labels: scan is broken"
    assert "Ayu light" in labels, "table scan found no theme labels: scan is broken"
    for lang, table in TRANSLATIONS.items():
        missing = labels - set(table)
        assert not missing, f"[{lang}] missing table labels: {sorted(missing)}"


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


def test_no_text_has_a_dash_for_punctuation():
    """ "—" stands for a value there isn't; in a sentence a full stop, a colon or a comma does its work."""
    for lang, table in TRANSLATIONS.items():
        dashed = [source for source, text in table.items() if any("—" in shown != "—" for shown in (source, text))]
        assert not dashed, f"[{lang}] {dashed}"


@pytest.mark.parametrize(
    "key",
    [
        # regression: left in English in GL, PT and ES
        "top {pct}%",
        "bottom {pct}%",
        # the singular wording for exactly one, added with the one-item fixes
        "{n} more tap to reveal server settings",
        "{n} more tap to hide server settings",
        "{n} page",
        "{name} · {n} ep",
    ],
)
def test_new_and_fixed_keys_are_translated_outside_english(key):
    for lang, table in TRANSLATIONS.items():
        if lang != "en":
            assert table[key] != key, f"[{lang}] {key!r} is still English"
