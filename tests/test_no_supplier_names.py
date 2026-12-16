#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 14:08:32.605449
Revised: 2026/12/11 14:14:26.897454


TODO 78's grep test: the app talks to Renar's own routes only, so no source
file names a catalog supplier in a route, a field, a name or a dict key. The
scan reads the syntax tree (docstrings and comments are not code), and the
files allowed to name a supplier are the ones that credit it to the user:
the attribution page, the translated attribution strings, and the score
source marks (TMDB's average) on rating badges and share cards.
"""

import ast
import re
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "renar_frontend"
SUPPLIER = re.compile(r"tmdb|openlibrary|open_library|wikidata|cover_id|source_url|by_tmdb|/books", re.IGNORECASE)

# file (relative to src/renar_frontend) -> why it may name a supplier
ATTRIBUTION = {
    "views/profile/legal_view.py": "the attribution page: TMDB's required notice and logo",
    "i18n/translations.py": "translated attribution strings and the score-source labels",
    "views/title/rating_widget.py": "the TMDB score-source mark on a rating badge",
    "views/title/episode_header.py": "the TMDB score-source of an episode's badges",
    "views/title/episode_grid.py": "the TMDB score-source of an episode's grade",
    "views/title/title_view.py": "the TMDB score-source of a title's badges",
    "share.py": "the TMDB score-source of a share card",
    "share_badges.py": "the TMDB score-source mark drawn on a share card",
    "share_icons.py": "the TMDB score-source icon drawn on a share card",
    "share_palette.py": "the TMDB brand colours of the score-source mark",
    "share_prefs.py": "the share settings naming the TMDB score source",
    "share_title_cards.py": "the TMDB score-source of a share card",
}


def _module_files() -> list[Path]:
    return sorted(path for path in SRC.rglob("*.py") if "__pycache__" not in path.parts)


def _docstrings(tree: ast.AST) -> set[int]:
    """The ids of the string constants that are docstrings (not code)."""
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                found.add(id(body[0].value))
    return found


def _names_in_code(tree: ast.AST) -> list[str]:
    """Every name, attribute, argument, keyword, dict key and string literal used as code."""
    skip = _docstrings(tree)
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.append(node.id)
        elif isinstance(node, ast.Attribute):
            names.append(node.attr)
        elif isinstance(node, ast.arg | ast.keyword) and getattr(node, "arg", None):
            names.append(node.arg)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.append(node.name)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip:
            names.append(node.value)
    return names


def _findings() -> list[str]:
    found = []
    for path in _module_files():
        rel = path.relative_to(SRC).as_posix()
        if rel in ATTRIBUTION:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        found += [f"{rel}: {name!r}" for name in _names_in_code(tree) if SUPPLIER.search(name)]
    return found


def test_no_supplier_is_named_in_code_outside_the_attribution_files():
    assert not _findings(), "\n".join(_findings())


@pytest.mark.parametrize("rel", sorted(ATTRIBUTION))
def test_every_attribution_file_exists(rel):
    assert (SRC / rel).is_file(), f"{rel} is listed as attribution but is gone: remove it from ATTRIBUTION"


def test_the_scan_sees_a_supplier_route_or_field_but_not_a_docstring():
    source = 'def f():\n    """A tmdb docstring."""\n    return {"tmdb_id": 1, "u": "/tmdb/search"}\n'
    names = _names_in_code(ast.parse(source))
    assert "tmdb_id" in names and "/tmdb/search" in names
    assert "A tmdb docstring." not in names
