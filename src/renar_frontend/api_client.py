#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.117216
Revised: 2026/12/23 18:36:06.476614

HTTP client for the Renar backend API.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B44 lands.

import codecs
import logging
import re
import ssl
import sys
import threading
import time
import tomllib
from collections import OrderedDict
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime
from email.message import Message
from email.utils import decode_rfc2231
from functools import cache, partial, wraps
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version
from pathlib import Path, PurePath
from urllib.parse import parse_qsl, unquote, urlencode

import httpx

from api_catalog import CatalogApiMixin
from api_params import (
    BulkEpisodes,
    DiaryQuery,
    EpisodeKey,
    EpisodeWrite,
    MediaQuery,
    PremiumStyle,
    ProfileUpdate,
    Registration,
    StreamingPlatforms,
    ThreadRef,
    TurnstileMode,
    WatchPlaceKey,
)
from client_clock import UTC_OFFSET_HEADER, local_utc_offset_minutes
from release_channels import server_address_allowed

_log = logging.getLogger(__name__)

DEFAULT_BASE_URL = "http://127.0.0.1:8000"

# The cached views an episode, season, watch, status or rating feeds: Home's order and rows, and the stats.
_HOME_CACHES = ("home", "stats")

# Most recently used per-view results kept by the result cache.
_RESULT_CACHE_SIZE = 32

# Waits before each re-send of an idempotent GET that failed in transport
# (connection refused, reset, timeout): two retries, then the error stands.
_GET_RETRY_DELAYS_S = (0.5, 1.5)

# Shared by every screen's load(): independent calls go out together, so a
# screen waits one round trip instead of one per call. Sized to match the
# client's connection pool (max_connections below).
_fetch_pool = ThreadPoolExecutor(max_workers=10, thread_name_prefix="api-fetch")


_pending_fetches: set[Future] = set()
_pending_lock = threading.Lock()


def _forget_fetch(future: Future) -> None:
    with _pending_lock:
        _pending_fetches.discard(future)


def stop_fetch_pool() -> None:
    """Quit: cancel the API calls still queued. Calls already running finish on
    their own, bounded by the client's timeouts. The pool itself stays usable."""
    with _pending_lock:
        pending = list(_pending_fetches)
    for future in pending:
        future.cancel()


def submit_all(*calls: Callable[[], object]) -> list[Future]:
    """Start independent API calls at once; `.result()` on each future gives
    that call's value or re-raises its exception, so callers keep their
    existing per-call error handling."""
    futures = [_fetch_pool.submit(call) for call in calls]
    with _pending_lock:
        _pending_fetches.update(futures)
    for future in futures:
        future.add_done_callback(_forget_fetch)
    return futures


def _log_unread_failure(log: logging.Logger, future: Future) -> None:
    exc = None if future.cancelled() else future.exception()
    if exc is not None:
        log.debug("background request failed after the main request failed", exc_info=exc)


def log_unread_failures(log: logging.Logger, *futures: Future | None) -> None:
    """Log, at debug, the failure of each `submit_all` future whose result its caller will never read (an earlier call
    it depended on failed and was shown). Logged when the future ends, so the caller never waits for it."""
    for future in futures:
        if future is not None:
            future.add_done_callback(partial(_log_unread_failure, log))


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


def build_identifier() -> str:
    """The commit `launcher.build()` stamped into `_build_channel.py`, shown beside the version. `"unknown"` for a
    source checkout, and for a stamp written before builds carried one."""
    try:
        from _build_channel import build

        return build
    except ImportError:
        _log.debug("no build identifier in the _build_channel.py stamp")
        return "unknown"


@cache  # dist-metadata lookup scans site-packages — do it once, not per render
def configured_base_url() -> str:
    """Backend URL to use when nothing else overrides it: the
    `RENAR_BUILD_API_URL` value `launcher.build()` freezes into
    `_api_url.py` at build time, falling back to DEFAULT_BASE_URL for
    source checkouts that were never built (`uv run app`/`uv run web`).

    Raises RuntimeError when a built copy carries a plain-http address: no
    build makes one, so such a stamp is broken and must not be used.
    """
    try:
        from _api_url import api_url
    except ImportError:
        _log.debug("no _api_url.py stamp: using %s", DEFAULT_BASE_URL)
        return DEFAULT_BASE_URL
    channel = build_channel()
    if not server_address_allowed(api_url, channel):
        _log.error("the baked-in backend address is not https, and a %s build talks https only", channel)
        raise RuntimeError(f"this {channel} build has a plain-http backend address baked in; rebuild it with https")
    return api_url


def startup_base_url(env_url: str | None) -> str:
    """The backend the app starts with: a `RENAR_API_URL` value when this build may use it, else the baked-in one.

    A plain-http environment value is logged at ERROR and ignored in a built copy.
    """
    if env_url:
        if server_address_allowed(env_url, build_channel()):
            return env_url
        _log.error("ignored RENAR_API_URL: a %s build talks https only", build_channel())
    return configured_base_url()


_SIZED_PICTURE = re.compile(r"/images/titles/\d+/(poster|backdrop)\?")


def _with_size(path: str, size: str | None) -> str:
    """`path` with its ``size`` query parameter set to `size` (other parameters kept)."""
    if not size:
        return path
    base, _, query = path.partition("?")
    pairs = [(k, v) for k, v in parse_qsl(query) if k != "size"] + [("size", size)]
    return f"{base}?{urlencode(pairs)}"


class InsecureRedirectError(httpx.HTTPError):
    """A request was about to go to a plain-http address from a built copy. Not a transport error: never retried."""


def refuse_plain_http_in_built_copy(request: httpx.Request) -> None:
    """httpx request hook for every API request, redirect hops included. A built copy sends only to https; a
    source checkout may use http. The address is left out of the message: it can carry a token."""
    if not server_address_allowed(str(request.url), build_channel()):
        _log.error("refused a request to a plain-http address from a %s build", build_channel())
        raise InsecureRedirectError("a request was about to go to an address that isn't https")


