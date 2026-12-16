#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 18:38:18.691070
Revised: 2026/12/13 22:25:41.177778


Static check: no view sets a Text or TextStyle colour from a fill-only Material role. Text colour comes from the text
roles that `tests/test_theme_contrast.py` checks at 4.5:1, so a fill role (outline, surface, container, primary,
secondary, an accent) never reaches text.

Two ways a view sets a text colour are checked: the `color=` keyword of an ft.Text or ft.TextStyle call, and an
assignment `<text>.color = value` to a name or attribute the same file binds to such a call (`status = ft.Text(...)`,
then `status.color = ft.Colors.ERROR`). An icon's or a container's colour is not text, so an assignment to one of those
is not checked.
"""

import ast
from pathlib import Path

_SRC = Path(__file__).resolve().parent.parent / "src" / "renar_frontend"

# Material roles a Text colour may take: each is a text role the contrast test covers. PRIMARY and ERROR are fills too,
# so their text goes through branding.text_colors (text_primary / text_error, or page_text_shade) instead.
_TEXT_ROLE_NAMES = {"ON_SURFACE", "ON_SURFACE_VARIANT", "ON_PRIMARY", "ON_PRIMARY_CONTAINER", "ON_SECONDARY"}
# Hard-coded colours that sit on photos or fixed dark sheets, not on the theme (not checked against the theme).
_FIXED_TEXT_COLORS = {"WHITE", "WHITE_70", "BLACK", "TRANSPARENT"}
_TEXT_CALLS = {"Text", "TextStyle"}


def _views_text_colour_violations() -> list[str]:
    """Each text colour of the views and branding that takes a Material role outside the text set, or an accent
    subscript. Returns "file:line ROLE" strings."""
    bad = []
    for path in sorted(_SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        bad += _file_violations(path, tree)
    return bad


def _file_violations(path: Path, tree: ast.AST) -> list[str]:
    """The text-colour violations of one file: the `color=` keywords of its Text/TextStyle calls, and its assignments of
    `color` to a Text/TextStyle target."""
    keywords = [v for node in _text_calls(tree) for v in _colour_violations_of(path, node)]
    assigned = [v for value in _colour_assignments(tree, _text_targets(tree)) for v in _colour_violation(path, value)]
    return keywords + assigned


def _text_calls(tree: ast.AST) -> list[ast.Call]:
    return [node for node in ast.walk(tree) if isinstance(node, ast.Call) and _call_name(node) in _TEXT_CALLS]


def _text_targets(tree: ast.AST) -> set[str]:
    """The names and attributes the file binds to a Text or TextStyle call, as source text (`status`, `self.text`)."""
    return {
        ast.unparse(target)
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and _call_name(node.value) in _TEXT_CALLS
        for target in node.targets
    }


def _colour_assignments(tree: ast.AST, text_targets: set[str]) -> list[ast.expr]:
    """The values of each `<target>.color = value` whose target object is one of `text_targets`."""
    values = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if _is_colour_of(target, text_targets):
                values.append(node.value)
    return values


def _is_colour_of(target: ast.expr, text_targets: set[str]) -> bool:
    return isinstance(target, ast.Attribute) and target.attr == "color" and ast.unparse(target.value) in text_targets


def _colour_violations_of(path: Path, call: ast.Call) -> list[str]:
    return [v for kw in call.keywords if kw.arg == "color" for v in _colour_violation(path, kw.value)]


def _call_name(node: ast.Call) -> str:
    func = node.func
    return func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")


def _colour_violation(path: Path, value: ast.expr) -> list[str]:
    """The violations in one colour value; a conditional expression is checked in both of its branches."""
    if isinstance(value, ast.IfExp):
        return _colour_violation(path, value.body) + _colour_violation(path, value.orelse)
    where = f"{path.relative_to(_SRC.parent.parent)}:{value.lineno}"
    if isinstance(value, ast.Attribute) and _is_colors_attr(value):
        role = value.attr
        if role in _TEXT_ROLE_NAMES or role in _FIXED_TEXT_COLORS:
            return []
        return [f"{where} {role}"]
    if isinstance(value, ast.Subscript) and isinstance(value.value, ast.Call) and _call_name(value.value) == "accents":
        return [f"{where} accent subscript"]
    return []


def _is_colors_attr(node: ast.Attribute) -> bool:
    base = node.value
    return isinstance(base, ast.Attribute) and base.attr == "Colors"


def _violations_in(source: str) -> list[str]:
    """The violations of a snippet, as if it were a file of the source tree."""
    return _file_violations(_SRC / "snippet.py", ast.parse(source))


def test_views_set_text_colours_only_from_text_roles() -> None:
    """Static check: no Text or TextStyle takes its colour from a fill-only role (outline, surface, container, primary,
    secondary, an accent); those reads at fill contrast. Text colour comes from `text_colors` instead."""
    assert _views_text_colour_violations() == []


def test_the_check_catches_a_keyword_colour_from_a_fill_role() -> None:
    assert len(_violations_in("label = ft.Text('x', color=ft.Colors.PRIMARY)")) == 1


def test_the_check_catches_an_attribute_assignment_to_a_text() -> None:
    violations = _violations_in("status = ft.Text('')\nstatus.color = ft.Colors.ERROR")
    assert len(violations) == 1
    assert violations[0].endswith("snippet.py:2 ERROR"), violations


def test_the_check_catches_both_branches_of_a_conditional_assignment() -> None:
    source = "status = ft.Text('')\nstatus.color = ft.Colors.PRIMARY if on else ft.Colors.ON_SURFACE"
    assert len(_violations_in(source)) == 1


def test_the_check_catches_an_attribute_text_assigned_in_the_same_file() -> None:
    source = (
        "class V:\n    def build(self):\n        self.text = ft.Text('')\n        self.text.color = ft.Colors.ERROR"
    )
    assert len(_violations_in(source)) == 1


def test_the_check_catches_an_accent_assigned_to_a_text() -> None:
    violations = _violations_in("season = ft.Text('')\nseason.color = accents(page)['yellow']")
    assert len(violations) == 1
    assert violations[0].endswith("snippet.py:2 accent subscript"), violations


def test_the_check_leaves_icon_and_container_colours_alone() -> None:
    source = (
        "icon = ft.Icon(ft.Icons.CHECK)\nicon.color = ft.Colors.PRIMARY\n"
        "box = ft.Container()\nbox.color = ft.Colors.ERROR"
    )
    assert _violations_in(source) == []


def test_the_check_passes_text_roles_and_fixed_colours() -> None:
    source = "status = ft.Text('', color=ft.Colors.ON_SURFACE)\nstatus.color = ft.Colors.WHITE"
    assert _violations_in(source) == []
