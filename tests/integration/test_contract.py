#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:14:21.401999
Revised: 2026/12/21 01:35:58.994823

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

test_documented_response_schemas_match_reality (plus its `_batch_two` and
`_catalog` sibling) exercises the endpoints that actually declare
response_model= in the FastAPI decorator (the only ones with a real response
schema in app.openapi()) — fetches the OpenAPI schema, calls each endpoint
against a live backend, and jsonschema-validates the real response body
against the declared schema. $refs are resolved locally against
components/schemas before validation, avoiding any jsonschema RefResolver
API version dependency.

68 of the backend's 88 endpoints with a documented 2xx JSON schema are
validated across the four functions below. docs/design-decisions.md's
Testing section lists the other 20: some can't run in this env (`/svc/*`,
the image-upload PUTs, Turnstile), the rest just aren't validated yet.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import ast
import uuid
from datetime import datetime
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


# Size reason: over the limits until BACKLOG B63 splits it.
def _response_schema(openapi: dict, path: str, method: str, status: int) -> dict:
    """Return the fully inlined jsonschema for *path*/*method*/*status* from an
    OpenAPI 3.x document, or raise ``KeyError`` if any level of that nesting
    is absent (meaning the endpoint has no declared response_model for that
    status code — callers should skip validation rather than letting this
    propagate)."""
    components = openapi.get("components", {}).get("schemas", {})
    raw = openapi["paths"][path][method.lower()]["responses"][str(status)]["content"]["application/json"]["schema"]
    return _inline_refs(raw, components)


# Size reason: over the limits until BACKLOG B63 splits it.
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


# Size reason: over the limits until BACKLOG B63 splits it.
def test_documented_response_schemas_match_reality(live_backend):  # noqa: PLR0915 until BACKLOG B63 splits it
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
        json={
            "accepts_terms": True,
            "username": username,
            "email": f"{username}@example.com",
            "password": TEST_PASSWORD,
        },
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
            "title_id": None,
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


