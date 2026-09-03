#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:14:21.401999
Revised: 2026/09/03 08:54:41.648624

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

test_documented_response_schemas_match_reality exercises the endpoints
that actually declare response_model= in the FastAPI decorator (the only
ones with a real response schema in app.openapi()) — fetches the OpenAPI
schema, calls each endpoint against a live backend, and jsonschema-validates
the real response body against the declared schema. $refs are resolved
locally against components/schemas before validation, avoiding any
jsonschema RefResolver API version dependency.
"""

import ast
import uuid
from pathlib import Path
from typing import Any

import httpx
import jsonschema
import pytest

from .conftest import TEST_PASSWORD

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


# ---------------------------------------------------------------------------
# Schema-validation helpers
# ---------------------------------------------------------------------------


def _inline_refs(node: Any, components: dict, _seen: frozenset[str] | None = None) -> Any:
    """Recursively substitute every $ref in *node* with its inlined component
    schema, resolving only local ``#/components/schemas/<Name>`` refs (the only
    kind FastAPI/Pydantic generates).  A frozenset of already-seen ref names
    guards against circular schemas — if a cycle is detected the ref is left
    as-is (jsonschema will treat the property as unconstrained rather than
    looping)."""
    if _seen is None:
        _seen = frozenset()
    if isinstance(node, dict):
        if "$ref" in node:
            ref: str = node["$ref"]
            name = ref.rsplit("/", 1)[-1]
            if name in _seen or name not in components:
                return {}  # cycle or unknown ref — leave unconstrained
            return _inline_refs(components[name], components, _seen | {name})
        return {k: _inline_refs(v, components, _seen) for k, v in node.items()}
    if isinstance(node, list):
        return [_inline_refs(item, components, _seen) for item in node]
    return node


def _response_schema(openapi: dict, path: str, method: str, status: int) -> dict:
    """Return the fully inlined jsonschema for *path*/*method*/*status* from an
    OpenAPI 3.x document, or raise ``KeyError`` if any level of that nesting
    is absent (meaning the endpoint has no declared response_model for that
    status code — callers should skip validation rather than letting this
    propagate)."""
    components = openapi.get("components", {}).get("schemas", {})
    raw = openapi["paths"][path][method.lower()]["responses"][str(status)]["content"]["application/json"]["schema"]
    return _inline_refs(raw, components)


def _assert_valid(openapi: dict, path: str, method: str, status: int, body: Any) -> None:
    """Validate *body* against the OpenAPI response schema for *path*/*method*/*status*.

    Raises ``jsonschema.ValidationError`` on mismatch — the test should NOT
    catch this; a mismatch is a genuine backend bug, not something to work
    around in the test."""
    schema = _response_schema(openapi, path, method, status)
    jsonschema.validate(instance=body, schema=schema)


# ---------------------------------------------------------------------------
# Response-schema contract test
# ---------------------------------------------------------------------------


def test_documented_response_schemas_match_reality(live_backend):
    """For every endpoint that declares ``response_model=`` in its FastAPI
    decorator (the only ones with a real schema in ``app.openapi()``), call the
    live backend and assert the real response body validates against the
    declared schema.

    Covered endpoints (Tier A — response_model-declared AND exercisable via
    existing integration-test infra):
      • GET  /auth/registration-status  → RegistrationStatus        (unauthenticated)
      • POST /auth/register             → UserOut                   (status 201)
      • POST /auth/login                → Token
      • GET  /auth/me                   → UserOut
      • POST /media                     → LibraryEntryOut           (status 201)
      • GET  /media                     → list[LibraryEntryOut]
      • GET  /media/{item_id}           → LibraryEntryOut
      • POST /comments                  → CommentOut                (status 201)
      • GET  /comments                  → list[CommentOut]
      • GET  /notifications             → list[NotificationOut]
      • GET  /notifications/unread_count → UnreadCountOut
      • POST /lists                     → ListOut                   (status 201)
      • GET  /lists                     → list[ListOut]
      • GET  /lists/{list_id}           → ListDetailOut
      • GET  /users/search              → list[PublicUserOut]
      • GET  /feed                      → list[FeedEntryOut]
      • GET  /import/sources            → list[ImportSourceOut]     (unauthenticated)
      • GET  /export/data/status        → ExportStatusOut
      • GET  /upcoming                  → list[UpcomingItemOut]
    """
    openapi = httpx.get(f"{live_backend}/openapi.json", timeout=10).json()

    # --- unauthenticated probe: registration-status ---
    r = httpx.get(f"{live_backend}/auth/registration-status", timeout=10)
    assert r.status_code == 200, f"registration-status: {r.text}"
    _assert_valid(openapi, "/auth/registration-status", "GET", 200, r.json())

    # --- register a fresh account ---
    username = f"ctest_{uuid.uuid4().hex[:10]}"
    r = httpx.post(
        f"{live_backend}/auth/register",
        json={"username": username, "email": f"{username}@example.com", "password": TEST_PASSWORD},
        timeout=10,
    )
    assert r.status_code == 201, f"register: {r.text}"
    _assert_valid(openapi, "/auth/register", "POST", 201, r.json())

    # --- confirm email via itest shortcut (no real mail server needed) ---
    httpx.post(f"{live_backend}/_itest/confirm_email/{username}", timeout=5).raise_for_status()

    # --- login ---
    r = httpx.post(
        f"{live_backend}/auth/login",
        data={"username": username, "password": TEST_PASSWORD},  # OAuth2 form
        timeout=10,
    )
    assert r.status_code == 200, f"login: {r.text}"
    _assert_valid(openapi, "/auth/login", "POST", 200, r.json())
    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # --- /auth/me ---
    r = httpx.get(f"{live_backend}/auth/me", headers=headers, timeout=10)
    assert r.status_code == 200, f"me: {r.text}"
    _assert_valid(openapi, "/auth/me", "GET", 200, r.json())

    # --- POST /media (create) ---
    r = httpx.post(
        f"{live_backend}/media",
        json={"media_type": "film", "title": "Contract Schema Test Film", "status": "want_to_watch"},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 201, f"create media: {r.text}"
    _assert_valid(openapi, "/media", "POST", 201, r.json())
    item_id = r.json()["id"]

    # --- GET /media (list) ---
    r = httpx.get(f"{live_backend}/media", headers=headers, timeout=10)
    assert r.status_code == 200, f"list media: {r.text}"
    _assert_valid(openapi, "/media", "GET", 200, r.json())

    # --- GET /media/{item_id} ---
    r = httpx.get(f"{live_backend}/media/{item_id}", headers=headers, timeout=10)
    assert r.status_code == 200, f"get media: {r.text}"
    _assert_valid(openapi, "/media/{item_id}", "GET", 200, r.json())

    # --- POST /comments (create) ---
    r = httpx.post(
        f"{live_backend}/comments",
        json={
            "media_type": "film",
            "tmdb_id": None,
            "title": "Contract Schema Test Film",
            "text": "Contract test comment.",
        },
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 201, f"create comment: {r.text}"
    _assert_valid(openapi, "/comments", "POST", 201, r.json())

    # --- GET /comments (list) ---
    r = httpx.get(
        f"{live_backend}/comments",
        params={"media_type": "film", "title": "Contract Schema Test Film"},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"list comments: {r.text}"
    _assert_valid(openapi, "/comments", "GET", 200, r.json())

    # --- GET /notifications (empty list is a valid list[NotificationOut]) ---
    r = httpx.get(f"{live_backend}/notifications", headers=headers, timeout=10)
    assert r.status_code == 200, f"list notifications: {r.text}"
    _assert_valid(openapi, "/notifications", "GET", 200, r.json())

    # --- GET /notifications/unread_count ---
    r = httpx.get(f"{live_backend}/notifications/unread_count", headers=headers, timeout=10)
    assert r.status_code == 200, f"unread_count: {r.text}"
    _assert_valid(openapi, "/notifications/unread_count", "GET", 200, r.json())

    # --- POST /lists (create) ---
    r = httpx.post(f"{live_backend}/lists", json={"name": "Contract Test List"}, headers=headers, timeout=10)
    assert r.status_code == 201, f"create list: {r.text}"
    _assert_valid(openapi, "/lists", "POST", 201, r.json())
    list_id = r.json()["id"]

    # --- GET /lists (list) ---
    r = httpx.get(f"{live_backend}/lists", headers=headers, timeout=10)
    assert r.status_code == 200, f"list lists: {r.text}"
    _assert_valid(openapi, "/lists", "GET", 200, r.json())

    # --- GET /lists/{list_id} ---
    r = httpx.get(f"{live_backend}/lists/{list_id}", headers=headers, timeout=10)
    assert r.status_code == 200, f"get list: {r.text}"
    _assert_valid(openapi, "/lists/{list_id}", "GET", 200, r.json())

    # --- GET /users/search (empty result is a valid list[PublicUserOut]) ---
    r = httpx.get(f"{live_backend}/users/search", params={"q": "__no_such_user__"}, headers=headers, timeout=10)
    assert r.status_code == 200, f"search users: {r.text}"
    _assert_valid(openapi, "/users/search", "GET", 200, r.json())

    # --- GET /feed (empty list is a valid list[FeedEntryOut]) ---
    r = httpx.get(f"{live_backend}/feed", headers=headers, timeout=10)
    assert r.status_code == 200, f"feed: {r.text}"
    _assert_valid(openapi, "/feed", "GET", 200, r.json())

    # --- GET /import/sources (public — no auth needed) ---
    r = httpx.get(f"{live_backend}/import/sources", timeout=10)
    assert r.status_code == 200, f"import/sources: {r.text}"
    _assert_valid(openapi, "/import/sources", "GET", 200, r.json())

    # --- GET /export/data/status (fresh user → never_requested) ---
    r = httpx.get(f"{live_backend}/export/data/status", headers=headers, timeout=10)
    assert r.status_code == 200, f"export/data/status: {r.text}"
    _assert_valid(openapi, "/export/data/status", "GET", 200, r.json())

    # --- GET /upcoming (fresh user → empty list, still validates list[UpcomingItemOut]) ---
    r = httpx.get(f"{live_backend}/upcoming", headers=headers, timeout=10)
    assert r.status_code == 200, f"upcoming: {r.text}"
    _assert_valid(openapi, "/upcoming", "GET", 200, r.json())