async def _refuse_plain_http_in_built_copy_async(request: httpx.Request) -> None:
    """The same hook for an AsyncClient, which httpx awaits."""
    refuse_plain_http_in_built_copy(request)


def new_http_client(**kwargs) -> httpx.Client:
    """The one way the app makes a synchronous httpx client: the request hook refuses a plain-http address in a
    built copy, redirect hops included. Every module that talks to a server uses it."""
    client = httpx.Client(**kwargs)
    client.event_hooks["request"].append(refuse_plain_http_in_built_copy)
    return client


def new_async_http_client(**kwargs) -> httpx.AsyncClient:
    """`new_http_client` for an AsyncClient."""
    client = httpx.AsyncClient(**kwargs)
    client.event_hooks["request"].append(_refuse_plain_http_in_built_copy_async)
    return client


class ApiError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"{status_code}: {detail}")


# The two answers of POST /auth/login for an account whose authenticator must be used
# (renar-backend: optional for users, required for admins): enter its code, or set one
# up first. Each carries a short-lived ``challenge`` that opens only that next step.
CODE_REQUIRED = "code_required"
AUTHENTICATOR_REQUIRED = "authenticator_required"
# The detail of a refused authenticator code, also of a missing one where a password
# alone is not enough (POST /auth/change-unconfirmed-email answers it with a 401).
WRONG_AUTHENTICATOR_CODE = "Wrong authenticator code"


class LoginChallenge(ApiError):
    """The password was right, but signing in needs the authenticator next."""

    def __init__(self, status_code: int, detail: str, challenge: str):
        super().__init__(status_code, detail)
        self.challenge = challenge


def _login_challenge(resp: httpx.Response) -> LoginChallenge | None:
    try:
        body = resp.json()
    except ValueError:
        return None
    if not isinstance(body, dict) or body.get("detail") not in (CODE_REQUIRED, AUTHENTICATOR_REQUIRED):
        return None
    challenge = body.get("challenge")
    return LoginChallenge(resp.status_code, body["detail"], challenge) if isinstance(challenge, str) else None


class StaleSessionError(ApiError):
    """The answer to a request sent before a sign-out. It belongs to a session that is over: showing or caching it
    would put one account's data in front of the next one, and treating its
    401 as a sign-out would end the new session. `views.ui.handle_401` drops
    it silently."""

    def __init__(self):
        super().__init__(0, "the session this request belonged to has ended")


def _error_detail(resp: httpx.Response) -> str:
    """The server's JSON `detail` in an error answer, or "" when it has none.

    The raw body (a proxy's HTML page, a plain-text 500) is never returned:
    it would reach the UI as-is. It isn't logged either, at any level: it can
    echo what the user typed (a password included). Its status, type and
    length are, and views show a generic line with the HTTP status instead
    (`views.ui.error_text`).
    """
    try:
        detail = resp.json()["detail"]
    except ValueError, KeyError, TypeError:
        _log.warning(
            "error answer (HTTP %s, content type %s, %d bytes) carries no JSON detail",
            resp.status_code,
            resp.headers.get("content-type", "none"),
            len(resp.content),
        )
        return ""
    if isinstance(detail, list):  # pydantic validation errors
        return _validation_detail(detail)
    return str(detail)


_VALUE_ERROR_PREFIX = "Value error, "


def _validation_detail(errors: list) -> str:
    """A validation answer's first problem as `<field>: <message>` (pydantic's own English, its "Value error, " prefix
    dropped), so i18n/server_text.py can name the field in the user's language; `<message>` alone when no field is
    named."""
    first = errors[0] if errors else ""
    if not isinstance(first, dict):
        return str(first)
    message = str(first.get("msg", "")).removeprefix(_VALUE_ERROR_PREFIX)
    fields = [part for part in first.get("loc", ()) if isinstance(part, str) and part != "body"]
    return f"{fields[-1]}: {message}" if fields else message


_DEFAULT_CHARSET = "utf-8"


def _text_charset(charset: str | None) -> str:
    """The charset a server named for a file name, or UTF-8 when it named none or one Python can't decode text with.

    `codecs.lookup` alone accepts codecs such as base64 that aren't text encodings, and empty bytes skip the check
    `unquote` makes; encoding an empty string is the probe that rejects both kinds.
    """
    if not charset:
        return _DEFAULT_CHARSET
    try:
        codecs.lookup(charset)
        "".encode(charset)
    except LookupError:
        _log.warning("unknown charset %r in a file name: reading it as UTF-8", charset)
        return _DEFAULT_CHARSET
    return charset


_FILENAME_STAR = re.compile(r'(?:^|;)\s*filename\*\s*=\s*"?([^";]*)"?', re.IGNORECASE)


def _attachment_filename(content_disposition: str) -> str:
    """The file name of an attachment answer. RFC 6266 says `filename*` (RFC
    5987 encoded: what the backend sends for non-ASCII names) wins over a plain
    `filename`; the email parser would prefer the plain one, so `filename*` is
    read here. The name is reduced to its base name so a server value can
    never point outside the save folder."""
    star = _FILENAME_STAR.search(content_disposition)
    if star:
        charset, _language, encoded = decode_rfc2231(star.group(1))
        name = unquote(encoded, encoding=_text_charset(charset), errors="replace")
    else:
        msg = Message()
        msg["content-disposition"] = content_disposition
        name = msg.get_filename() or ""
    return PurePath(name).name or "renar-export.7z"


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


# Entries per page of the server's paged lists, each sent as `limit` (renar-backend:
# routers/_paging.py, at most 500), so a page this long may have more after it.
COMMENT_PAGE_SIZE = 100
NOTIFICATION_PAGE_SIZE = 50
FEED_PAGE_SIZE = 50
USER_MEDIA_PAGE_SIZE = 100
LIST_PAGE_SIZE = 60
BLOCKED_PAGE_SIZE = 60
# Upcoming is drawn whole, so it is read in the largest pages: one is enough for nearly every library.
UPCOMING_PAGE_SIZE = 500


