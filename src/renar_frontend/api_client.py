#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.117216
Revised: 2026/11/25 15:03:09.182017

HTTP client for the Renar backend API.
"""

import logging
import sys
import threading
import time
import tomllib
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import date
from functools import cache
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version
from pathlib import Path

import httpx

_log = logging.getLogger(__name__)

DEFAULT_BASE_URL = "http://127.0.0.1:8000"

# Shared by every screen's load(): independent calls go out together, so a
# screen waits one round trip instead of one per call. Sized to match the
# client's connection pool (max_connections below).
_fetch_pool = ThreadPoolExecutor(max_workers=10, thread_name_prefix="api-fetch")


def submit_all(*calls: Callable[[], object]) -> list[Future]:
    """Start independent API calls at once; `.result()` on each future gives
    that call's value or re-raises its exception, so callers keep their
    existing per-call error handling."""
    return [_fetch_pool.submit(call) for call in calls]


@cache  # dist-metadata lookup scans site-packages — do it once, not per render
def frontend_version() -> str:
    """Installed package version; falls back to pyproject.toml when running
    from a source checkout, then to the `_version.py` stamp that
    `launcher.build()` writes into the app dir — packaged builds (APK etc.)
    ship neither dist metadata nor pyproject.toml, only the app dir contents.
    """
    try:
        return _pkg_version("renar-frontend")
    except PackageNotFoundError:
        _log.debug("no dist metadata for renar-frontend: trying pyproject.toml")
    pyproject = Path(__file__).resolve().parents[2] / "pyproject.toml"
    try:
        with pyproject.open("rb") as f:
            return tomllib.load(f)["project"]["version"]
    except OSError, KeyError:
        _log.debug("no version in %s: trying the _version.py stamp", pyproject)
    try:
        from _version import version

        return version
    except ImportError:
        _log.warning("frontend version unknown: no dist metadata, pyproject.toml or _version.py stamp")
        return "unknown"


def build_channel() -> str:
    """Distribution channel `launcher.build()` stamped into `_build_channel.py`
    (`apk`, `aab`, `web`, ...); `"source"` for a checkout that was never built.
    Decides whether the app may update itself: only sideloaded `apk` builds do.
    """
    try:
        from _build_channel import channel

        return channel
    except ImportError:
        _log.debug("no _build_channel.py stamp: running from source")
        return "source"


@cache  # dist-metadata lookup scans site-packages — do it once, not per render
def configured_base_url() -> str:
    """Backend URL to use when nothing else overrides it: the
    `RENAR_BUILD_API_URL` value `launcher.build()` freezes into
    `_api_url.py` at build time, falling back to DEFAULT_BASE_URL for
    source checkouts that were never built (`uv run app`/`uv run web`).
    """
    try:
        from _api_url import api_url

        return api_url
    except ImportError:
        _log.debug("no _api_url.py stamp: using %s", DEFAULT_BASE_URL)
        return DEFAULT_BASE_URL


_TMDB_PREFIX = "https://image.tmdb.org/t/p/"


def _tmdb_resize(url: str, size: str | None) -> str:
    """Rewrite the size segment of a TMDB image URL (no-op for other URLs).

    List rows show 44x66 thumbnails — requesting w92 (~4 KB) instead of the
    stored w342 (~40 KB) cuts first-load traffic by an order of magnitude.

    POSTER URLs only: TMDB size buckets differ per image kind (posters have
    w92/w154/w342/w780; profile photos only w45/w185/h632; stills w300).
    Passing a poster size for a profile/still URL builds a bucket that does
    not exist upstream and 404s — leave `size` unset for those.
    """
    if not size or not url.startswith(_TMDB_PREFIX):
        return url
    rest = url[len(_TMDB_PREFIX) :]  # "<size>/<filename>"
    _, _, filename = rest.partition("/")
    return f"{_TMDB_PREFIX}{size}/{filename}" if filename else url


class ApiError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"{status_code}: {detail}")


class StaleSessionError(ApiError):
    """The answer to a request sent before a sign-out. It belongs to a session that is over: showing or caching it
    would put one account's data in front of the next one, and treating its
    401 as a sign-out would end the new session. `views.ui.handle_401` drops
    it silently."""

    def __init__(self):
        super().__init__(0, "the session this request belonged to has ended")


def _error_detail(resp: httpx.Response) -> str:
    """The server's message in an error answer, or its raw text."""
    try:
        detail = resp.json()["detail"]
    except ValueError, KeyError, TypeError:
        _log.debug("error answer (HTTP %s) carries no detail", resp.status_code)
        return resp.text
    if isinstance(detail, list):  # pydantic validation errors
        return "; ".join(str(e.get("msg", e)) if isinstance(e, dict) else str(e) for e in detail)
    return str(detail)


