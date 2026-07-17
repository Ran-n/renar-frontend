#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 17:01:47.478655
Revised: 2026/07/17 09:34:15.909224

Scaled-down copy of xoutaim-backend's AbuseGuardMiddleware for this web
server (a raw Flet/FastAPI app on its own port, scanned independently of
the API). No login-specific logic here — there are no auth endpoints on
this surface, only static assets and the app websocket.

Honeypot hits permaban directly (zero false-positive risk, same reasoning
as the backend); floods record a strike instead. Both are persisted on the
backend over /svc/bans and /svc/strikes (see xoutaim-backend/docs/anti-abuse.md)
using the exact same tables/escalation logic the backend uses for its own
offenders — this process has no database of its own — so bans and strike
counts survive a restart here and are shared with the API. If the backend
is unreachable, both fall back to a local-only, non-persisted ban so the
defense still works; it just isn't shared or remembered across a restart.

The full ban list is pulled at startup (`_load_shared_state`, so a restart
here doesn't grant amnesty to anything already known), then re-pulled on a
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
import logging
import os
import time
from collections import defaultdict, deque

import httpx
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

_log = logging.getLogger(__name__)

_MINUTE = 60.0


def _env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    return default if value is None else value.strip().lower() in ("1", "true", "yes", "on")


def _env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    return int(value) if value else default


ENABLED = _env_bool("XOUTAIM_ABUSE_GUARD_ENABLED", True)
BACKEND_URL = os.environ.get("XOUTAIM_API_URL", "http://127.0.0.1:8000").rstrip("/")
INTERNAL_SECRET = os.environ.get("XOUTAIM_INTERNAL_SECRET", "")
EXEMPT_IPS = frozenset(
    ip.strip() for ip in os.environ.get("XOUTAIM_ABUSE_EXEMPT_IPS", "127.0.0.1,::1").split(",") if ip.strip()
)
RATE_LIMIT_PER_MINUTE = _env_int("XOUTAIM_RATE_LIMIT_PER_MINUTE", 600)
FLOOD_BAN_PER_MINUTE = _env_int("XOUTAIM_FLOOD_BAN_PER_MINUTE", 2000)
BAN_MINUTES = _env_int("XOUTAIM_BAN_MINUTES", 60)
# How often to re-pull the backend's permaban list after the initial
# startup preload. Long by design: permabans never expire, so staleness is
# free — this only bounds how long a backend-only ban (e.g. its own
# honeypot/admin bait) takes to be discovered here.
SYNC_INTERVAL_SECONDS = _env_int("XOUTAIM_ABUSE_SYNC_INTERVAL_SECONDS", 3600)

# Same list the backend uses (see xoutaim_backend.security) — paths no real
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


def _report_permaban(ip: str, reason: str) -> None:
    """Best-effort: the backend being unreachable must never break this
    server's own (in-memory) ban, only the cross-surface sharing of it."""
    if not INTERNAL_SECRET:
        _log.warning("XOUTAIM_INTERNAL_SECRET not set — permaban for %s not shared with backend", ip)
        return
    try:
        httpx.post(
            f"{BACKEND_URL}/svc/bans",
            json={"ip": ip, "reason": reason},
            headers={"X-Internal-Secret": INTERNAL_SECRET},
            timeout=5,
        )
    except Exception:
        _log.warning("could not report permaban for %s to backend", ip, exc_info=True)


def _load_shared_state() -> tuple[set[str], dict[str, float]]:
    """Preload both permabans and still-active temp bans from the backend,
    so a restart here doesn't grant amnesty to either kind."""
    if not INTERNAL_SECRET:
        return set(), {}
    try:
        resp = httpx.get(
            f"{BACKEND_URL}/svc/bans",
            headers={"X-Internal-Secret": INTERNAL_SECRET},
            timeout=5,
        )
        resp.raise_for_status()
        data = resp.json()
        return set(data["ips"]), dict(data["temp_bans"])
    except Exception:
        _log.warning("could not preload shared ban state from backend", exc_info=True)
        return set(), {}


def _report_strike(ip: str, reason: str) -> dict | None:
    """Record a flood strike on the backend's persisted, escalating
    strike/temp-ban logic. Returns None (caller falls back to a local-only
    ban) if unshared (no secret) or the backend is unreachable."""
    if not INTERNAL_SECRET:
        _log.warning("XOUTAIM_INTERNAL_SECRET not set — strike for %s not shared with backend", ip)
        return None
    try:
        resp = httpx.post(
            f"{BACKEND_URL}/svc/strikes",
            json={"ip": ip, "reason": reason},
            headers={"X-Internal-Secret": INTERNAL_SECRET},
            timeout=5,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception:
        _log.warning("could not report strike for %s to backend", ip, exc_info=True)
        return None


class AbuseGuardMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.permabanned, self.banned_until = _load_shared_state()
        self.hits: dict[str, deque[float]] = defaultdict(deque)
        self._sync_task: asyncio.Task | None = None

    def _client_ip(self, request: Request) -> str:
        return request.client.host if request.client else "unknown"

    async def _sync_once(self) -> None:
        try:
            ips, temp_bans = await asyncio.to_thread(_load_shared_state)
        except Exception:
            _log.warning("periodic permaban sync failed", exc_info=True)
            return
        self.permabanned |= ips
        for ip, until in temp_bans.items():
            self.banned_until[ip] = max(until, self.banned_until.get(ip, 0.0))

    async def _sync_loop(self) -> None:
        while True:
            await asyncio.sleep(SYNC_INTERVAL_SECONDS)
            await self._sync_once()

    async def _permaban(self, ip: str, reason: str) -> None:
        self.permabanned.add(ip)
        _log.warning("PERMABANNED %s: %s", ip, reason)
        # best-effort, fire-and-forget — don't await so it never slows down the ban response
        asyncio.get_running_loop().run_in_executor(None, _report_permaban, ip, reason)

    async def dispatch(self, request: Request, call_next) -> Response:
        if not ENABLED:
            return await call_next(request)

        if self._sync_task is None:
            self._sync_task = asyncio.create_task(self._sync_loop())

        ip = self._client_ip(request)
        if ip in EXEMPT_IPS:
            return await call_next(request)
        if ip in self.permabanned:
            return JSONResponse({"detail": "Forbidden"}, status_code=403)

        now = time.time()
        until = self.banned_until.get(ip)
        if until is not None:
            if now < until:
                return JSONResponse(
                    {"detail": "Too many requests"},
                    status_code=429,
                    headers={"Retry-After": str(int(until - now) + 1)},
                )
            del self.banned_until[ip]

        path = request.url.path
        if _is_honeypot(path):
            await self._permaban(ip, f"honeypot hit: {path}")
            # look like any other missing path; don't reveal the trap
            return JSONResponse({"detail": "Not Found"}, status_code=404)

        hits = self.hits[ip]
        _prune(hits, now - _MINUTE)
        hits.append(now)
        if len(hits) > FLOOD_BAN_PER_MINUTE:
            reason = f"flood: >{FLOOD_BAN_PER_MINUTE} req/min"
            result = await asyncio.to_thread(_report_strike, ip, reason)
            if result is None:
                self.banned_until[ip] = now + BAN_MINUTES * _MINUTE
                _log.warning("BANNED %s temporarily (local only): %s", ip, reason)
            elif result["permanent"]:
                self.permabanned.add(ip)
                _log.warning("PERMABANNED %s: repeated %s", ip, reason)
            else:
                self.banned_until[ip] = result["banned_until"]
                _log.warning("BANNED %s temporarily (persisted): %s", ip, reason)
            return JSONResponse({"detail": "Too many requests"}, status_code=429)
        if len(hits) > RATE_LIMIT_PER_MINUTE:
            # over the soft limit: throttle, never ban — could be a busy
            # office or CGNAT pool, not necessarily an attack
            return JSONResponse({"detail": "Too many requests"}, status_code=429)

        return await call_next(request)