def _moment_fields(moment: datetime) -> dict:
    """The body fields of a watch date: the moment and its clock, in minutes east of UTC."""
    offset = moment.utcoffset()
    if offset is None:
        raise ValueError("a watch date needs a time zone")
    return {"watched_at": moment.isoformat(), "utc_offset_minutes": round(offset.total_seconds() / 60)}


def _offset_param(offset: int) -> dict:
    """``offset`` for a paged GET, left out for the first page."""
    return {"offset": offset} if offset else {}


def _page_params(limit: int, offset: int) -> dict:
    """What asks for one page of a list."""
    return {"limit": limit, **_offset_param(offset)}


def _all_pages(fetch: Callable[[int], list[dict]], page_size: int) -> list[dict]:
    """Every entry of an offset-paged list: pages are asked for, each from where the last ended, until one comes
    back shorter than ``page_size``. A longer one is the whole list, from a server that doesn't page it."""
    entries: list[dict] = []
    while True:
        page_entries = fetch(len(entries))
        entries.extend(page_entries)
        if len(page_entries) != page_size:
            return entries


# What the server picks when GET /media is sent without a limit.
_SERVER_DEFAULT_PAGE_SIZE = 60
# sent by GET /streaming/providers when the catalog was down and its stored copy answered
_PARTIAL_HEADER = "X-Catalog-Partial"

_MEDIA_FLAGS = ("media_type", "status_filter", "search", "lang", "order_by")


def _media_params(q: MediaQuery) -> dict:
    """The query string of GET /media for ``q``, leaving out what is unset."""
    params: dict = {name: getattr(q, name) for name in _MEDIA_FLAGS if getattr(q, name)}
    if q.favorites_only:
        params["favorites_only"] = "true"
    if q.limit is not None:
        params["limit"] = q.limit
    if q.offset:
        params["offset"] = q.offset
    return params


def _page_size(resp: httpx.Response, asked: int | None) -> int:
    """The entries the server allowed on this page: ``X-Page-Size``, or what
    was asked for when an older server sends no (or a broken) header."""
    fallback = _SERVER_DEFAULT_PAGE_SIZE if asked is None else asked
    header = resp.headers.get("X-Page-Size")
    if header is None:
        return fallback
    try:
        return int(header)
    except ValueError:
        _log.warning("GET /media sent an unreadable X-Page-Size %r; using %d", header, fallback)
        return fallback


# The trusted certificates, read and parsed once per process: building them
# took 924 ms on a cold disk, and every web visitor's client did it again on
# the UI loop. warm_tls() loads them on a thread at start-up.
_tls: ssl.SSLContext | None = None
_tls_lock = threading.Lock()


def _tls_context() -> ssl.SSLContext:
    """The process's one TLS context (httpx's default: certifi, hostname and
    certificate checked). A failure is raised and the next call tries again."""
    global _tls
    with _tls_lock:
        if _tls is None:
            _tls = httpx.create_ssl_context()
        return _tls


def warm_tls() -> None:
    """Load the certificates ahead of the first request; for a worker thread."""
    try:
        _tls_context()
    except (OSError, ssl.SSLError):
        _log.exception("loading the trusted certificates failed; the first request will try again")


def _changes_home(write):
    """A write that changes what Home or the stats show: once it succeeds, the cached copies are dropped, so the next
    read of Home fetches the new state instead of repainting the state from before the tap."""

    @wraps(write)
    def changed(self, *args, **kwargs):
        result = write(self, *args, **kwargs)
        self._drop_home_caches()
        return result

    return changed


