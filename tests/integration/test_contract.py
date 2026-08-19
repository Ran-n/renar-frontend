#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:14:21.401999
Revised: 2026/08/19 12:15:25.911864

Contract test: every request ApiClient can issue must be a route the live
backend actually documents in its own OpenAPI schema, under the same HTTP
method. Catches drift the two repos' independent unit suites can't see —
a renamed/removed backend route, or a frontend call built against a path
that never matched the route in the first place — without hand-maintaining
a duplicate list of endpoints to keep in sync with api_client.py.

Requests are found by statically parsing api_client.py's self._request(...)
call sites (source, not by running it) and rendering each path argument
back into OpenAPI's {param} template form; an f-string interpolating
anything other than a bare variable name is skipped rather than guessed at
(see _render_path).
"""

import ast
from pathlib import Path

import httpx
import pytest

pytestmark = [pytest.mark.integration, pytest.mark.contract]

_API_CLIENT_SRC = Path(__file__).resolve().parents[2] / "src" / "renar_frontend" / "api_client.py"
_HTTP_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}


def _render_path(node: ast.expr) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        parts = []
        for value in node.values:
            if isinstance(value, ast.Constant):
                parts.append(str(value.value))
            elif isinstance(value, ast.FormattedValue) and isinstance(value.value, ast.Name):
                parts.append("{" + value.value.id + "}")
            else:
                return None  # non-trivial interpolation: can't statically resolve, skip
        return "".join(parts)
    return None


def _extract_request_calls() -> set[tuple[str, str]]:
    """Every (METHOD, path-template) pair ApiClient issues via self._request(...)."""
    tree = ast.parse(_API_CLIENT_SRC.read_text(encoding="utf-8"))
    calls: set[tuple[str, str]] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not (isinstance(func, ast.Attribute) and func.attr == "_request"):
            continue
        if len(node.args) < 2:
            continue
        method_node, path_node = node.args[0], node.args[1]
        if not (isinstance(method_node, ast.Constant) and isinstance(method_node.value, str)):
            continue
        path = _render_path(path_node)
        if path is not None:
            calls.add((method_node.value, path))
    return calls


def test_extraction_finds_known_request_call_sites():
    """Sanity check on the AST walk itself, independent of any live backend —
    a change to _request's call shape that broke extraction should fail
    here, not silently pass the contract test below with zero coverage."""
    calls = _extract_request_calls()
    assert ("GET", "/auth/me") in calls
    assert ("GET", "/media/{item_id}/episodes") in calls
    assert len(calls) > 40


def test_every_apiclient_request_matches_a_documented_backend_route(live_backend):
    schema = httpx.get(f"{live_backend}/openapi.json", timeout=10).json()
    documented: dict[str, set[str]] = {}
    for path, methods in schema["paths"].items():
        for method in methods:
            if method.upper() in _HTTP_METHODS:
                documented.setdefault(method.upper(), set()).add(path)

    missing = [
        f"{method} {path}"
        for method, path in sorted(_extract_request_calls())
        if path not in documented.get(method, set())
    ]
    assert not missing, "ApiClient calls routes the backend does not document:\n" + "\n".join(missing)