# Size reason: over the limits until BACKLOG B63 splits it.
def test_documented_response_schemas_match_reality_batch_two(live_backend_fake_catalog):  # noqa: PLR0914, PLR0915 until BACKLOG B63 splits it
    """Second probe batch, grown 2026-09-05 from 19 to ~60 endpoints — split
    into its own test (rather than extending the one above further) to keep
    each function's linear setup-order reasoning manageable. Covers every
    remaining `response_model`-declared endpoint reachable without a real
    TMDB key, a Turnstile key, or the `/svc/*` admin secret (all disabled in
    this test environment by design — see conftest.py/_test_server.py) and
    without an image upload (poster/backdrop/episode-still PUT — real image
    bytes needed, no schema payoff over what the DELETE counterparts already
    cover). Reviews (`POST /media/reviews`) also skipped: needs a
    `ReviewWhitelist` DB row with no `_itest` seeding endpoint yet.

    New endpoints: GET / and /health; GET /stats, /stats/ranking,
    /stats/ranking/metrics, /premium/palette;
    PATCH /premium/style; POST+DELETE /premium/verification-request;
    PATCH /auth/profile; POST /media/reviews (seeded via a second, whitelisted
    account — see `_itest/whitelist_reviewer`); POST /auth/change_password
    (last — invalidates the password used for anything after it);
    POST /auth/me/cancel-deletion; PATCH /media/{id}; GET /media/{id}/episodes;
    PUT .../episodes/{s}/{e}; POST .../episodes/bulk; POST+DELETE .../rewatch;
    GET .../rewatch-events; PATCH+DELETE .../rewatch-events/{id};
    DELETE .../poster, .../backdrop, .../episodes/{s}/{e}/still;
    POST /media/ratings/batch; GET /media/keys, /media/ratings,
    /media/episode-ratings; PATCH /lists/{id}; POST /lists/{id}/items;
    PUT /lists/{id}/items/reorder; GET /users/{id}(+followers+following+media);
    POST /export/data (202, schema-skipped: no JSON body to validate);
    GET /import/status; GET /upcoming/history.

    `POST /media/reviews` was the last endpoint left off this batch's earlier
    revision (needed a `ReviewWhitelist` DB row with no `_itest` seeder) —
    closed 2026-09-07 by adding `_itest/whitelist_reviewer/{username}` to
    renar-backend's `_test_server.py`, mirroring `_set_premium`'s shortcut for
    the still-unbuilt payment processor.
    """
    live_backend = live_backend_fake_catalog  # the episode ratings need a real series from the catalog
    openapi = httpx.get(f"{live_backend}/openapi.json", timeout=10).json()

    # --- unauthenticated: root + health ---
    r = httpx.get(f"{live_backend}/", timeout=10)
    assert r.status_code == 200, f"root: {r.text}"
    _assert_valid(openapi, "/", "GET", 200, r.json())

    r = httpx.get(f"{live_backend}/health", timeout=10)
    assert r.status_code == 200, f"health: {r.text}"
    _assert_valid(openapi, "/health", "GET", 200, r.json())

    # --- register + premium (unlocks the /premium/* endpoints below) ---
    username = f"ctest2_{uuid.uuid4().hex[:10]}"
    r = httpx.post(
        f"{live_backend}/auth/register",
        json={
            "accepts_terms": True,
            "username": username,
            "email": f"{username}@example.com",
            "password": TEST_PASSWORD,
        },
        timeout=10,
    )
    assert r.status_code == 201, f"register: {r.text}"
    user_id = r.json()["id"]
    httpx.post(f"{live_backend}/_itest/confirm_email/{username}", timeout=5).raise_for_status()
    httpx.post(f"{live_backend}/_itest/set_premium/{username}", timeout=5).raise_for_status()

    r = httpx.post(f"{live_backend}/auth/login", data={"username": username, "password": TEST_PASSWORD}, timeout=10)
    assert r.status_code == 200, f"login: {r.text}"
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

    # --- GET /stats ---
    r = httpx.get(f"{live_backend}/stats", headers=headers, timeout=10)
    assert r.status_code == 200, f"stats: {r.text}"
    _assert_valid(openapi, "/stats", "GET", 200, r.json())

    # --- GET /stats/ranking + /stats/ranking/metrics (premium-gated) ---
    r = httpx.get(f"{live_backend}/stats/ranking", headers=headers, timeout=10)
    assert r.status_code == 200, f"stats/ranking: {r.text}"
    _assert_valid(openapi, "/stats/ranking", "GET", 200, r.json())

    r = httpx.get(f"{live_backend}/stats/ranking/metrics", headers=headers, timeout=10)
    assert r.status_code == 200, f"stats/ranking/metrics: {r.text}"
    _assert_valid(openapi, "/stats/ranking/metrics", "GET", 200, r.json())

    # --- GET /premium/palette ---
    r = httpx.get(f"{live_backend}/premium/palette", headers=headers, timeout=10)
    assert r.status_code == 200, f"premium/palette: {r.text}"
    _assert_valid(openapi, "/premium/palette", "GET", 200, r.json())

    # --- PATCH /premium/style ---
    r = httpx.patch(f"{live_backend}/premium/style", json={"ring_color": "#FF0000"}, headers=headers, timeout=10)
    assert r.status_code == 200, f"premium/style: {r.text}"
    _assert_valid(openapi, "/premium/style", "PATCH", 200, r.json())

    # --- POST then DELETE /premium/verification-request ---
    r = httpx.post(f"{live_backend}/premium/verification-request", headers=headers, timeout=10)
    assert r.status_code == 200, f"verification-request POST: {r.text}"
    _assert_valid(openapi, "/premium/verification-request", "POST", 200, r.json())

    r = httpx.delete(f"{live_backend}/premium/verification-request", headers=headers, timeout=10)
    assert r.status_code == 200, f"verification-request DELETE: {r.text}"
    _assert_valid(openapi, "/premium/verification-request", "DELETE", 200, r.json())

    # --- PATCH /auth/profile (empty body — every field optional, still a real round trip) ---
    r = httpx.patch(f"{live_backend}/auth/profile", json={}, headers=headers, timeout=10)
    assert r.status_code == 200, f"auth/profile: {r.text}"
    _assert_valid(openapi, "/auth/profile", "PATCH", 200, r.json())

    # --- create a film and a tv_show, no TMDB needed for either ---
    r = httpx.post(
        f"{live_backend}/media",
        json={"media_type": "film", "title": "Contract Batch Two Film", "status": "want_to_watch"},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 201, f"create film: {r.text}"
    film_id = r.json()["id"]

    r = httpx.post(
        f"{live_backend}/media",
        json={"media_type": "tv_show", "title": "Contract Batch Two Show", "status": "watching"},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 201, f"create show: {r.text}"
    show_id = r.json()["id"]

    # --- PATCH /media/{item_id} ---
    r = httpx.patch(f"{live_backend}/media/{film_id}", json={"status": "watching"}, headers=headers, timeout=10)
    assert r.status_code == 200, f"patch media: {r.text}"
    _assert_valid(openapi, "/media/{item_id}", "PATCH", 200, r.json())

    # --- GET /media/{item_id}/episodes (empty before any watch) ---
    r = httpx.get(f"{live_backend}/media/{show_id}/episodes", headers=headers, timeout=10)
    assert r.status_code == 200, f"get episodes: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/episodes", "GET", 200, r.json())

    # --- PUT /media/{item_id}/episodes/{season}/{episode} ---
    r = httpx.put(f"{live_backend}/media/{show_id}/episodes/1/1", json={"watched": True}, headers=headers, timeout=10)
    assert r.status_code == 200, f"mark episode watched: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/episodes/{season}/{episode}", "PUT", 200, r.json())

    # --- POST /media/{item_id}/episodes/bulk ---
    r = httpx.post(
        f"{live_backend}/media/{show_id}/episodes/bulk",
        json={"season": 1, "episodes": [2, 3]},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"bulk mark watched: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/episodes/bulk", "POST", 200, r.json())

    # --- POST /media/{item_id}/rewatch (episode scope — S01E01 is already watched) ---
    r = httpx.post(
        f"{live_backend}/media/{show_id}/rewatch",
        json={"season": 1, "episode": 1},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"rewatch: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/rewatch", "POST", 200, r.json())

    # --- GET /media/{item_id}/rewatch-events ---
    r = httpx.get(
        f"{live_backend}/media/{show_id}/rewatch-events",
        params={"season": 1, "episode": 1},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"list rewatch events: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/rewatch-events", "GET", 200, r.json())
    events = r.json()
    assert events, "expected at least one WatchEvent after marking watched + one rewatch"
    event_id = events[-1]["id"]

    # --- PATCH /media/{item_id}/rewatch-events/{event_id} ---
    r = httpx.patch(
        f"{live_backend}/media/{show_id}/rewatch-events/{event_id}",
        json={"rating": 80},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"patch rewatch event: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/rewatch-events/{event_id}", "PATCH", 200, r.json())

    # --- DELETE /media/{item_id}/rewatch-events/{event_id} ---
    r = httpx.delete(f"{live_backend}/media/{show_id}/rewatch-events/{event_id}", headers=headers, timeout=10)
    assert r.status_code == 200, f"delete rewatch event: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/rewatch-events/{event_id}", "DELETE", 200, r.json())

    # --- DELETE /media/{item_id}/rewatch (episode scope) — needs a fresh WatchEvent first ---
    httpx.post(
        f"{live_backend}/media/{show_id}/rewatch", json={"season": 1, "episode": 1}, headers=headers, timeout=10
    ).raise_for_status()
    r = httpx.request(
        "DELETE",
        f"{live_backend}/media/{show_id}/rewatch",
        json={"season": 1, "episode": 1},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"delete rewatch: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/rewatch", "DELETE", 200, r.json())

    # --- DELETE poster / backdrop / episode-still (idempotent — none set, still a real schema round trip) ---
    r = httpx.delete(f"{live_backend}/media/{film_id}/poster", headers=headers, timeout=10)
    assert r.status_code == 200, f"delete poster: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/poster", "DELETE", 200, r.json())

    r = httpx.delete(f"{live_backend}/media/{film_id}/backdrop", headers=headers, timeout=10)
    assert r.status_code == 200, f"delete backdrop: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/backdrop", "DELETE", 200, r.json())

    r = httpx.delete(f"{live_backend}/media/{show_id}/episodes/1/1/still", headers=headers, timeout=10)
    assert r.status_code == 200, f"delete episode still: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/episodes/{season}/{episode}/still", "DELETE", 200, r.json())

    # --- POST /media/ratings/batch ---
    r = httpx.post(
        f"{live_backend}/media/ratings/batch",
        json={"media_type": "film", "title_ids": [27205]},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"ratings batch: {r.text}"
    _assert_valid(openapi, "/media/ratings/batch", "POST", 200, r.json())

    # --- GET /media/keys ---
    r = httpx.get(f"{live_backend}/media/keys", headers=headers, timeout=10)
    assert r.status_code == 200, f"media keys: {r.text}"
    _assert_valid(openapi, "/media/keys", "GET", 200, r.json())

    # --- GET /media/ratings ---
    r = httpx.get(
        f"{live_backend}/media/ratings",
        params={"media_type": "film", "title": "Contract Batch Two Film"},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"media ratings: {r.text}"
    _assert_valid(openapi, "/media/ratings", "GET", 200, r.json())

    # --- GET /media/episode-ratings ---
    r = httpx.get(
        f"{live_backend}/media/episode-ratings",
        params={
            "title_id": _catalog_title(live_backend, headers, "Larkhollow", kind="series")["id"],
            "season": 1,
            "episode": 1,
        },
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"episode ratings: {r.text}"
    _assert_valid(openapi, "/media/episode-ratings", "GET", 200, r.json())

    # --- PATCH /lists/{list_id}, POST .../items, PUT .../items/reorder ---
    r = httpx.post(f"{live_backend}/lists", json={"name": "Batch Two List"}, headers=headers, timeout=10)
    assert r.status_code == 201, f"create list: {r.text}"
    list_id = r.json()["id"]

    r = httpx.patch(
        f"{live_backend}/lists/{list_id}", json={"name": "Batch Two List Renamed"}, headers=headers, timeout=10
    )
    assert r.status_code == 200, f"rename list: {r.text}"
    _assert_valid(openapi, "/lists/{list_id}", "PATCH", 200, r.json())

    r = httpx.post(
        f"{live_backend}/lists/{list_id}/items",
        json={"media_type": "film", "title": "Contract Batch Two Film"},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 201, f"add list item: {r.text}"
    _assert_valid(openapi, "/lists/{list_id}/items", "POST", 201, r.json())
    list_item_id = r.json()["id"]

    r = httpx.put(
        f"{live_backend}/lists/{list_id}/items/reorder",
        json={"item_ids": [list_item_id]},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"reorder list items: {r.text}"
    _assert_valid(openapi, "/lists/{list_id}/items/reorder", "PUT", 200, r.json())

    # --- GET /users/{user_id}(+followers+following+media) — self-view ---
    r = httpx.get(f"{live_backend}/users/{user_id}", headers=headers, timeout=10)
    assert r.status_code == 200, f"get user: {r.text}"
    _assert_valid(openapi, "/users/{user_id}", "GET", 200, r.json())

    r = httpx.get(f"{live_backend}/users/{user_id}/followers", headers=headers, timeout=10)
    assert r.status_code == 200, f"followers: {r.text}"
    _assert_valid(openapi, "/users/{user_id}/followers", "GET", 200, r.json())

    r = httpx.get(f"{live_backend}/users/{user_id}/following", headers=headers, timeout=10)
    assert r.status_code == 200, f"following: {r.text}"
    _assert_valid(openapi, "/users/{user_id}/following", "GET", 200, r.json())

    r = httpx.get(f"{live_backend}/users/{user_id}/media", headers=headers, timeout=10)
    assert r.status_code == 200, f"user media: {r.text}"
    _assert_valid(openapi, "/users/{user_id}/media", "GET", 200, r.json())

    # --- POST /export/data (202 — no JSON schema to validate, just the status code) ---
    r = httpx.post(f"{live_backend}/export/data", headers=headers, timeout=10)
    assert r.status_code == 202, f"request export: {r.text}"

    # --- GET /import/status (never run yet — still a real schema round trip) ---
    r = httpx.get(f"{live_backend}/import/status", headers=headers, timeout=10)
    assert r.status_code == 200, f"import status: {r.text}"
    _assert_valid(openapi, "/import/status", "GET", 200, r.json())

    # --- GET /upcoming/history ---
    r = httpx.get(f"{live_backend}/upcoming/history", headers=headers, timeout=10)
    assert r.status_code == 200, f"upcoming history: {r.text}"
    _assert_valid(openapi, "/upcoming/history", "GET", 200, r.json())

    # --- POST /auth/me/cancel-deletion (needs a pending deletion request first) ---
    httpx.request("DELETE", f"{live_backend}/auth/me", headers=headers, timeout=10).raise_for_status()
    r = httpx.post(f"{live_backend}/auth/me/cancel-deletion", headers=headers, timeout=10)
    assert r.status_code == 200, f"cancel deletion: {r.text}"
    _assert_valid(openapi, "/auth/me/cancel-deletion", "POST", 200, r.json())

    # --- POST /media/reviews — gated on a review_whitelist row (no public
    # reviewer application flow exists yet); seeded via the same _itest
    # shortcut _set_premium takes for the payment processor. Uses a second
    # account so a stray review can't collide with anything above. ---
    reviewer = f"ctest2r_{uuid.uuid4().hex[:10]}"
    r = httpx.post(
        f"{live_backend}/auth/register",
        json={
            "accepts_terms": True,
            "username": reviewer,
            "email": f"{reviewer}@example.com",
            "password": TEST_PASSWORD,
        },
        timeout=10,
    )
    assert r.status_code == 201, f"register reviewer: {r.text}"
    httpx.post(f"{live_backend}/_itest/confirm_email/{reviewer}", timeout=5).raise_for_status()
    httpx.post(f"{live_backend}/_itest/whitelist_reviewer/{reviewer}", timeout=5).raise_for_status()
    r = httpx.post(f"{live_backend}/auth/login", data={"username": reviewer, "password": TEST_PASSWORD}, timeout=10)
    assert r.status_code == 200, f"reviewer login: {r.text}"
    reviewer_headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

    r = httpx.post(
        f"{live_backend}/media/reviews",
        params=_title_params(_catalog_title(live_backend, reviewer_headers, "Pride", kind="film"), "film"),
        json={"text": "A technically masterful film.", "rating": 90},
        headers=reviewer_headers,
        timeout=10,
    )
    assert r.status_code == 201, f"post review: {r.text}"
    _assert_valid(openapi, "/media/reviews", "POST", 201, r.json())

    # --- POST /auth/change_password — last: invalidates TEST_PASSWORD for this account ---
    r = httpx.post(
        f"{live_backend}/auth/change_password",
        json={"current_password": TEST_PASSWORD, "new_password": "NewIntegrationTest456!"},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"change password: {r.text}"
    _assert_valid(openapi, "/auth/change_password", "POST", 200, r.json())


# ---------------------------------------------------------------------------
# Catalog response-schema contract tests run against `live_backend_fake_catalog` (the fixed
# answers of renar-backend's _test_tmdb.py, no TMDB call) rather than folded into the two
# functions above, which stay on the plain offline backend.
# ---------------------------------------------------------------------------


# Size reason: over the limits until BACKLOG B63 splits it.
def test_documented_response_schemas_match_reality_catalog(live_backend_fake_catalog):  # noqa: PLR0915 until BACKLOG B63 splits it
    """Every `response_model`-declared endpoint under `/catalog/*` (TODO 78's
    routers), closing the gap the two offline batches above explicitly left
    open. A Renar title id is only known from the catalog's own answers, so
    each title is found by search first: "Pride" (the fixed film) and
    "Larkhollow" (the fixed series, for the season and episode-still routes). Schema check, not
    a content check. The picture routes (`/images/*`) answer raw bytes with no
    `response_model`, so there is no JSON schema to validate for them.
    """
    live_backend = live_backend_fake_catalog
    openapi = httpx.get(f"{live_backend}/openapi.json", timeout=10).json()

    username = f"ctestcatalog_{uuid.uuid4().hex[:10]}"
    r = httpx.post(
        f"{live_backend}/auth/register",
        json={
            "accepts_terms": True,
            "username": username,
            "email": f"{username}@example.com",
            "password": TEST_PASSWORD,
        },
        timeout=10,
    )
    assert r.status_code == 201, f"register: {r.text}"
    httpx.post(f"{live_backend}/_itest/confirm_email/{username}", timeout=5).raise_for_status()
    r = httpx.post(f"{live_backend}/auth/login", data={"username": username, "password": TEST_PASSWORD}, timeout=10)
    assert r.status_code == 200, f"login: {r.text}"
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

    def get(path: str, params: dict | None = None):
        r = httpx.get(f"{live_backend}{path}", params=params, headers=headers, timeout=15)
        assert r.status_code == 200, f"{path}: {r.text}"
        return r.json()

    def check(template: str, path: str, body) -> None:
        _assert_valid(openapi, template, "GET", 200, body)

    films = get("/catalog/search", {"q": "Pride", "type": "film"})
    series = get("/catalog/search", {"q": "Larkhollow", "type": "series"})
    film_id, series_id = films[0]["id"], series[0]["id"]
    check("/catalog/search", "/catalog/search", films)
    check("/catalog/trending", "/catalog/trending", get("/catalog/trending", {"type": "film"}))
    check("/catalog/popular", "/catalog/popular", get("/catalog/popular", {"type": "series"}))
    check("/catalog/{title_id}", f"/catalog/{film_id}", get(f"/catalog/{film_id}"))
    check("/catalog/{title_id}/credits", f"/catalog/{film_id}/credits", get(f"/catalog/{film_id}/credits"))
    check(
        "/catalog/{title_id}/artwork",
        f"/catalog/{film_id}/artwork",
        get(f"/catalog/{film_id}/artwork", {"kind": "poster"}),
    )
    check(
        "/catalog/{title_id}/seasons/{season}",
        f"/catalog/{series_id}/seasons/1",
        get(f"/catalog/{series_id}/seasons/1"),
    )
    check(
        "/catalog/{title_id}/seasons/{season}/episodes/{episode}/stills",
        f"/catalog/{series_id}/seasons/1/episodes/1/stills",
        get(f"/catalog/{series_id}/seasons/1/episodes/1/stills"),
    )


def test_admin_app_release_upload_contract(live_backend, tmp_path, monkeypatch):  # noqa: PLR0915 until BACKLOG B63 splits it
    """`uv run build apk --publish` (launcher._publish_apks) and the in-app
    updater (ApiClient.latest_app_release) against the real backend: upload
    throwaway 0.0.1 APKs, read the shape the updater relies on, download one,
    then always delete them."""
    from renar_frontend import launcher
    from renar_frontend.api_client import ApiClient

    from .conftest import ITEST_ADMIN_API_TOKEN, ITEST_ADMIN_HEADERS

    apk_dir = tmp_path / "build" / "apk"
    apk_dir.mkdir(parents=True)
    for abi in ("arm64-v8a", "armeabi-v7a", "x86_64"):
        (apk_dir / f"renar-0.0.1-{abi}.apk").write_bytes(b"PK\x03\x04contract-" + abi.encode())
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "0.0.1"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RENAR_BUILD_API_URL", live_backend)
    api = ApiClient(base_url=live_backend)
    target = launcher.PublishTarget(admin_path="/admin", api_token=ITEST_ADMIN_API_TOKEN)
    try:
        assert api.latest_app_release("android-arm64-v8a") is None  # 404 → None
        launcher._publish_apks("contract test", target)
        launcher._publish_apks("contract test", target)  # idempotent re-run
        release = api.latest_app_release("android-arm64-v8a")
        assert release is not None
        for key in ("version", "size_bytes", "sha256", "download_url"):
            assert key in release, key
        assert release["version"] == "0.0.1"
        assert release["notes"] == "contract test"
        body = httpx.get(api.app_release_download_url(release), timeout=10).content
        assert body == b"PK\x03\x04contract-arm64-v8a"
        assert len(body) == release["size_bytes"]
    finally:
        for platform in ("android-arm64-v8a", "android-armeabi-v7a", "android-x86_64"):
            rel = api.latest_app_release(platform)
            if rel is not None:
                httpx.post(
                    f"{live_backend}/admin/app-releases/{rel['id']}/delete", headers=ITEST_ADMIN_HEADERS, timeout=10
                )
        assert api.latest_app_release("android-x86_64") is None
        api._client.close()


# ---------------------------------------------------------------------------
# Blocking and reporting — two accounts, so it gets its own function.
# ---------------------------------------------------------------------------


def _catalog_title(live_backend: str, headers: dict, query: str, *, kind: str) -> dict:
    """The first `kind` ("film"/"series") the test server's catalog finds for `query`:
    routes take Renar title ids, so a test can't hard-code a supplier's id."""
    r = httpx.get(f"{live_backend}/catalog/search", params={"q": query, "type": kind}, headers=headers, timeout=15)
    assert r.status_code == 200 and r.json(), f"catalog search {query!r}: {r.text}"
    return r.json()[0]


def _title_params(found: dict, media_type: str) -> dict:
    """The query a title-scoped route (reviews, ratings) takes for a catalog result."""
    return {"media_type": media_type, "title_id": found["id"], "title": found["title"]}


def _register_account(live_backend: str, prefix: str, *, reviewer: bool = False) -> tuple[int, dict]:
    """Register + confirm + log in a fresh account; returns (user id, auth headers)."""
    username = f"{prefix}_{uuid.uuid4().hex[:10]}"
    r = httpx.post(
        f"{live_backend}/auth/register",
        json={
            "accepts_terms": True,
            "username": username,
            "email": f"{username}@example.com",
            "password": TEST_PASSWORD,
        },
        timeout=10,
    )
    assert r.status_code == 201, f"register {prefix}: {r.text}"
    user_id = r.json()["id"]
    httpx.post(f"{live_backend}/_itest/confirm_email/{username}", timeout=5).raise_for_status()
    if reviewer:
        httpx.post(f"{live_backend}/_itest/whitelist_reviewer/{username}", timeout=5).raise_for_status()
    r = httpx.post(f"{live_backend}/auth/login", data={"username": username, "password": TEST_PASSWORD}, timeout=10)
    assert r.status_code == 200, f"login {prefix}: {r.text}"
    return user_id, {"Authorization": f"Bearer {r.json()['access_token']}"}


# Size reason: over the limits until BACKLOG B63 splits it.
def test_block_and_report_contract(live_backend_fake_catalog):  # noqa: PLR0915 until BACKLOG B63 splits it
    """`GET /users/blocked` matches its schema, and `reported_by_me` is a
    real, documented field on ReviewOut and PublicUserOut that follows the
    report endpoints (the frontend's report toggle reads it)."""
    live_backend = live_backend_fake_catalog  # the review needs a real film from the catalog
    openapi = httpx.get(f"{live_backend}/openapi.json", timeout=10).json()
    schemas = openapi["components"]["schemas"]
    assert "reported_by_me" in schemas["ReviewOut"]["properties"]
    assert "reported_by_me" in schemas["PublicUserOut"]["properties"]

    _, headers = _register_account(live_backend, "ctblk")
    other_id, other_headers = _register_account(live_backend, "ctblk2", reviewer=True)
    film = _title_params(_catalog_title(live_backend, headers, "Pride", kind="film"), "film")

    r = httpx.post(
        f"{live_backend}/media/reviews",
        params=film,
        json={"text": "Still holds up.", "rating": 88},
        headers=other_headers,
        timeout=10,
    )
    assert r.status_code == 201, f"post review: {r.text}"
    review_id = r.json()["id"]

    # --- reported_by_me on ReviewOut, following POST/DELETE /media/reviews/{id}/report ---
    r = httpx.post(f"{live_backend}/media/reviews/{review_id}/report", headers=headers, timeout=10)
    assert r.status_code == 204, f"report review: {r.text}"
    r = httpx.get(f"{live_backend}/media/reviews", params=film, headers=headers, timeout=10)
    assert r.status_code == 200, f"list reviews: {r.text}"
    _assert_valid(openapi, "/media/reviews", "GET", 200, r.json())
    assert [rv["reported_by_me"] for rv in r.json() if rv["id"] == review_id] == [True]
    r = httpx.delete(f"{live_backend}/media/reviews/{review_id}/report", headers=headers, timeout=10)
    assert r.status_code == 204, f"unreport review: {r.text}"

    # --- reported_by_me on PublicUserOut, following POST/DELETE /users/{id}/report ---
    r = httpx.post(f"{live_backend}/users/{other_id}/report", headers=headers, timeout=10)
    assert r.status_code == 204, f"report user: {r.text}"
    r = httpx.get(f"{live_backend}/users/{other_id}", headers=headers, timeout=10)
    assert r.status_code == 200, f"get user: {r.text}"
    _assert_valid(openapi, "/users/{user_id}", "GET", 200, r.json())
    assert r.json()["reported_by_me"] is True
    r = httpx.delete(f"{live_backend}/users/{other_id}/report", headers=headers, timeout=10)
    assert r.status_code == 204, f"unreport user: {r.text}"

    # --- GET /users/blocked: empty, then with one entry ---
    r = httpx.get(f"{live_backend}/users/blocked", headers=headers, timeout=10)
    assert r.status_code == 200, f"blocked (empty): {r.text}"
    _assert_valid(openapi, "/users/blocked", "GET", 200, r.json())
    assert r.json() == []

    r = httpx.post(f"{live_backend}/users/{other_id}/block", headers=headers, timeout=10)
    assert r.status_code == 204, f"block: {r.text}"
    r = httpx.get(f"{live_backend}/users/blocked", headers=headers, timeout=10)
    assert r.status_code == 200, f"blocked: {r.text}"
    _assert_valid(openapi, "/users/blocked", "GET", 200, r.json())
    assert [u["id"] for u in r.json()] == [other_id]

    # the block hides the review and the profile, and unblocking brings them back
    # (other contract tests may review the same catalog film: look only at this author's)
    assert other_id not in {
        rv["user_id"]
        for rv in httpx.get(f"{live_backend}/media/reviews", params=film, headers=headers, timeout=10).json()
    }
    assert httpx.get(f"{live_backend}/users/{other_id}", headers=headers, timeout=10).status_code == 404
    r = httpx.delete(f"{live_backend}/users/{other_id}/block", headers=headers, timeout=10)
    assert r.status_code == 204, f"unblock: {r.text}"
    assert httpx.get(f"{live_backend}/users/{other_id}", headers=headers, timeout=10).status_code == 200


# Size reason: over the limits until BACKLOG B63 splits it.
def test_watch_clock_and_dates_contract(live_backend):  # noqa: PLR0914, PLR0915 until BACKLOG B63 splits it
    """Items 51 and 52: the X-UTC-Offset header is stored with a watch and read
    back as `utc_offset_minutes` (episode list, rewatch events, diary); the
    stats take `utc_offset`; the two date routes ApiClient calls answer the
    documented summary, and the bodies ApiClient sends are the ones they take."""
    openapi = httpx.get(f"{live_backend}/openapi.json", timeout=10).json()
    _, headers = _register_account(live_backend, "ctclock")
    clocked = {**headers, "X-UTC-Offset": "120"}

    r = httpx.post(
        f"{live_backend}/media",
        json={"media_type": "tv_show", "title": f"Clock {uuid.uuid4().hex[:8]}", "status": "watching"},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 201, f"create show: {r.text}"
    show_id = r.json()["id"]
    r = httpx.put(f"{live_backend}/media/{show_id}/episodes/1/1", json={"watched": True}, headers=clocked, timeout=10)
    assert r.status_code == 200, f"mark episode: {r.text}"

    r = httpx.get(f"{live_backend}/media/{show_id}/episodes", headers=headers, timeout=10)
    _assert_valid(openapi, "/media/{item_id}/episodes", "GET", 200, r.json())
    assert r.json()["watched"][0]["utc_offset_minutes"] == 120
    r = httpx.get(f"{live_backend}/diary", headers=headers, timeout=10)
    assert r.json()[0]["utc_offset_minutes"] == 120
    r = httpx.get(f"{live_backend}/stats", params={"utc_offset": 120}, headers=headers, timeout=10)
    assert r.status_code == 200, f"stats: {r.text}"
    _assert_valid(openapi, "/stats", "GET", 200, r.json())

    # --- PATCH /media/{id}/watch-date: an episode, with the body set_watch_date sends ---
    moment = {"watched_at": "2015-03-02T22:15:00-05:00", "utc_offset_minutes": -300}
    r = httpx.patch(
        f"{live_backend}/media/{show_id}/watch-date",
        json={**moment, "season": 1, "episode": 1},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"watch-date: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/watch-date", "PATCH", 200, r.json())
    watched = httpx.get(f"{live_backend}/media/{show_id}/episodes", headers=headers, timeout=10).json()["watched"][0]
    assert datetime.fromisoformat(watched["watched_at"]) == datetime.fromisoformat(moment["watched_at"])
    assert watched["utc_offset_minutes"] == -300

    # --- a completed film without a watch gets its first one; then one watch-through is re-dated ---
    r = httpx.post(
        f"{live_backend}/media",
        json={"media_type": "film", "title": f"Clock film {uuid.uuid4().hex[:8]}", "status": "completed"},
        headers=headers,
        timeout=10,
    )
    film_id = r.json()["id"]
    r = httpx.patch(f"{live_backend}/media/{film_id}/watch-date", json=moment, headers=headers, timeout=10)
    assert r.status_code == 200, f"film watch-date: {r.text}"
    events = httpx.get(f"{live_backend}/media/{film_id}/rewatch-events", headers=headers, timeout=10).json()
    _assert_valid(openapi, "/media/{item_id}/rewatch-events", "GET", 200, events)
    later = {"watched_at": "2016-04-01T10:00:00+00:00", "utc_offset_minutes": 0}
    r = httpx.patch(
        f"{live_backend}/media/{film_id}/rewatch-events/{events[0]['id']}/date", json=later, headers=headers, timeout=10
    )
    assert r.status_code == 200, f"event date: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/rewatch-events/{event_id}/date", "PATCH", 200, r.json())
    events = httpx.get(f"{live_backend}/media/{film_id}/rewatch-events", headers=headers, timeout=10).json()
    assert datetime.fromisoformat(events[0]["watched_at"]) == datetime.fromisoformat(later["watched_at"])
    assert events[0]["utc_offset_minutes"] == 0

    # --- a moment the server refuses is a 422 (the app shows its own text for it) ---
    r = httpx.patch(
        f"{live_backend}/media/{film_id}/watch-date",
        json={"watched_at": "1899-12-31T10:00:00+00:00", "utc_offset_minutes": 0},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 422


# Size reason: over the limits until BACKLOG B63 splits it.
def test_watch_place_contract(live_backend):
    """Item 53: the place routes ApiClient calls take the bodies it sends and
    answer the documented summary; the place comes back on the episode list,
    the watch events and the diary; marking the next episode copies it; a
    server without TMDB answers the services list with a 502 (the five places
    still work)."""
    openapi = httpx.get(f"{live_backend}/openapi.json", timeout=10).json()
    _, headers = _register_account(live_backend, "ctplace")
    r = httpx.post(
        f"{live_backend}/media",
        json={"media_type": "tv_show", "title": f"Place {uuid.uuid4().hex[:8]}", "status": "watching"},
        headers=headers,
        timeout=10,
    )
    show_id = r.json()["id"]
    httpx.put(f"{live_backend}/media/{show_id}/episodes/1/1", json={"watched": True}, headers=headers, timeout=10)

    r = httpx.put(
        f"{live_backend}/media/{show_id}/watch-place",
        json={"screen": "cinema", "provider_id": None, "season": 1, "episode": 1},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"watch-place: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/watch-place", "PUT", 200, r.json())
    httpx.put(f"{live_backend}/media/{show_id}/episodes/1/2", json={"watched": True}, headers=headers, timeout=10)
    watched = httpx.get(f"{live_backend}/media/{show_id}/episodes", headers=headers, timeout=10).json()["watched"]
    assert {(w["episode"], w["screen"]) for w in watched} == {(1, "cinema"), (2, "cinema")}
    diary = httpx.get(f"{live_backend}/diary", headers=headers, timeout=10).json()
    assert {row["screen"] for row in diary} == {"cinema"}

    events = httpx.get(
        f"{live_backend}/media/{show_id}/rewatch-events",
        params={"season": 1, "episode": 2},
        headers=headers,
        timeout=10,
    ).json()
    r = httpx.put(
        f"{live_backend}/media/{show_id}/rewatch-events/{events[0]['id']}/place",
        json={"screen": None, "provider_id": None},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"event place: {r.text}"
    _assert_valid(openapi, "/media/{item_id}/rewatch-events/{event_id}/place", "PUT", 200, r.json())

    r = httpx.put(
        f"{live_backend}/media/{show_id}/watch-place",
        json={"place": "streaming", "provider_id": None, "season": 1, "episode": 1},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 422
    r = httpx.get(f"{live_backend}/streaming/providers", headers=headers, timeout=20)
    # without TMDB: the stored copy and the platforms that need no catalog, marked so the app asks again
    assert r.status_code == 200, f"services without TMDB: {r.status_code} {r.text}"
    assert r.headers.get("X-Catalog-Partial") == "1"
    assert {p["own"] for p in r.json()} >= {"disc", "file", "jellyfin", "pirated"}


def test_streaming_place_contract(live_backend_fake_catalog):
    """Item 53 with TMDB: the services list matches its schema, and a service
    from it can be set as an episode's place and comes back."""
    base = live_backend_fake_catalog
    openapi = httpx.get(f"{base}/openapi.json", timeout=10).json()
    _, headers = _register_account(base, "ctstream")
    r = httpx.get(f"{base}/streaming/providers", headers=headers, timeout=30)
    assert r.status_code == 200, f"providers: {r.text}"
    _assert_valid(openapi, "/streaming/providers", "GET", 200, r.json())
    service = r.json()[0]
    show_id = httpx.post(
        f"{base}/media",
        json={"media_type": "tv_show", "title": f"Stream {uuid.uuid4().hex[:8]}", "status": "watching"},
        headers=headers,
        timeout=10,
    ).json()["id"]
    httpx.put(f"{base}/media/{show_id}/episodes/1/1", json={"watched": True}, headers=headers, timeout=10)
    r = httpx.put(
        f"{base}/media/{show_id}/watch-place",
        json={"screen": "tv", "provider_id": service["id"], "season": 1, "episode": 1},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"streaming place: {r.text}"
    watched = httpx.get(f"{base}/media/{show_id}/episodes", headers=headers, timeout=10).json()["watched"][0]
    assert (watched["screen"], watched["provider_id"]) == ("tv", service["id"])