class ApiClient(CatalogApiMixin):
    # declared on the class (not only in __init__) so `MagicMock(spec=ApiClient)`
    # test doubles expose it too
    user_id: int | None = None
    # Whether requests carry this device's clock (X-UTC-Offset, the stats' utc_offset). Off in the web app: it runs
    # in a server process, whose clock isn't the visitor's. main.py sets it.
    sends_clock: bool = False
    # The device's countries (device_region.py), read once at start: the platforms offered there are listed first.
    countries: tuple[str, ...] = ()

    def __init__(self, base_url: str = DEFAULT_BASE_URL, sends_clock: bool = False):
        self.base_url = base_url.rstrip("/")
        self.sends_clock = sends_clock
        self.token: str | None = None
        self.user_id: int | None = None  # populated by me(); scopes per-account shared_preferences keys (e.g. language)
        self.on_logout = None  # optional callback (e.g. clear stored token)
        self.on_server_version = None  # optional callback(version) for every server_info() answer (the desktop updater)
        self._session = 0  # counts sign-outs: tells an answer of an ended session (see _send)
        # one pooled client, avoiding a new TCP+TLS handshake per call; built on
        # first use, so making an ApiClient on the UI loop loads no certificates
        self._pool: httpx.Client | None = None
        self._pool_build_lock = threading.Lock()
        # set by close(): the session ended, so nothing is pooled until reopen()
        self._closed = False

        # last-good result per view/query, so switching tabs repaints instantly
        # from memory while a background fetch brings it up to date, instead of
        # re-showing a loading spinner for data the user already saw. Bounded:
        # keys carry search text, so an unbounded cache would grow per query.
        self._result_cache: OrderedDict[str, object] = OrderedDict()
        self._result_cache_lock = threading.Lock()

        # pooled clients in use by a request: a repointed-away client is closed
        # only once its last in-flight request has finished
        self._client_lock = threading.Lock()
        self._client_users: dict[int, int] = {}

        # this session's own writes, for wrote_recently()
        self._write_lock = threading.Lock()
        self._writes_in_flight = 0
        self._last_write_done: float | None = None

    @property
    def _client(self) -> httpx.Client:
        """The pooled client, built on first use with the shared TLS context.

        Once closed there is no pool: each call gets a one-off client, which `_lease` closes when its request ends.
        """
        with self._pool_build_lock:
            if self._closed:
                return self._new_client()
            if self._pool is None:
                self._pool = self._new_client()
            return self._pool

    @_client.setter
    def _client(self, client: httpx.Client) -> None:
        with self._pool_build_lock:
            self._pool = client

    def _new_client(self) -> httpx.Client:
        # an unreachable server fails within 5 s instead of the full 15
        return new_http_client(
            base_url=self.base_url,
            verify=_tls_context(),
            timeout=httpx.Timeout(15, connect=5),
            follow_redirects=True,
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )

    def set_base_url(self, base_url: str) -> None:
        """Repoint the client (e.g. phone app connecting to a PC over LAN).

        The old pool is dropped, and the next request builds one for the new
        address; the old one is closed right away when idle, else by the last
        in-flight request that uses it (see `_lease`)."""
        self.base_url = base_url.rstrip("/")
        self._retire_pool()
        with self._result_cache_lock:
            self._result_cache.clear()

    def close(self) -> None:
        """The session ended (its tab closed or expired): close the pooled connections and forget the cached results.

        Nothing is pooled again until `reopen()`; a call made meanwhile still works, on a one-off connection.
        """
        with self._pool_build_lock:
            self._closed = True
        self._retire_pool()
        with self._result_cache_lock:
            self._result_cache.clear()

    def reopen(self) -> None:
        """The session came back (a reconnect): pool connections again."""
        with self._pool_build_lock:
            self._closed = False

    def _retire_pool(self) -> None:
        """Drop the pooled client: closed at once when no request uses it, else by the last request's lease."""
        with self._client_lock, self._pool_build_lock:
            old, self._pool = self._pool, None
            idle = old is not None and id(old) not in self._client_users
        if idle:
            old.close()

    @contextmanager
    def _lease(self) -> Iterator[httpx.Client]:
        """The current pooled client, held for one request: a client swapped
        out by `set_base_url` meanwhile is closed when its last lease ends."""
        with self._client_lock:
            client = self._client
            self._client_users[id(client)] = self._client_users.get(id(client), 0) + 1
        try:
            yield client
        finally:
            with self._client_lock:
                left = self._client_users[id(client)] - 1
                if left:
                    self._client_users[id(client)] = left
                else:
                    del self._client_users[id(client)]
                retired = client is not self._pool and left == 0
            if retired:
                client.close()

    # ---------- per-view result cache (stale-while-revalidate) ----------

    def cache_get(self, key: str):
        """Last-good result for `key`, or None if there isn't one yet."""
        with self._result_cache_lock:
            value = self._result_cache.get(key)
            if key in self._result_cache:
                self._result_cache.move_to_end(key)
            return value

    def cache_set_changed(self, key: str, value: object) -> bool:
        """Store `value` under `key`; True when it differs from what was cached.

        Views render the cached result instantly, then refresh in the
        background — the return value lets them skip rebuilding a list the
        user is already looking at when the fresh data came back identical.
        Keeps the `_RESULT_CACHE_SIZE` most recently used keys.
        """
        with self._result_cache_lock:
            changed = self._result_cache.get(key) != value
            self._result_cache[key] = value
            self._result_cache.move_to_end(key)
            while len(self._result_cache) > _RESULT_CACHE_SIZE:
                self._result_cache.popitem(last=False)
            return changed

    def cache_invalidate(self, key: str) -> None:
        """Drop a cached result so the next `cache_get(key)` misses and the
        view refetches — used when another screen changes the underlying data."""
        with self._result_cache_lock:
            self._result_cache.pop(key, None)

    def _full_url(self, path: str) -> str:
        return f"{self.base_url}{path}" if path.startswith("/") else path

    def poster_src(self, url: str | None, size: str | None = None) -> str | None:
        """Absolute, client-fetchable URL for a poster, backdrop or other picture.

        Pictures are Renar's own `/images/...` paths (TODO 78): the base URL is
        prefixed, and `size` replaces the size of a title's poster or backdrop
        (the only kinds with several sizes). Anything else that is already
        absolute passes through unchanged.
        """
        if not url:
            return None
        if url.startswith("/"):
            return self._full_url(_with_size(url, size) if _SIZED_PICTURE.match(url) else url)
        return self._full_url(url)

    def image_src(self, path: str | None) -> str | None:
        """Absolute, client-fetchable URL for a backend-served image path
        (e.g. `/images/<hash>` avatars/backgrounds)."""
        if not path:
            return None
        return self._full_url(path)

    # ---------- internals ----------

    def client_utc_offset(self) -> int | None:
        """This device's offset from UTC in minutes, read now (daylight saving
        changes it); None in the web app or when the device can't tell."""
        return local_utc_offset_minutes() if self.sends_clock else None

    def _headers(self) -> dict:
        headers = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        offset = self.client_utc_offset()
        if offset is not None:
            headers[UTC_OFFSET_HEADER] = str(offset)
        return headers

    def _handle(self, resp: httpx.Response):
        if resp.status_code >= 400:
            challenge = _login_challenge(resp) if resp.status_code in (401, 403) else None
            raise challenge or ApiError(resp.status_code, _error_detail(resp))
        if resp.status_code == 204:
            return None
        return resp.json()

    def _transport(self, method: str, path: str, **kwargs) -> httpx.Response:
        """One HTTP send on the current pool. A GET that fails in transport is
        sent again after each `_GET_RETRY_DELAYS_S` wait; other methods are
        never re-sent, since a write may already have reached the server."""
        delays = _GET_RETRY_DELAYS_S if method.upper() == "GET" else ()
        extra_headers = kwargs.pop("headers", {})  # e.g. a sign-in challenge in place of the session token
        for delay in (*delays, None):
            try:
                with self._lease() as client:
                    return client.request(method, path, headers={**self._headers(), **extra_headers}, **kwargs)
            except httpx.TransportError as exc:
                if delay is None:
                    raise
                _log.info("%s %s failed in transport (%s): retrying in %.1fs", method, path, exc, delay)
                time.sleep(delay)
        raise AssertionError("unreachable: the last attempt either returns or raises")

    def _send(self, method: str, path: str, **kwargs) -> httpx.Response:
        """One request with this session's token, sent again if that token was
        replaced meanwhile (a password change). Raises StaleSessionError when
        the session ended while it was in flight."""
        session, token = self._session, self.token
        resp = self._transport(method, path, **kwargs)
        if resp.status_code == 401 and session == self._session and self.token not in (None, token):
            token = self.token
            resp = self._transport(method, path, **kwargs)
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

    def writes_in_flight(self) -> int:
        """How many writes are in flight now. A desktop restart waits while any is (closing would lose it)."""
        with self._write_lock:
            return self._writes_in_flight

    # ---------- auth ----------

    def register(self, form: Registration) -> dict:
        """The consent flag (`accepts_terms`) is the sign-up box (Terms, Privacy Policy, age 14+); the server refuses
        the account without it."""
        payload = {
            "username": form.username,
            "email": form.email,
            "password": form.password,
            "accepts_terms": form.accepts_terms,
        }
        if form.invite_code:
            payload["invite_code"] = form.invite_code
        if form.turnstile_token:
            payload["turnstile_token"] = form.turnstile_token
        return self._request("POST", "/auth/register", json=payload)

    def registration_status(self) -> dict:
        """Unauthenticated: {registration_open, invite_only} — lets the
        signup screen decide whether to show an invite-code field before
        the user submits anything."""
        return self._request("GET", "/auth/registration-status")

    def username_available(self, name: str) -> dict:
        """Unauthenticated: {available, reason, message} — whether signing up
        with ``name`` would work now (reason "taken" or "invalid"). Asked as
        the name is typed (views/auth/username_check.py)."""
        return self._request("GET", "/auth/username-available", params={"username": name})

    def turnstile_widget_url(self, session_id: str, theme: str, mode: TurnstileMode = TurnstileMode.EMBED) -> str:
        """Absolute URL for the Turnstile widget page a WebView loads directly
        (see views/auth/turnstile_field.py) — the page itself, and its
        callback, live on the backend (see users/turnstile.py's docstring:
        the widget needs a real, Cloudflare-registered hostname a WebView can
        navigate to, which the frontend doesn't reliably have on every
        platform/build). `TurnstileMode.STANDALONE` (desktop's system-browser
        tab, not an inline WebView) tells the page to show a "you can close
        this tab" message and attempt to self-close once verified.
        """
        flag = "&standalone=1" if mode is TurnstileMode.STANDALONE else ""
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
        """Raises LoginChallenge when the account's authenticator comes next."""
        data = self._request(
            "POST",
            "/auth/login",
            data={"username": username, "password": password},
        )
        self._take_token(data["access_token"])

    def _take_token(self, token: str) -> None:
        if self.token is not None:
            # a saved one the server couldn't be asked about at start, perhaps
            # of another account: what was asked with it is over
            self._start_over()
        self.token = token

    # ---------- authenticator ----------
    # ``challenge`` is LoginChallenge.challenge during a sign-in; None when the
    # signed-in user manages their own authenticator (Profile › Security).

    @staticmethod
    def _as(challenge: str | None) -> dict:
        return {"headers": {"Authorization": f"Bearer {challenge}"}} if challenge else {}

    def login_with_code(self, challenge: str, code: str) -> None:
        """The second sign-in step: the authenticator's code, or a recovery code."""
        data = self._request("POST", "/auth/login/code", json={"challenge": challenge, "code": code})
        self._take_token(data["access_token"])

    def authenticator_begin(self, challenge: str | None = None, password: str | None = None) -> dict:
        """{secret, otpauth_uri} of a new authenticator, not on until confirmed. A signed-in
        user gives the account's ``password``; a sign-in's challenge already proved it."""
        body = {} if challenge else {"json": {"current_password": password or ""}}
        return self._request("POST", "/auth/authenticator/begin", **body, **self._as(challenge))

    def authenticator_confirm(self, code: str, challenge: str | None = None) -> list[str]:
        """Turn it on with a first code; returns the recovery codes (shown once).
        During a sign-in the answer also holds the session's token."""
        data = self._request("POST", "/auth/authenticator/confirm", json={"code": code}, **self._as(challenge))
        if data.get("access_token"):
            self._take_token(data["access_token"])
        return data["recovery_codes"]

    def authenticator_status(self) -> dict:
        """{enabled, required, recovery_codes_left} of the signed-in account."""
        return self._request("GET", "/auth/authenticator")

    def authenticator_new_codes(self, code: str) -> list[str]:
        return self._request("POST", "/auth/authenticator/recovery-codes", json={"code": code})["recovery_codes"]

    def authenticator_disable(self, code: str) -> None:
        self._request("POST", "/auth/authenticator/disable", json={"code": code})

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

    def change_unconfirmed_email(self, username: str, password: str, email: str, *, code: str | None = None) -> dict:
        """Fix a typo'd registration email before the account has ever been
        confirmed — only valid in that exact window (see the backend
        endpoint's docstring). Returns {"email": "<normalized>"}. ``code``: a
        current authenticator code, needed when the account has one (without
        it the server answers 401 CODE_REQUIRED; a wrong one, 401
        WRONG_AUTHENTICATOR_CODE)."""
        body = {"username": username, "password": password, "email": email}
        if code:
            body["code"] = code
        return self._request("POST", "/auth/change-unconfirmed-email", json=body)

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
        """Backend version and reachability, from the unauthenticated `GET /`. See `on_server_version`."""
        info = self._request("GET", "/")
        version = info.get("version") if isinstance(info, dict) else None
        if self.on_server_version is not None and isinstance(version, str):
            self.on_server_version(version)
        return info

    def latest_app_release(self, platform: str) -> dict | None:
        """Newest uploaded APK for `platform` (e.g. `android-arm64-v8a`), or
        None when the backend has none yet (404). Works without a session —
        the in-app updater may run before anyone signs in — and sends the
        session's bearer token along when there is one."""
        try:
            return self._request("GET", "/app-releases/latest", params={"platform": platform})
        except ApiError as exc:
            if exc.status_code == 404:
                return None
            raise

    def app_release_download_url(self, release: dict) -> str:
        """Absolute URL for a release's `download_url` path."""
        return self._full_url(release["download_url"])

    def update_profile(self, update: ProfileUpdate) -> dict:
        return self._request("PATCH", "/auth/profile", json=update.payload())

    def change_password(self, current: str, new: str, *, code: str | None = None) -> None:
        """``code``: a current authenticator code, needed when the account has one."""
        # The backend invalidates every token issued before this call
        # (including the one authenticating it), so it hands back a fresh
        # one — swap it in or the very next request 401s.
        body = {"current_password": current, "new_password": new}
        if code:
            body["code"] = code
        data = self._request("POST", "/auth/change_password", json=body)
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

    def list_media(self, query: MediaQuery | None = None) -> list[dict]:
        return self._request("GET", "/media", params=_media_params(query or MediaQuery()))

    def list_media_page(self, query: MediaQuery) -> tuple[list[dict], int]:
        """One library page and the entries the server allowed on it.

        The server caps a page by plan (60 free, 240 premium) and says so in
        ``X-Page-Size``; a page shorter than that size is the last one. An
        older server without the header allowed what was asked for."""
        resp = self._send("GET", "/media", params=_media_params(query))
        entries = self._handle(resp)
        return entries, _page_size(resp, query.limit)

    def list_media_keys(self) -> list[dict]:
        return self._request("GET", "/media/keys")

    def get_media_by_title(self, title_id: int) -> dict | None:
        """The user's entry for one title, or None when the title isn't in their library."""
        try:
            return self._request("GET", f"/media/by-title/{title_id}")
        except ApiError as err:
            if err.status_code == 404:
                return None
            raise

    def stats(self, utc_offset: int | None = None) -> dict:
        """Watch statistics. `utc_offset` (minutes east of UTC) is the clock
        streaks and weekdays are counted on; without it the server counts in
        UTC days."""
        params = {"utc_offset": utc_offset} if utc_offset is not None else None
        return self._request("GET", "/stats", params=params)

    def stats_ranking(self, metric: str | None = None) -> dict:
        params = {"metric": metric} if metric is not None else None
        return self._request("GET", "/stats/ranking", params=params)

    def stats_ranking_metrics(self) -> list[dict]:
        return self._request("GET", "/stats/ranking/metrics")

    def diary(self, query: DiaryQuery | None = None) -> list[dict]:
        """One page of the watch log, newest first. `kind` is "film" or
        "episode" (None: both); `since`/`until` bound the watch day, both
        included. Those are UTC days unless `utc_offset` (minutes east of
        UTC) is given: a caller that lists entries under its local day
        passes its own offset, so the range matches the days it shows:
        `utc_offset` at the midnight that opens `since`, `utc_offset_to` at
        the one that closes `until` (they differ across a clock change). A
        page shorter than `page_size` is the last one."""
        q = query or DiaryQuery()
        params: dict = {"page": q.page, "page_size": q.page_size}
        if q.kind:
            params["type"] = q.kind
        if q.since is not None:
            params["from"] = q.since.isoformat()
        if q.until is not None:
            params["to"] = q.until.isoformat()
        if q.lang:
            params["lang"] = q.lang
        if q.utc_offset is not None:
            params["utc_offset"] = q.utc_offset
        if q.utc_offset_to is not None:
            params["utc_offset_to"] = q.utc_offset_to
        return self._request("GET", "/diary", params=params)

    def upcoming(self, status_filter: str | None = None, media_type: str | None = None) -> list[dict]:
        """Everything still to air or open in the library, soonest first."""
        params: dict = {}
        if status_filter:
            params["status_filter"] = status_filter
        if media_type:
            params["media_type"] = media_type
        return _all_pages(
            lambda offset: self._request("GET", "/upcoming", params=params | _page_params(UPCOMING_PAGE_SIZE, offset)),
            UPCOMING_PAGE_SIZE,
        )

    # Size reason: over the limits until BACKLOG B44 splits it.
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
        return _attachment_filename(resp.headers.get("content-disposition", "")), resp.content

    # ---------- episodes ----------

    def list_episodes(self, item_id: int) -> dict:
        return self._request("GET", f"/media/{item_id}/episodes")

    @_changes_home
    def set_episode(self, ref: EpisodeKey, write: EpisodeWrite | None = None) -> dict:
        state = write or EpisodeWrite()
        return self._request(
            "PUT",
            f"/media/{ref.item_id}/episodes/{ref.season}/{ref.episode}",
            json={"watched": state.watched, "rating": state.rating},
        )

    @_changes_home
    def set_season_rating(self, item_id: int, season: int, rating: int) -> dict:
        """Rate a fully watched season (1-100); 409 while it isn't."""
        return self._request("PUT", f"/media/{item_id}/seasons/{season}/rating", json={"rating": rating})

    @_changes_home
    def clear_season_rating(self, item_id: int, season: int) -> None:
        self._request("DELETE", f"/media/{item_id}/seasons/{season}/rating")

    @_changes_home
    def bulk_episodes(self, bulk: BulkEpisodes) -> dict:
        return self._request(
            "POST",
            f"/media/{bulk.item_id}/episodes/bulk",
            json={"season": bulk.season, "episodes": bulk.episodes, "watched": bulk.watched},
        )

    @_changes_home
    def rewatch(self, item_id: int, season: int | None = None, episode: int | None = None) -> dict:
        return self._request(
            "POST",
            f"/media/{item_id}/rewatch",
            json={"season": season, "episode": episode},
        )

    @_changes_home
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

    @_changes_home
    def delete_rewatch_event(self, item_id: int, event_id: int) -> dict:
        return self._request("DELETE", f"/media/{item_id}/rewatch-events/{event_id}")

    @_changes_home
    def rate_watch_event(self, item_id: int, event_id: int, rating: int | None) -> dict:
        """PATCH /media/{item_id}/rewatch-events/{event_id} — set or clear the
        per-watch-through rating for one rewatch event.  Returns the same
        _ratings_summary dict shape as rewatch()/undo_rewatch()."""
        return self._request(
            "PATCH",
            f"/media/{item_id}/rewatch-events/{event_id}",
            json={"rating": rating},
        )

    # Size reason: over the limits until BACKLOG B44 splits it.
    @_changes_home
    def set_watch_date(
        self, item_id: int, moment: datetime, season: int | None = None, episode: int | None = None
    ) -> dict:
        """PATCH /media/{item_id}/watch-date: date the first watch of one
        episode, or a film's newest watch (no season and episode; a completed
        film without one gets it). `moment` is aware: it gives the date and
        the clock it was read on. Answers the item's rating summary."""
        body = _moment_fields(moment)
        if season is not None:
            body |= {"season": season, "episode": episode}
        return self._request("PATCH", f"/media/{item_id}/watch-date", json=body)

    @_changes_home
    def set_watch_event_date(self, item_id: int, event_id: int, moment: datetime) -> dict:
        """PATCH /media/{item_id}/rewatch-events/{event_id}/date: date one
        watch-through, the first one included. Answers the item's rating summary."""
        return self._request("PATCH", f"/media/{item_id}/rewatch-events/{event_id}/date", json=_moment_fields(moment))

    def streaming_providers(self) -> StreamingPlatforms:
        """GET /streaming/providers: the platforms a watch can name, the ones offered in this device's countries
        first (item 66). `own` marks what is no streaming service: a disc, Jellyfin… Not `complete` when the server
        sends `X-Catalog-Partial: 1`: the catalog was down and only its stored copy was listed."""
        params = {"country": list(self.countries)} if self.countries else None
        resp = self._send("GET", "/streaming/providers", params=params)
        return StreamingPlatforms(self._handle(resp), complete=resp.headers.get(_PARTIAL_HEADER) != "1")

    # Size reason: over the limits until BACKLOG B44 splits it.
    @_changes_home
    def set_watch_place(
        self, item_id: int, where: WatchPlaceKey, season: int | None = None, episode: int | None = None
    ) -> dict:
        """PUT /media/{item_id}/watch-place: where an episode's first watch, or
        a film's newest watch (no season and episode), happened. An empty
        `where` clears it. Answers the item's rating summary."""
        body = {"screen": where.screen, "provider_id": where.provider_id}
        if season is not None:
            body |= {"season": season, "episode": episode}
        return self._request("PUT", f"/media/{item_id}/watch-place", json=body)

    @_changes_home
    def set_watch_event_place(self, item_id: int, event_id: int, where: WatchPlaceKey) -> dict:
        """PUT /media/{item_id}/rewatch-events/{event_id}/place: where one
        watch-through happened. An empty `where` clears it."""
        return self._request(
            "PUT",
            f"/media/{item_id}/rewatch-events/{event_id}/place",
            json={"screen": where.screen, "provider_id": where.provider_id},
        )

    def _drop_home_caches(self) -> None:
        """The state Home and the stats show moved: they are read again on next use."""
        for key in _HOME_CACHES:
            self.cache_invalidate(key)

    def title_ratings(self, media_type: str, title_id: int | None, title: str) -> dict:
        params = {"media_type": media_type}
        if title_id:
            params["title_id"] = title_id
        else:
            params["title"] = title
        return self._request("GET", "/media/ratings", params=params)

    def title_ratings_batch(self, media_type: str, title_ids: list[int]) -> dict:
        """Renar average+count for many title ids at once, keyed by title id
        as a string. Used by Explore's result grid so it doesn't fire one
        /media/ratings request per card."""
        return self._request("POST", "/media/ratings/batch", json={"media_type": media_type, "title_ids": title_ids})

    def episode_ratings(self, title_id: int, season: int, episode: int) -> dict:
        """Renar average+count for one episode — the per-episode counterpart
        to title_ratings."""
        params = {"title_id": title_id, "season": season, "episode": episode}
        return self._request("GET", "/media/episode-ratings", params=params)

    def show_episode_ratings(self, title_id: int) -> list[dict]:
        """Renar average+count for every rated episode of a show, as
        {season, episode, average, count} rows: one request for the whole
        show instead of one episode_ratings call per episode."""
        return self._request("GET", "/media/episode-ratings/show", params={"title_id": title_id})

    # ---------- social ----------

    def search_users(self, q: str) -> list[dict]:
        return self._request("GET", "/users/search", params={"q": q})

    def get_user(self, user_id: int) -> dict:
        return self._request("GET", f"/users/{user_id}")

    def my_badges(self) -> dict:
        """The viewer's own badges and daily streak."""
        return self._request("GET", "/badges/mine")

    def unseen_badges(self) -> list[dict]:
        """The badges whose card is still to show, in the order earned."""
        return self._request("GET", "/badges/unseen")

    def mark_badges_seen(self, badge_ids: list[int]) -> None:
        self._request("POST", "/badges/seen", json={"ids": badge_ids})

    def user_badges(self, user_id: int) -> dict:
        """Another profile's badges and daily streak."""
        return self._request("GET", f"/users/{user_id}/badges")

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

    def blocked_users(self, limit: int = BLOCKED_PAGE_SIZE, offset: int = 0) -> list[dict]:
        """One page (BLOCKED_PAGE_SIZE) of the users this account blocked, newest block first, from `offset`."""
        return self._request("GET", "/users/blocked", params=_page_params(limit, offset))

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

    def user_media(self, user_id: int, offset: int = 0) -> list[dict]:
        """One page (USER_MEDIA_PAGE_SIZE) of another user's library from `offset`."""
        return self._request("GET", f"/users/{user_id}/media", params=_page_params(USER_MEDIA_PAGE_SIZE, offset))

    def feed(self, offset: int = 0) -> list[dict]:
        """One page (FEED_PAGE_SIZE) of the activity feed from `offset`, newest first."""
        return self._request("GET", "/feed", params=_page_params(FEED_PAGE_SIZE, offset))

    # ---------- premium ----------

    def premium_palette(self) -> list[str]:
        return self._request("GET", "/premium/palette")["colors"]

    def update_premium_style(self, style: PremiumStyle | None = None) -> dict:
        return self._request("PATCH", "/premium/style", json=(style or PremiumStyle()).payload())

    def request_verification(self) -> dict:
        return self._request("POST", "/premium/verification-request")

    def withdraw_verification_request(self) -> dict:
        return self._request("DELETE", "/premium/verification-request")

    @_changes_home
    def set_custom_poster(self, item_id: int, image_b64: str | None = None, artwork_id: str | None = None) -> dict:
        payload = {"image_b64": image_b64} if image_b64 else {"artwork_id": artwork_id}
        return self._request("PUT", f"/media/{item_id}/poster", json=payload)

    @_changes_home
    def clear_custom_poster(self, item_id: int) -> dict:
        return self._request("DELETE", f"/media/{item_id}/poster")

    @_changes_home
    def set_custom_backdrop(self, item_id: int, image_b64: str | None = None, artwork_id: str | None = None) -> dict:
        payload = {"image_b64": image_b64} if image_b64 else {"artwork_id": artwork_id}
        return self._request("PUT", f"/media/{item_id}/backdrop", json=payload)

    @_changes_home
    def clear_custom_backdrop(self, item_id: int) -> dict:
        return self._request("DELETE", f"/media/{item_id}/backdrop")

    def set_custom_episode_still(
        self, ref: EpisodeKey, image_b64: str | None = None, artwork_id: str | None = None
    ) -> dict:
        payload = {"image_b64": image_b64} if image_b64 else {"artwork_id": artwork_id}
        return self._request("PUT", f"/media/{ref.item_id}/episodes/{ref.season}/{ref.episode}/still", json=payload)

    def clear_custom_episode_still(self, item_id: int, season: int, episode: int) -> dict:
        return self._request("DELETE", f"/media/{item_id}/episodes/{season}/{episode}/still")

    # ---------- comments ----------

    def comments(self, thread: ThreadRef, sort: str = "desc", offset: int = 0) -> list[dict]:
        """One page of a thread's comments: COMMENT_PAGE_SIZE top-level ones
        from `offset`, with their replies. `sort` orders the top-level comments
        by posting time: "desc" newest first, "asc" oldest first."""
        params = {"media_type": thread.media_type, "sort": sort, **_page_params(COMMENT_PAGE_SIZE, offset)}
        if thread.season is not None:
            params["season"] = thread.season
        if thread.episode is not None:
            params["episode"] = thread.episode
        if thread.title_id:
            params["title_id"] = thread.title_id
        else:
            params["title"] = thread.title
        return self._request("GET", "/comments", params=params)

    def post_comment(self, thread: ThreadRef, text: str, parent_id: int | None = None) -> dict:
        payload = {
            "media_type": thread.media_type,
            "text": text,
            "season": thread.season,
            "episode": thread.episode,
            "parent_id": parent_id,
        }
        if thread.title_id:
            payload["title_id"] = thread.title_id
        else:
            payload["title"] = thread.title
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

    def lists(self, limit: int = LIST_PAGE_SIZE, offset: int = 0) -> list[dict]:
        """One page (LIST_PAGE_SIZE) of the caller's lists, newest first, from `offset`."""
        return self._request("GET", "/lists", params=_page_params(limit, offset))

    def all_lists(self) -> list[dict]:
        """Every list the caller has, for a caller that needs the complete set (the add-to-list picker)."""
        return _all_pages(lambda offset: self.lists(offset=offset), LIST_PAGE_SIZE)

    def create_list(self, name: str) -> dict:
        return self._request("POST", "/lists", json={"name": name})

    def get_list(self, list_id: int) -> dict:
        return self._request("GET", f"/lists/{list_id}")

    def rename_list(self, list_id: int, name: str) -> dict:
        return self._request("PATCH", f"/lists/{list_id}", json={"name": name})

    def delete_list(self, list_id: int) -> None:
        self._request("DELETE", f"/lists/{list_id}")

    # Size reason: over the limits until BACKLOG B44 splits it.
    def add_list_item(self, list_id: int, media_type: str, title_id: int | None, title: str) -> dict:
        payload = {"media_type": media_type, "title": title}
        if title_id:
            payload["title_id"] = title_id
        return self._request("POST", f"/lists/{list_id}/items", json=payload)

    def remove_list_item(self, list_id: int, item_id: int) -> None:
        self._request("DELETE", f"/lists/{list_id}/items/{item_id}")

    def reorder_list_items(self, list_id: int, item_ids: list[int]) -> dict:
        return self._request("PUT", f"/lists/{list_id}/items/reorder", json={"item_ids": item_ids})

    # ---------- reviews ----------

    def reviews(self, media_type: str, title_id: int | None, title: str) -> list[dict]:
        params = {"media_type": media_type}
        if title_id:
            params["title_id"] = title_id
        else:
            params["title"] = title
        return self._request("GET", "/media/reviews", params=params)

    def create_review(self, thread: ThreadRef, text: str, rating: int) -> dict:
        params = {"media_type": thread.media_type}
        if thread.title_id:
            params["title_id"] = thread.title_id
        else:
            params["title"] = thread.title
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

    def notifications(self, offset: int = 0) -> list[dict]:
        """One page (NOTIFICATION_PAGE_SIZE) of notifications from `offset`, newest first."""
        params = {"unread_only": False, **_page_params(NOTIFICATION_PAGE_SIZE, offset)}
        return self._request("GET", "/notifications", params=params)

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

    @_changes_home
    def create_media(self, payload: dict) -> dict:
        return self._request("POST", "/media", json=payload)

    def get_media(self, item_id: int) -> dict:
        return self._request("GET", f"/media/{item_id}")

    @_changes_home
    def update_media(self, item_id: int, payload: dict) -> dict:
        return self._request("PATCH", f"/media/{item_id}", json=payload)

    @_changes_home
    def delete_media(self, item_id: int) -> None:
        self._request("DELETE", f"/media/{item_id}")
