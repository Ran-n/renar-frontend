#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 17:01:47.478655
Revised: 2026/12/14 18:21:15.609219

Scaled-down copy of renar-backend's AbuseGuardMiddleware for this web
server (a raw Flet/FastAPI app on its own port, scanned independently of
the API). No login-specific logic here — there are no auth endpoints on
this surface, only static assets and the app websocket.

Honeypot hits permaban directly (zero false-positive risk, same reasoning
as the backend); floods record a strike instead. Both are persisted on the
backend over /svc/bans and /svc/strikes (see renar-backend/docs/anti-abuse.md)
using the exact same tables/escalation logic the backend uses for its own
offenders — this process has no database of its own — so bans and strike
counts survive a restart here and are shared with the API. If the backend
is unreachable, both fall back to a local-only, non-persisted ban so the
defense still works; it just isn't shared or remembered across a restart. A visitor with no usable
address (a forwarded address that is not an IP, or no client address at all: the shared keys
"unknown-forwarded" and "unknown") is never sent and never banned: many visitors share that key, so it is
only throttled (`forwarded_client.bannable`).

The visitor's address comes from `forwarded_client.client_ip`: the connection's peer, or the address a
trusted proxy forwarded for it (see that module).

The full ban list is pulled before the server starts (`load_shared_state`, called by
serve_web.run and handed to the middleware, so a restart here doesn't grant amnesty to
anything already known; the middleware's construction never calls the backend), then re-pulled on a
long interval (default 60 minutes — see SYNC_INTERVAL_SECONDS) to catch a
permaban recorded only on the backend (e.g. its own honeypot/admin bait)
that this process was never told about directly. Permabans from that
periodic refresh only ever get added, never removed — they don't expire,
so staleness is harmless. Temp bans ride along in the same response at no
extra cost, merged per-IP by taking whichever expiry is later (existing or
incoming), so a stale periodic snapshot can only extend a temp ban this
process already knows about, never shorten it.

This is frontend-initiated (the backend never needs to know this surface
exists), and unlike per-visitor checking, its cost is a fixed one call an
hour, independent of how much traffic (including scanner/bot traffic) the
frontend actually sees.
"""

import asyncio
import ipaddress
import logging
import os
import time
from collections import defaultdict, deque
from urllib.parse import urlsplit

import httpx
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from api_client import build_channel, log_api_failure, new_http_client
from forwarded_client import bannable, client_ip
from release_channels import SOURCE_CHANNEL

_log = logging.getLogger(__name__)

_MINUTE = 60.0


_TRUE_WORDS = ("1", "true", "yes", "on")
_FALSE_WORDS = ("0", "false", "no", "off")


def _env_switch_on(name: str) -> bool:
    """A switch from the environment that is on unless turned off: off only for a false word (see _FALSE_WORDS).
    Unset or blank is on, and so is a value that is neither a true nor a false word, with a warning: a typo must
    not turn the guard off on a public server."""
    value = os.environ.get(name, "").strip().lower()
    if value in _FALSE_WORDS:
        return False
    if value and value not in _TRUE_WORDS:
        _log.warning("%s=%r is not a yes or no word; keeping it on", name, value)
    return True


def _env_int(name: str, default: int) -> int:
    """A whole number from the environment; unset or blank is the default. A value that is not a number is logged
    as an error naming the variable, and the default is used, so a typo cannot stop the web server at import."""
    value = os.environ.get(name)
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        _log.error("%s=%r is not a whole number; using the default %s", name, value, default)
        return default


ENABLED = _env_switch_on("RENAR_ABUSE_GUARD_ENABLED")
BACKEND_URL = os.environ.get("RENAR_API_URL", "http://127.0.0.1:8000").rstrip("/")
INTERNAL_SECRET = os.environ.get("RENAR_INTERNAL_SECRET", "")
EXEMPT_IPS = frozenset(
    ip.strip() for ip in os.environ.get("RENAR_ABUSE_EXEMPT_IPS", "127.0.0.1,::1").split(",") if ip.strip()
)
RATE_LIMIT_PER_MINUTE = _env_int("RENAR_RATE_LIMIT_PER_MINUTE", 600)
FLOOD_BAN_PER_MINUTE = _env_int("RENAR_FLOOD_BAN_PER_MINUTE", 2000)
BAN_MINUTES = _env_int("RENAR_BAN_MINUTES", 60)
# How often to re-pull the backend's permaban list after the initial
# startup preload. Long by design: permabans never expire, so staleness is
# free — this only bounds how long a backend-only ban (e.g. its own
# honeypot/admin bait) takes to be discovered here.
SYNC_INTERVAL_SECONDS = _env_int("RENAR_ABUSE_SYNC_INTERVAL_SECONDS", 3600)

# Same list the backend uses (see renar_backend.security) — paths no real
# Flet client ever requests. The app must never grow a real route that
# collides with these.
HONEYPOT_PATHS = frozenset({
    "/.env",
    "/.env.local",
    "/.env.production",
    "/.aws/credentials",
    "/.git/config",
    "/id_rsa",
    "/config.php",
    "/xmlrpc.php",
    "/wp-login.php",
    "/server-status",
    "/mcp",
    "/jsonrpc",
})
HONEYPOT_PREFIXES = (
    "/wp-admin",
    "/wp-content",
    "/wp-includes",
    "/phpmyadmin",
    "/cgi-bin/",
    "/vendor/",
    "/.git/",
    "/goform/",
    "/JNAP/",
)


def _is_honeypot(path: str) -> bool:
    return path in HONEYPOT_PATHS or path.startswith(HONEYPOT_PREFIXES)


def _prune(dq: deque[float], cutoff: float) -> None:
    while dq and dq[0] < cutoff:
        dq.popleft()


def _is_shareable(ip: str, what: str) -> bool:
    """The backend keeps bans and strikes by IP address and refuses anything
    else (a missing client address arrives as "unknown"): that stays local."""
    try:
        ipaddress.ip_address(ip)
    except ValueError:
        _log.info("%s for %r not shared with backend: the client address is not an IP", what, ip)
        return False
    return True


class InsecureBackendError(RuntimeError):
    """The internal secret may not be sent to the configured backend address."""


_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})


_PLAIN_HTTP_WARNED = False


def _is_local_host(host: str | None) -> bool:
    """Whether plain http may carry the secret to `host`: only from a source checkout, and only to loopback or a
    private-network / link-local IP literal (RFC 1918, fc00::/7, 169.254/16, fe80::/10). A built copy's request hook
    refuses plain http to every address, so it never sends the secret that way."""
    if build_channel() != SOURCE_CHANNEL:
        return False
    if host in _LOOPBACK_HOSTS:
        return True
    try:
        address = ipaddress.ip_address(host)
    except (TypeError, ValueError):
        return False
    return address.is_loopback or address.is_private or address.is_link_local


def _secret_headers() -> dict[str, str]:
    """The header that carries the internal secret, for the backend address this server talks to.

    The secret goes over https always, and over plain http only from a source checkout to a local address (loopback,
    or a private-network or link-local IP). A built copy sends it over https only. The first plain-http use is logged
    once at WARNING. Any other address is refused at the call, logged at ERROR and raised, so the secret never travels
    in the clear. The address itself is kept out of the log.
    """
    global _PLAIN_HTTP_WARNED
    parts = urlsplit(BACKEND_URL)
    if parts.scheme == "https":
        return {"X-Internal-Secret": INTERNAL_SECRET}
    if parts.scheme == "http" and _is_local_host(parts.hostname):
        if not _PLAIN_HTTP_WARNED:
            _PLAIN_HTTP_WARNED = True
            _log.warning(
                "RENAR_INTERNAL_SECRET is sent over plain http to a backend on this computer or the local network"
            )
        return {"X-Internal-Secret": INTERNAL_SECRET}
    _log.error("RENAR_INTERNAL_SECRET not sent: RENAR_API_URL must be https:// unless it is a local address")
    raise InsecureBackendError("the internal secret may only go over https or to a local backend")


def _backend_request(method: str, url: str, **kwargs) -> httpx.Response:
    """One call to the backend, through the app's one client factory (so the plain-http refusal applies)."""
    with new_http_client(timeout=5) as client:
        return client.request(method, url, **kwargs)


def _report_permaban(ip: str, reason: str) -> None:
    """Best-effort: the backend being unreachable must never break this
    server's own (in-memory) ban, only the cross-surface sharing of it."""
    if not INTERNAL_SECRET:
        _log.warning("RENAR_INTERNAL_SECRET not set — permaban for %s not shared with backend", ip)
        return
    if not _is_shareable(ip, "permaban"):
        return
    try:
        headers = _secret_headers()
    except InsecureBackendError:
        return  # logged at ERROR where it was raised; the ban itself stays in place
    try:
        resp = _backend_request("POST", f"{BACKEND_URL}/svc/bans", json={"ip": ip, "reason": reason}, headers=headers)
        # a refusal (a wrong secret, a 500) means the ban isn't shared either
        resp.raise_for_status()
    except Exception:
        log_api_failure(_log, "could not report permaban for %s to backend", ip)


def load_shared_state() -> tuple[set[str], dict[str, float]]:
    """Preload both permabans and still-active temp bans from the backend,
    so a restart here doesn't grant amnesty to either kind. Nothing shared when the backend can't be used: this
    process then keeps its bans local, as the module docstring describes."""
    if not INTERNAL_SECRET:
        return set(), {}
    try:
        headers = _secret_headers()
        resp = _backend_request("GET", f"{BACKEND_URL}/svc/bans", headers=headers)
        resp.raise_for_status()
        data = resp.json()
        return set(data["ips"]), dict(data["temp_bans"])
    except InsecureBackendError:
        return set(), {}  # logged at ERROR where it was raised
    except Exception:
        log_api_failure(_log, "could not preload shared ban state from backend")
        return set(), {}


def _report_strike(ip: str, reason: str) -> dict | None:
    """Record a flood strike on the backend's persisted, escalating
    strike/temp-ban logic. Returns None (caller falls back to a local-only
    ban) if unshared (no secret) or the backend is unreachable."""
    if not INTERNAL_SECRET:
        _log.warning("RENAR_INTERNAL_SECRET not set — strike for %s not shared with backend", ip)
        return None
    if not _is_shareable(ip, "strike"):
        return None
    try:
        headers = _secret_headers()
    except InsecureBackendError:
        return None  # logged at ERROR where it was raised; the caller bans locally, as when unshared
    try:
        resp = _backend_request(
            "POST", f"{BACKEND_URL}/svc/strikes", json={"ip": ip, "reason": reason}, headers=headers
        )
        resp.raise_for_status()
        return resp.json()
    except Exception:
        log_api_failure(_log, "could not report strike for %s to backend", ip)
        return None


async def _refuse_websocket(send: Send) -> None:
    """Close a websocket the guard refused, before it is accepted (1008: policy)."""
    message: Message = {"type": "websocket.close", "code": 1008}
    await send(message)


def _refused(status_code: int, detail: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status_code, headers=headers)


def _throttled(retry_after: int | None = None) -> JSONResponse:
    return _refused(429, "Too many requests", {"Retry-After": str(retry_after)} if retry_after is not None else None)


class AbuseGuardMiddleware:
    """Pure ASGI, not Starlette's BaseHTTPMiddleware: that one only ever sees
    plain HTTP requests, so the websocket carrying every Flet session went
    through unguarded. Both scopes are checked here. A refused websocket is
    closed before it is accepted, so the client sees a failed handshake.

    `state` is the backend's ban list from `load_shared_state()`, loaded by the caller before the server starts. The
    middleware is built on the first request, on the event loop, so it never fetches anything itself; no state means
    no bans known yet, until the periodic sync."""

    def __init__(self, app: ASGIApp, state: tuple[set[str], dict[str, float]] | None = None):
        self.app = app
        permabanned, banned_until = state if state is not None else (set(), {})
        self.permabanned, self.banned_until = set(permabanned), dict(banned_until)
        self.hits: dict[str, deque[float]] = defaultdict(deque)
        self._background: list[asyncio.Task] = []

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket") or not ENABLED:
            await self.app(scope, receive, send)
            return
        self._start_background()
        ip = client_ip(scope)
        if ip in EXEMPT_IPS:
            await self.app(scope, receive, send)
            return
        refusal = await self._refusal(ip, scope["path"])
        if refusal is None:
            await self.app(scope, receive, send)
        elif scope["type"] == "websocket":
            await _refuse_websocket(send)
        else:
            await refusal(scope, receive, send)

    async def _sync_once(self) -> None:
        try:
            ips, temp_bans = await asyncio.to_thread(load_shared_state)
        except Exception:
            log_api_failure(_log, "periodic permaban sync failed")
            return
        self.permabanned |= ips
        for ip, until in temp_bans.items():
            self.banned_until[ip] = max(until, self.banned_until.get(ip, 0.0))

    async def _sync_loop(self) -> None:
        while True:
            await asyncio.sleep(SYNC_INTERVAL_SECONDS)
            await self._sync_once()

    def _forget_idle(self, now: float) -> None:
        """Drop the hit records of IPs silent for the last minute, and bans
        that ran out: without this every address that ever visited keeps an
        entry for as long as the server runs."""
        for ip, hits in list(self.hits.items()):
            _prune(hits, now - _MINUTE)
            if not hits:
                del self.hits[ip]
        for ip, until in list(self.banned_until.items()):
            if until <= now:
                del self.banned_until[ip]

    async def _forget_loop(self) -> None:
        while True:
            await asyncio.sleep(_MINUTE)
            self._forget_idle(time.time())

    def _start_background(self) -> None:
        if not self._background:
            self._background = [asyncio.create_task(self._sync_loop()), asyncio.create_task(self._forget_loop())]

    async def _permaban(self, ip: str, reason: str) -> None:
        self.permabanned.add(ip)
        _log.warning("PERMABANNED %s: %s", ip, reason)
        # best-effort, fire-and-forget — don't await so it never slows down the ban response
        asyncio.get_running_loop().run_in_executor(None, _report_permaban, ip, reason)

    async def _refusal(self, ip: str, path: str) -> Response | None:
        """The answer for a request that must not reach the app, else None. The shared key of the visitors with no
        usable address (or no client) is never permabanned or flood-banned (one of them would ban all of them): only
        throttled."""
        now = time.time()
        standing = self._standing_ban(ip, now)
        if standing is not None:
            return standing
        if _is_honeypot(path):
            if bannable(ip):
                await self._permaban(ip, f"honeypot hit: {path}")
            # look like any other missing path; don't reveal the trap
            return _refused(404, "Not Found")
        hits = self.hits[ip]
        _prune(hits, now - _MINUTE)
        hits.append(now)
        if len(hits) > FLOOD_BAN_PER_MINUTE and bannable(ip):
            await self._ban_flood(ip, now)
            return _throttled()
        # over the soft limit: throttle, never ban — could be a busy office or
        # CGNAT pool, not necessarily an attack
        return _throttled() if len(hits) > RATE_LIMIT_PER_MINUTE else None

    def _standing_ban(self, ip: str, now: float) -> Response | None:
        if not bannable(ip):
            return None  # a backend or stored ban never reaches the shared key: its visitors are only throttled
        if ip in self.permabanned:
            return _refused(403, "Forbidden")
        until = self.banned_until.get(ip)
        if until is None:
            return None
        if now < until:
            return _throttled(int(until - now) + 1)
        del self.banned_until[ip]
        return None

    async def _ban_flood(self, ip: str, now: float) -> None:
        reason = f"flood: >{FLOOD_BAN_PER_MINUTE} req/min"
        # Banned before the report is awaited: the flood's other requests keep
        # arriving meanwhile, and each would report a strike of its own, which
        # the backend counts up to a permanent ban for one single flood.
        self.banned_until[ip] = now + BAN_MINUTES * _MINUTE
        result = await asyncio.to_thread(_report_strike, ip, reason)
        if result is None:
            _log.warning("BANNED %s temporarily (local only): %s", ip, reason)
        elif result["permanent"]:
            self.permabanned.add(ip)
            _log.warning("PERMABANNED %s: repeated %s", ip, reason)
        else:
            self.banned_until[ip] = result["banned_until"]
            _log.warning("BANNED %s temporarily (persisted): %s", ip, reason)