def log_api_failure(log: logging.Logger, msg: str, *args: object) -> None:
    """Log a failed API call from an `except` block: a full traceback for
    genuinely unexpected errors, but just one concise line for plain
    connectivity failures (backend not running/unreachable, timed out) —
    those are expected and routine, not bugs, and don't need a stack dump.
    """
    exc = sys.exception()
    if isinstance(exc, httpx.TransportError):
        log.warning(f"{msg} — server unreachable: %s", *args, exc)
    elif isinstance(exc, StaleSessionError):
        log.info(f"{msg} — %s", *args, exc.detail)
    else:
        log.warning(msg, *args, exc_info=True)


# How long after one of this session's writes a change event from the server
# still counts as that write's echo. The event is published before the write's
# response is sent, so it normally lands first; this covers a slow stream.
_OWN_ECHO_WINDOW_S = 3.0


class ApiClient:
    # declared on the class (not only in __init__) so `MagicMock(spec=ApiClient)`
    # test doubles expose it too
    user_id: int | None = None

    def __init__(self, base_url: str = DEFAULT_BASE_URL):
        self.base_url = base_url.rstrip("/")
        self.token: str | None = None
        self.user_id: int | None = None  # populated by me(); scopes per-account shared_preferences keys (e.g. language)
        self.on_logout = None  # optional callback (e.g. clear stored token)
        self._session = 0  # counts sign-outs: tells an answer of an ended session (see _send)
        # one pooled client — avoids a new TCP+TLS handshake per call
        self._client = self._new_client()

        # last-good result per view/query, so switching tabs repaints instantly
        # from memory while a background fetch brings it up to date, instead of
        # re-showing a loading spinner for data the user already saw
        self._result_cache: dict[str, object] = {}
        self._result_cache_lock = threading.Lock()

        # this session's own writes, for wrote_recently()
        self._write_lock = threading.Lock()
        self._writes_in_flight = 0
        self._last_write_done: float | None = None

    def _new_client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            # an unreachable server fails within 5 s instead of the full 15
            timeout=httpx.Timeout(15, connect=5),
            follow_redirects=True,
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )

    def set_base_url(self, base_url: str) -> None:
        """Repoint the client (e.g. phone app connecting to a PC over LAN)."""
        self.base_url = base_url.rstrip("/")
        self._client.close()
        self._client = self._new_client()
        with self._result_cache_lock:
            self._result_cache.clear()

    # ---------- per-view result cache (stale-while-revalidate) ----------

    def cache_get(self, key: str):
        """Last-good result for `key`, or None if there isn't one yet."""
        with self._result_cache_lock:
            return self._result_cache.get(key)

    def cache_set_changed(self, key: str, value: object) -> bool:
        """Store `value` under `key`; True when it differs from what was cached.

        Views render the cached result instantly, then refresh in the
        background — the return value lets them skip rebuilding a list the
        user is already looking at when the fresh data came back identical.
        """
        with self._result_cache_lock:
            changed = self._result_cache.get(key) != value
            self._result_cache[key] = value
            return changed

    def cache_invalidate(self, key: str) -> None:
        """Drop a cached result so the next `cache_get(key)` misses and the
        view refetches — used when another screen changes the underlying data."""
        with self._result_cache_lock:
            self._result_cache.pop(key, None)

    def _full_url(self, path: str) -> str:
        return f"{self.base_url}{path}" if path.startswith("/") else path

    def poster_src(self, url: str | None, size: str | None = None) -> str | None:
        """Absolute, client-fetchable URL for a poster/backdrop/profile image.

        TMDB URLs go through our same-origin proxy (`/tmdb/image/...`) so the
        client's own image loader fetches and caches them directly — no bytes
        are read or re-encoded server-side. Relative backend paths (custom
        overrides, e.g. `/images/<hash>`) get the base URL prefixed; anything
        else (an already-absolute URL) passes through.
        """
        if not url:
            return None
        if url.startswith(_TMDB_PREFIX):
            url = _tmdb_resize(url, size)
            return self._full_url(f"/tmdb/image/{url[len(_TMDB_PREFIX) :]}")
        return self._full_url(url)

    def image_src(self, path: str | None) -> str | None:
        """Absolute, client-fetchable URL for a backend-served image path
        (e.g. `/images/<hash>` avatars/backgrounds)."""
        if not path:
            return None
        return self._full_url(path)

    # ---------- internals ----------

    def _headers(self) -> dict:
        if self.token:
            return {"Authorization": f"Bearer {self.token}"}
        return {}

    def _handle(self, resp: httpx.Response):
        if resp.status_code >= 400:
            raise ApiError(resp.status_code, _error_detail(resp))
        if resp.status_code == 204:
            return None
        return resp.json()

    def _send(self, method: str, path: str, **kwargs) -> httpx.Response:
        """One request with this session's token, sent again if that token was
        replaced meanwhile (a password change). Raises StaleSessionError when
        the session ended while it was in flight."""
        session, token = self._session, self.token
        resp = self._client.request(method, path, headers=self._headers(), **kwargs)
        if resp.status_code == 401 and session == self._session and self.token not in (None, token):
            token = self.token
            resp = self._client.request(method, path, headers=self._headers(), **kwargs)
        if session != self._session or (resp.status_code == 401 and token != self.token):
            raise StaleSessionError
        return resp

    def _request(self, method: str, path: str, **kwargs):
        if method.upper() == "GET":
            return self._handle(self._send(method, path, **kwargs))
        with self._write_lock:
            self._writes_in_flight += 1
        try:
            return self._handle(self._send(method, path, **kwargs))
        finally:
            with self._write_lock:
                self._writes_in_flight -= 1
                self._last_write_done = time.monotonic()

    def wrote_recently(self) -> bool:
        """True while a write of this session is in flight, or just finished.

        The backend announces every change to all of the account's open
        sessions, the one that made it included. This lets the events
        listener tell that echo of our own write (which the screen has already
        applied) from a change made on another device.
        """
        with self._write_lock:
            if self._writes_in_flight > 0:
                return True
            done = self._last_write_done
        return done is not None and time.monotonic() - done < _OWN_ECHO_WINDOW_S

    # ---------- auth ----------

    def register(
        self,
        username: str,
        email: str,
        password: str,
        invite_code: str | None = None,
        turnstile_token: str | None = None,
        accepts_terms: bool = False,
    ) -> dict:
        """``accepts_terms`` is the sign-up consent box (Terms, Privacy
        Policy, age 14+); the server refuses the account without it."""
        payload = {"username": username, "email": email, "password": password, "accepts_terms": accepts_terms}
        if invite_code:
            payload["invite_code"] = invite_code
        if turnstile_token:
            payload["turnstile_token"] = turnstile_token
        return self._request("POST", "/auth/register", json=payload)

    def registration_status(self) -> dict:
        """Unauthenticated: {registration_open, invite_only} — lets the
        signup screen decide whether to show an invite-code field before
        the user submits anything."""
        return self._request("GET", "/auth/registration-status")

    def turnstile_widget_url(self, session_id: str, theme: str, *, standalone: bool = False) -> str:
        """Absolute URL for the Turnstile widget page a WebView loads directly
        (see views/auth/turnstile_field.py) — the page itself, and its
        callback, live on the backend (see users/turnstile.py's docstring:
        the widget needs a real, Cloudflare-registered hostname a WebView can
        navigate to, which the frontend doesn't reliably have on every
        platform/build). `standalone=True` (desktop's system-browser tab, not
        an inline WebView) tells the page to show a "you can close this tab"
        message and attempt to self-close once verified."""
        flag = "&standalone=1" if standalone else ""
        return self._full_url(f"/auth/turnstile-widget/{session_id}?theme={theme}{flag}")

    def create_turnstile_session(self) -> dict:
        """{"session_id", "site_key"}. 404s if Turnstile isn't configured —
        callers should only reach this after registration_status() returned a
        non-null turnstile_site_key."""
        return self._request("POST", "/auth/turnstile-session")

    def turnstile_token(self, session_id: str) -> str | None:
        """Polled after configuring the widget; None until its callback has
        fired. The backend clears the session on the first non-null result,
        so this should only be called in a loop that stops once it does."""
        return self._request("GET", f"/auth/turnstile-token/{session_id}").get("token")

    def login(self, username: str, password: str) -> None:
        data = self._request(
            "POST",
            "/auth/login",
            data={"username": username, "password": password},
        )
        if self.token is not None:
            # a saved one the server couldn't be asked about at start, perhaps
            # of another account: what was asked with it is over
            self._start_over()
        self.token = data["access_token"]

    def confirm_email(self, username: str, password: str, code: str) -> dict:
        """Credential-based, not bearer-token-based — matches the backend's
        /auth/confirm-email (see its docstring): an account past the login
        grace period has no token to authenticate with otherwise. Returns
        {"status": "confirmed" | "change_pending_new_email"}."""
        return self._request(
            "POST",
            "/auth/confirm-email",
            json={"username": username, "password": password, "code": code},
        )

    def change_unconfirmed_email(self, username: str, password: str, email: str) -> dict:
        """Fix a typo'd registration email before the account has ever been
        confirmed — only valid in that exact window (see the backend
        endpoint's docstring). Returns {"email": "<normalized>"}."""
        return self._request(
            "POST",
            "/auth/change-unconfirmed-email",
            json={"username": username, "password": password, "email": email},
        )

    def resend_confirmation(self, username: str, password: str) -> None:
        self._request(
            "POST",
            "/auth/resend-confirmation",
            json={"username": username, "password": password},
        )

    def confirm_email_session(self, code: str) -> dict:
        """Bearer-token variant of confirm_email — for a user who already
        holds a valid token (still inside the login grace period), so
        re-entering the password would be redundant. Returns
        {"status": "confirmed" | "change_pending_new_email"}."""
        return self._request("POST", "/auth/confirm-email-session", json={"code": code})

    def resend_confirmation_session(self) -> None:
        self._request("POST", "/auth/resend-confirmation-session")

    def change_unconfirmed_email_session(self, email: str) -> dict:
        """Bearer-token variant of change_unconfirmed_email, for a user who
        already holds a valid token (still inside the login grace period).
        Returns {"email": "<normalized>"}."""
        return self._request("POST", "/auth/change-unconfirmed-email-session", json={"email": email})

    def _start_over(self) -> None:
        self._session += 1
        self.token = None
        self.user_id = None
        with self._result_cache_lock:
            self._result_cache.clear()

    def logout(self) -> None:
        self._start_over()
        if self.on_logout:
            self.on_logout()

    def me(self) -> dict:
        data = self._request("GET", "/auth/me")
        self.user_id = data.get("id")
        return data

    def server_info(self) -> dict:
        """Backend version and reachability, from the unauthenticated `GET /`."""
        return self._request("GET", "/")

    def latest_app_release(self, platform: str) -> dict | None:
        """Newest uploaded APK for `platform` (e.g. `android-arm64-v8a`), or
        None when the backend has none yet (404). Unauthenticated: the
        in-app updater may run before anyone signs in."""
        try:
            return self._request("GET", "/app-releases/latest", params={"platform": platform})
        except ApiError as exc:
            if exc.status_code == 404:
                return None
            raise

    def app_release_download_url(self, release: dict) -> str:
        """Absolute URL for a release's `download_url` path."""
        return self._full_url(release["download_url"])

    def update_profile(
        self,
        username: str | None = None,
        email: str | None = None,
        language: str | None = None,
        avatar_b64: str | None = None,
        background_b64: str | None = None,
        avatar_crop: dict | None = None,
        background_crop: dict | None = None,
        theme: str | None = None,
        show_original_titles: bool | None = None,
        home_hero_enabled: bool | None = None,
        home_on_launch: bool | None = None,
        home_progress_style: str | None = None,
        episode_label_style: str | None = None,
        has_seen_welcome: bool | None = None,
    ) -> dict:
        payload = {}
        if username is not None:
            payload["username"] = username
        if email is not None:
            payload["email"] = email
        if language is not None:
            payload["language"] = language
        if avatar_b64 is not None:
            payload["avatar_b64"] = avatar_b64
        if background_b64 is not None:
            payload["background_b64"] = background_b64
        if avatar_crop is not None:
            payload["avatar_crop"] = avatar_crop
        if background_crop is not None:
            payload["background_crop"] = background_crop
        if theme is not None:
            payload["theme"] = theme
        if show_original_titles is not None:
            payload["show_original_titles"] = show_original_titles
        if home_hero_enabled is not None:
            payload["home_hero_enabled"] = home_hero_enabled
        if home_on_launch is not None:
            payload["home_on_launch"] = home_on_launch
        if home_progress_style is not None:
            payload["home_progress_style"] = home_progress_style
        if episode_label_style is not None:
            payload["episode_label_style"] = episode_label_style
        if has_seen_welcome is not None:
            payload["has_seen_welcome"] = has_seen_welcome
        return self._request("PATCH", "/auth/profile", json=payload)

    def change_password(self, current: str, new: str) -> None:
        # The backend invalidates every token issued before this call
        # (including the one authenticating it), so it hands back a fresh
        # one — swap it in or the very next request 401s.
        data = self._request(
            "POST",
            "/auth/change_password",
            json={"current_password": current, "new_password": new},
        )
        self.token = data["access_token"]

    def request_account_deletion(self) -> None:
        """Starts the backend's 30-day-default grace period — does NOT log
        the session out. The account stays fully usable until the user
        cancels (cancel_account_deletion) or logs back in later (the backend
        auto-cancels on login), or the grace period elapses server-side."""
        self._request("DELETE", "/auth/me")

    def cancel_account_deletion(self) -> dict:
        return self._request("POST", "/auth/me/cancel-deletion")

    # ---------- media ----------

    def list_media(
        self,
        media_type: str | None = None,
        status_filter: str | None = None,
        search: str | None = None,
        lang: str | None = None,
        favorites_only: bool = False,
        order_by: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[dict]:
        params = {}
        if media_type:
            params["media_type"] = media_type
        if status_filter:
            params["status_filter"] = status_filter
        if search:
            params["search"] = search
        if lang:
            params["lang"] = lang
        if favorites_only:
            params["favorites_only"] = "true"
        if order_by:
            params["order_by"] = order_by
        if limit is not None:
            params["limit"] = limit
        if offset:
            params["offset"] = offset
        return self._request("GET", "/media", params=params)

    def list_media_keys(self) -> list[dict]:
        return self._request("GET", "/media/keys")

    def get_media_by_tmdb(self, media_type: str, tmdb_id: int) -> dict | None:
        try:
            return self._request("GET", "/media/by_tmdb", params={"media_type": media_type, "tmdb_id": tmdb_id})
        except ApiError as err:
            if err.status_code == 404:
                return None
            raise

    def tmdb_search(self, query: str, media_type: str, language: str = "en") -> list[dict]:
        return self._request(
            "GET", "/tmdb/search", params={"query": query, "media_type": media_type, "language": language}
        )

    def tmdb_trending(self, media_type: str, language: str = "en") -> list[dict]:
        return self._request("GET", "/tmdb/trending", params={"media_type": media_type, "language": language})

    def tmdb_popular(self, media_type: str, language: str = "en") -> list[dict]:
        return self._request("GET", "/tmdb/popular", params={"media_type": media_type, "language": language})

    def tmdb_details(self, media_type: str, tmdb_id: int, language: str = "en") -> dict:
        return self._request(
            "GET",
            "/tmdb/details",
            params={"media_type": media_type, "tmdb_id": tmdb_id, "language": language},
        )

    def stats(self) -> dict:
        return self._request("GET", "/stats")

    def stats_ranking(self, metric: str | None = None) -> dict:
        params = {"metric": metric} if metric is not None else None
        return self._request("GET", "/stats/ranking", params=params)

    def stats_ranking_metrics(self) -> list[dict]:
        return self._request("GET", "/stats/ranking/metrics")

    def diary(
        self,
        page: int = 1,
        page_size: int = 50,
        kind: str | None = None,
        since: date | None = None,
        until: date | None = None,
        lang: str | None = None,
        utc_offset: int | None = None,
        utc_offset_to: int | None = None,
    ) -> list[dict]:
        """One page of the watch log, newest first. `kind` is "film" or
        "episode" (None: both); `since`/`until` bound the watch day, both
        included. Those are UTC days unless `utc_offset` (minutes east of
        UTC) is given: a caller that lists entries under its local day
        passes its own offset, so the range matches the days it shows:
        `utc_offset` at the midnight that opens `since`, `utc_offset_to` at
        the one that closes `until` (they differ across a clock change). A
        page shorter than `page_size` is the last one."""
        params: dict = {"page": page, "page_size": page_size}
        if kind:
            params["type"] = kind
        if since is not None:
            params["from"] = since.isoformat()
        if until is not None:
            params["to"] = until.isoformat()
        if lang:
            params["lang"] = lang
        if utc_offset is not None:
            params["utc_offset"] = utc_offset
        if utc_offset_to is not None:
            params["utc_offset_to"] = utc_offset_to
        return self._request("GET", "/diary", params=params)

    def tmdb_credits(self, media_type: str, tmdb_id: int) -> dict:
        return self._request(
            "GET",
            "/tmdb/credits",
            params={"media_type": media_type, "tmdb_id": tmdb_id},
        )

    def upcoming(self, status_filter: str | None = None, media_type: str | None = None) -> list[dict]:
        params: dict = {}
        if status_filter:
            params["status_filter"] = status_filter
        if media_type:
            params["media_type"] = media_type
        return self._request("GET", "/upcoming", params=params)

    def upcoming_history(
        self,
        status_filter: str | None = None,
        media_type: str | None = None,
        before: str | None = None,
        limit: int = 20,
    ) -> list[dict]:
        params: dict = {"limit": limit}
        if status_filter:
            params["status_filter"] = status_filter
        if media_type:
            params["media_type"] = media_type
        if before:
            params["before"] = before
        return self._request("GET", "/upcoming/history", params=params)

    # ---------- import (backend auto-detects the origin from file content) ----------

    def import_sources(self) -> list[dict]:
        """(kind, label) for every registered importer — feeds the "which
        are you importing from?" picker shown before the file dialog."""
        return self._request("GET", "/import/sources")

    def import_data(self, file_bytes: bytes, filename: str, claimed_kind: str | None = None) -> dict:
        """`claimed_kind` is the source the user picked; the backend cross-
        checks it against what the file's contents actually detect as and
        rejects a mismatch instead of trusting or silently overriding it."""
        return self._request(
            "POST",
            "/import",
            data={"claimed_kind": claimed_kind} if claimed_kind else None,
            files={"file": (filename, file_bytes, "application/octet-stream")},
            timeout=300,  # big uploads
        )

    def import_status(self) -> dict:
        return self._request("GET", "/import/status")

    # ---------- personal data export (GDPR Art. 20) ----------

    def request_export(self) -> dict:
        return self._request("POST", "/export/data")

    def export_status(self) -> dict:
        return self._request("GET", "/export/data/status")

    def download_export(self) -> tuple[str, bytes]:
        """(filename, raw archive bytes) for the finished export — bypasses
        _handle's JSON decoding since the caller writes this straight to a
        file. The filename (with its build timestamp) comes from the
        server's Content-Disposition header rather than being hardcoded here,
        since only the backend knows when the export was actually built."""
        resp = self._send("GET", "/export/data/download")
        if resp.status_code >= 400:
            raise ApiError(resp.status_code, _error_detail(resp))
        filename = resp.headers.get("content-disposition", "").split("filename=")[-1].strip('"') or "renar-export.7z"
        return filename, resp.content

    def tmdb_season(self, tmdb_id: int, season_number: int, language: str = "en") -> list[dict]:
        return self._request(
            "GET",
            "/tmdb/season",
            params={"tmdb_id": tmdb_id, "season_number": season_number, "language": language},
        )

    # ---------- episodes ----------

    def list_episodes(self, item_id: int) -> dict:
        return self._request("GET", f"/media/{item_id}/episodes")

    def set_episode(
        self,
        item_id: int,
        season: int,
        episode: int,
        watched: bool = True,
        rating: int | None = None,
    ) -> dict:
        return self._request(
            "PUT",
            f"/media/{item_id}/episodes/{season}/{episode}",
            json={"watched": watched, "rating": rating},
        )

    def set_season_rating(self, item_id: int, season: int, rating: int) -> dict:
        """Rate a fully watched season (1-100); 409 while it isn't."""
        return self._request("PUT", f"/media/{item_id}/seasons/{season}/rating", json={"rating": rating})

    def clear_season_rating(self, item_id: int, season: int) -> None:
        self._request("DELETE", f"/media/{item_id}/seasons/{season}/rating")

    def bulk_episodes(self, item_id: int, season: int, episodes: list[int], watched: bool = True) -> dict:
        return self._request(
            "POST",
            f"/media/{item_id}/episodes/bulk",
            json={"season": season, "episodes": episodes, "watched": watched},
        )

    def rewatch(self, item_id: int, season: int | None = None, episode: int | None = None) -> dict:
        return self._request(
            "POST",
            f"/media/{item_id}/rewatch",
            json={"season": season, "episode": episode},
        )

    def undo_rewatch(self, item_id: int, season: int | None = None, episode: int | None = None) -> dict:
        return self._request(
            "DELETE",
            f"/media/{item_id}/rewatch",
            json={"season": season, "episode": episode},
        )

    def list_rewatch_events(self, item_id: int, season: int | None = None, episode: int | None = None) -> list[dict]:
        params = {}
        if season is not None:
            params["season"] = season
        if episode is not None:
            params["episode"] = episode
        return self._request("GET", f"/media/{item_id}/rewatch-events", params=params)

    def delete_rewatch_event(self, item_id: int, event_id: int) -> dict:
        return self._request("DELETE", f"/media/{item_id}/rewatch-events/{event_id}")

    def rate_watch_event(self, item_id: int, event_id: int, rating: int | None) -> dict:
        """PATCH /media/{item_id}/rewatch-events/{event_id} — set or clear the
        per-watch-through rating for one rewatch event.  Returns the same
        _ratings_summary dict shape as rewatch()/undo_rewatch()."""
        return self._request(
            "PATCH",
            f"/media/{item_id}/rewatch-events/{event_id}",
            json={"rating": rating},
        )

    def title_ratings(self, media_type: str, tmdb_id: int | None, title: str) -> dict:
        params = {"media_type": media_type}
        if tmdb_id:
            params["tmdb_id"] = tmdb_id
        else:
            params["title"] = title
        return self._request("GET", "/media/ratings", params=params)

    def title_ratings_batch(self, media_type: str, tmdb_ids: list[int]) -> dict:
        """Renar average+count for many tmdb_ids at once, keyed by tmdb_id
        as a string. Used by Explore's result grid so it doesn't fire one
        /media/ratings request per card."""
        return self._request("POST", "/media/ratings/batch", json={"media_type": media_type, "tmdb_ids": tmdb_ids})

    def episode_ratings(self, tmdb_id: int, season: int, episode: int) -> dict:
        """Renar average+count for one episode — the per-episode counterpart
        to title_ratings."""
        params = {"tmdb_id": tmdb_id, "season": season, "episode": episode}
        return self._request("GET", "/media/episode-ratings", params=params)

    def show_episode_ratings(self, tmdb_id: int) -> list[dict]:
        """Renar average+count for every rated episode of a show, as
        {season, episode, average, count} rows: one request for the whole
        show instead of one episode_ratings call per episode."""
        return self._request("GET", "/media/episode-ratings/show", params={"tmdb_id": tmdb_id})

    # ---------- social ----------

    def search_users(self, q: str) -> list[dict]:
        return self._request("GET", "/users/search", params={"q": q})

    def get_user(self, user_id: int) -> dict:
        return self._request("GET", f"/users/{user_id}")

    def follow(self, user_id: int) -> None:
        self._request("POST", f"/users/{user_id}/follow")

    def unfollow(self, user_id: int) -> None:
        self._request("DELETE", f"/users/{user_id}/follow")

    def block_user(self, user_id: int) -> None:
        """Block a user: neither side sees the other's comments, reviews or
        profile any more, and follows between the two are removed."""
        self._request("POST", f"/users/{user_id}/block")

    def unblock_user(self, user_id: int) -> None:
        self._request("DELETE", f"/users/{user_id}/block")

    def blocked_users(self) -> list[dict]:
        """The users this account blocked, newest block first."""
        return self._request("GET", "/users/blocked")

    def report_user(self, user_id: int) -> None:
        self._request("POST", f"/users/{user_id}/report")

    def unreport_user(self, user_id: int) -> None:
        self._request("DELETE", f"/users/{user_id}/report")

    def following(self, user_id: int, limit: int | None = None, offset: int = 0) -> list[dict]:
        params = {}
        if limit is not None:
            params["limit"] = limit
        if offset:
            params["offset"] = offset
        return self._request("GET", f"/users/{user_id}/following", params=params)

    def followers(self, user_id: int, limit: int | None = None, offset: int = 0) -> list[dict]:
        params = {}
        if limit is not None:
            params["limit"] = limit
        if offset:
            params["offset"] = offset
        return self._request("GET", f"/users/{user_id}/followers", params=params)

    def user_media(self, user_id: int) -> list[dict]:
        return self._request("GET", f"/users/{user_id}/media")

    def feed(self) -> list[dict]:
        return self._request("GET", "/feed")

    # ---------- premium ----------

    _UNSET = object()  # distinguishes "leave as is" from an explicit None (= clear)

    def premium_palette(self) -> list[str]:
        return self._request("GET", "/premium/palette")["colors"]

    def update_premium_style(
        self,
        ring_color=_UNSET,
        name_color=_UNSET,
        home_season_color=_UNSET,
        home_series_color=_UNSET,
        countdown_colors=_UNSET,
        status_colors=_UNSET,
    ) -> dict:
        payload = {}
        if ring_color is not self._UNSET:
            payload["ring_color"] = ring_color
        if name_color is not self._UNSET:
            payload["name_color"] = name_color
        if home_season_color is not self._UNSET:
            payload["home_season_color"] = home_season_color
        if home_series_color is not self._UNSET:
            payload["home_series_color"] = home_series_color
        if countdown_colors is not self._UNSET:
            # {"urgent": "#hex"} sets one tier, {"urgent": None} clears it
            payload["countdown_colors"] = countdown_colors
        if status_colors is not self._UNSET:
            # {"watching": "#hex"} sets one status, {"watching": None} clears it
            payload["status_colors"] = status_colors
        return self._request("PATCH", "/premium/style", json=payload)

    def request_verification(self) -> dict:
        return self._request("POST", "/premium/verification-request")

    def withdraw_verification_request(self) -> dict:
        return self._request("DELETE", "/premium/verification-request")

    def tmdb_posters(self, media_type: str, tmdb_id: int) -> list[dict]:
        return self._request("GET", "/tmdb/posters", params={"media_type": media_type, "tmdb_id": tmdb_id})

    def set_custom_poster(self, item_id: int, image_b64: str | None = None, tmdb_url: str | None = None) -> dict:
        payload = {"image_b64": image_b64} if image_b64 else {"tmdb_url": tmdb_url}
        return self._request("PUT", f"/media/{item_id}/poster", json=payload)

    def clear_custom_poster(self, item_id: int) -> dict:
        return self._request("DELETE", f"/media/{item_id}/poster")

    def tmdb_backdrops(self, media_type: str, tmdb_id: int) -> list[dict]:
        return self._request("GET", "/tmdb/backdrops", params={"media_type": media_type, "tmdb_id": tmdb_id})

    def set_custom_backdrop(self, item_id: int, image_b64: str | None = None, tmdb_url: str | None = None) -> dict:
        payload = {"image_b64": image_b64} if image_b64 else {"tmdb_url": tmdb_url}
        return self._request("PUT", f"/media/{item_id}/backdrop", json=payload)

    def clear_custom_backdrop(self, item_id: int) -> dict:
        return self._request("DELETE", f"/media/{item_id}/backdrop")

    def tmdb_episode_stills(self, tmdb_id: int, season: int, episode: int) -> list[dict]:
        return self._request(
            "GET", "/tmdb/episode-stills", params={"tmdb_id": tmdb_id, "season": season, "episode": episode}
        )

    def set_custom_episode_still(
        self, item_id: int, season: int, episode: int, image_b64: str | None = None, tmdb_url: str | None = None
    ) -> dict:
        payload = {"image_b64": image_b64} if image_b64 else {"tmdb_url": tmdb_url}
        return self._request("PUT", f"/media/{item_id}/episodes/{season}/{episode}/still", json=payload)

    def clear_custom_episode_still(self, item_id: int, season: int, episode: int) -> dict:
        return self._request("DELETE", f"/media/{item_id}/episodes/{season}/{episode}/still")

    # ---------- comments ----------

    def comments(
        self,
        media_type: str,
        tmdb_id: int | None,
        title: str,
        season: int | None = None,
        episode: int | None = None,
        sort: str = "desc",
    ) -> list[dict]:
        """One thread's comments. `sort` orders the top-level comments by
        posting time: "desc" newest first, "asc" oldest first."""
        params = {"media_type": media_type, "sort": sort}
        if season is not None:
            params["season"] = season
        if episode is not None:
            params["episode"] = episode
        if tmdb_id:
            params["tmdb_id"] = tmdb_id
        else:
            params["title"] = title
        return self._request("GET", "/comments", params=params)

    def post_comment(
        self,
        media_type: str,
        tmdb_id: int | None,
        title: str,
        text: str,
        season: int | None = None,
        episode: int | None = None,
        parent_id: int | None = None,
    ) -> dict:
        payload = {
            "media_type": media_type,
            "text": text,
            "season": season,
            "episode": episode,
            "parent_id": parent_id,
        }
        if tmdb_id:
            payload["tmdb_id"] = tmdb_id
        else:
            payload["title"] = title
        return self._request("POST", "/comments", json=payload)

    def delete_comment(self, comment_id: int) -> None:
        self._request("DELETE", f"/comments/{comment_id}")

    def like_comment(self, comment_id: int) -> None:
        self._request("POST", f"/comments/{comment_id}/like")

    def unlike_comment(self, comment_id: int) -> None:
        self._request("DELETE", f"/comments/{comment_id}/like")

    def dislike_comment(self, comment_id: int) -> None:
        self._request("POST", f"/comments/{comment_id}/dislike")

    def undislike_comment(self, comment_id: int) -> None:
        self._request("DELETE", f"/comments/{comment_id}/dislike")

    def report_comment(self, comment_id: int) -> None:
        self._request("POST", f"/comments/{comment_id}/report")

    def unreport_comment(self, comment_id: int) -> None:
        self._request("DELETE", f"/comments/{comment_id}/report")

    # ---------- lists ----------

    def lists(self) -> list[dict]:
        return self._request("GET", "/lists")

    def create_list(self, name: str) -> dict:
        return self._request("POST", "/lists", json={"name": name})

    def get_list(self, list_id: int) -> dict:
        return self._request("GET", f"/lists/{list_id}")

    def rename_list(self, list_id: int, name: str) -> dict:
        return self._request("PATCH", f"/lists/{list_id}", json={"name": name})

    def delete_list(self, list_id: int) -> None:
        self._request("DELETE", f"/lists/{list_id}")

    def add_list_item(self, list_id: int, media_type: str, tmdb_id: int | None, title: str) -> dict:
        payload = {"media_type": media_type, "title": title}
        if tmdb_id:
            payload["tmdb_id"] = tmdb_id
        return self._request("POST", f"/lists/{list_id}/items", json=payload)

    def remove_list_item(self, list_id: int, item_id: int) -> None:
        self._request("DELETE", f"/lists/{list_id}/items/{item_id}")

    def reorder_list_items(self, list_id: int, item_ids: list[int]) -> dict:
        return self._request("PUT", f"/lists/{list_id}/items/reorder", json={"item_ids": item_ids})

    # ---------- reviews ----------

    def reviews(self, media_type: str, tmdb_id: int | None, title: str) -> list[dict]:
        params = {"media_type": media_type}
        if tmdb_id:
            params["tmdb_id"] = tmdb_id
        else:
            params["title"] = title
        return self._request("GET", "/media/reviews", params=params)

    def create_review(self, media_type: str, tmdb_id: int | None, title: str, text: str, rating: int) -> dict:
        params = {"media_type": media_type}
        if tmdb_id:
            params["tmdb_id"] = tmdb_id
        else:
            params["title"] = title
        return self._request("POST", "/media/reviews", params=params, json={"text": text, "rating": rating})

    def update_review(self, review_id: int, text: str, rating: int) -> dict:
        return self._request("PATCH", f"/media/reviews/{review_id}", json={"text": text, "rating": rating})

    def delete_review(self, review_id: int) -> None:
        self._request("DELETE", f"/media/reviews/{review_id}")

    def like_review(self, review_id: int) -> None:
        self._request("POST", f"/media/reviews/{review_id}/like")

    def unlike_review(self, review_id: int) -> None:
        self._request("DELETE", f"/media/reviews/{review_id}/like")

    def dislike_review(self, review_id: int) -> None:
        self._request("POST", f"/media/reviews/{review_id}/dislike")

    def undislike_review(self, review_id: int) -> None:
        self._request("DELETE", f"/media/reviews/{review_id}/dislike")

    def report_review(self, review_id: int) -> None:
        self._request("POST", f"/media/reviews/{review_id}/report")

    def unreport_review(self, review_id: int) -> None:
        self._request("DELETE", f"/media/reviews/{review_id}/report")

    # ---------- notifications ----------

    def notifications(self, unread_only: bool = False) -> list[dict]:
        return self._request("GET", "/notifications", params={"unread_only": unread_only})

    def unread_count(self) -> int:
        return self._request("GET", "/notifications/unread_count")["count"]

    def mark_notification_read(self, notification_id: int) -> None:
        self._request("POST", f"/notifications/{notification_id}/read")

    def mark_all_notifications_read(self) -> None:
        self._request("POST", "/notifications/read_all")

    def delete_notification(self, notification_id: int) -> None:
        self._request("DELETE", f"/notifications/{notification_id}")

    def delete_all_notifications(self) -> None:
        self._request("DELETE", "/notifications")

    def create_media(self, payload: dict) -> dict:
        return self._request("POST", "/media", json=payload)

    def get_media(self, item_id: int) -> dict:
        return self._request("GET", f"/media/{item_id}")

    def update_media(self, item_id: int, payload: dict) -> dict:
        return self._request("PATCH", f"/media/{item_id}", json=payload)

    def delete_media(self, item_id: int) -> None:
        self._request("DELETE", f"/media/{item_id}")
