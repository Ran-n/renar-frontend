#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.117216
Revised: 2026/07/09 08:32:52.820445

HTTP client for the Xoutaim backend API.
"""

import base64
import hashlib
import logging
import os
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

DEFAULT_BASE_URL = "http://127.0.0.1:8000"

# cold TMDB cache: the backend fans out one lookup per tracked title, which
# can take well over the default 15 s on a large library
_LONG_TIMEOUT = 120

_log = logging.getLogger(__name__)

_MISS = object()  # distinguishes "not cached" from a cached negative result
_FAIL_RETRY_S = 60  # transient image-fetch failures are retried after this long

# Persistent poster/image cache: survives app restarts, so a library is
# downloaded once per device, not once per launch. Flet sets
# FLET_APP_STORAGE_TEMP on packaged apps (Android/iOS/desktop); the system
# temp dir is the fallback for `flet run` during development.
_DISK_CACHE = Path(os.environ.get("FLET_APP_STORAGE_TEMP") or tempfile.gettempdir()) / "xoutaim_image_cache"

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


class ApiClient:
    def __init__(self, base_url: str = DEFAULT_BASE_URL):
        self.base_url = base_url.rstrip("/")
        self.token: str | None = None
        self.user_id: int | None = None  # populated by me(); scopes per-account client_storage keys (e.g. language)
        self.on_logout = None  # optional callback (e.g. clear stored token)
        # one pooled client — avoids a new TCP+TLS handshake per call
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=15,
            follow_redirects=True,
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )
        self._poster_cache: dict[str, str | None] = {}
        self._cache_lock = threading.Lock()
        self._fail_at: dict[str, float] = {}  # key -> monotonic time of last failure

        # last-good result per view/query, so switching tabs repaints instantly
        # from memory while a background fetch brings it up to date, instead of
        # re-showing a loading spinner for data the user already saw
        self._result_cache: dict[str, object] = {}
        self._result_cache_lock = threading.Lock()

    # In-memory cache bound: base64 posters are ~5 KB (w92) to ~50 KB (w342);
    # 1024 entries keeps worst case well under ~50 MB while covering any
    # realistic on-screen set.
    _POSTER_CACHE_MAX = 1024

    def _cache_set(self, key: str, value: str | None) -> None:
        # prefetch_posters calls this from 8 threads — the len check and the
        # eviction must be atomic or eviction races (double-pop, RuntimeError
        # from next(iter(...)) racing an insert)
        with self._cache_lock:
            if len(self._poster_cache) >= self._POSTER_CACHE_MAX:
                # FIFO eviction — evicted images reload from disk cache, not network
                self._poster_cache.pop(next(iter(self._poster_cache)))
            self._poster_cache[key] = value

    def set_base_url(self, base_url: str) -> None:
        """Repoint the client (e.g. phone app connecting to a PC over LAN)."""
        self.base_url = base_url.rstrip("/")
        self._client.close()
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=15,
            follow_redirects=True,
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )
        self._poster_cache.clear()
        self._fail_at.clear()
        with self._result_cache_lock:
            self._result_cache.clear()

    # ---------- per-view result cache (stale-while-revalidate) ----------

    def cache_get(self, key: str):
        """Last-good result for `key`, or None if there isn't one yet."""
        with self._result_cache_lock:
            return self._result_cache.get(key)

    def cache_set(self, key: str, value: object) -> None:
        with self._result_cache_lock:
            self._result_cache[key] = value

    def poster_src(self, url: str | None, size: str | None = None) -> str | None:
        """Route poster URLs through the backend proxy so they always load."""
        if url and url.startswith(_TMDB_PREFIX):
            url = _tmdb_resize(url, size)
            return f"{self.base_url}/tmdb/image/{url[len(_TMDB_PREFIX) :]}"
        return url

    # ---------- image cache (memory -> disk -> network) ----------

    @staticmethod
    def _disk_path(key: str) -> Path:
        return _DISK_CACHE / hashlib.blake2b(key.encode(), digest_size=32).hexdigest()

    def _store(self, key: str, data: bytes) -> str:
        b64 = base64.b64encode(data).decode()
        self._cache_set(key, b64)
        try:
            _DISK_CACHE.mkdir(parents=True, exist_ok=True)
            path = self._disk_path(key)
            tmp = path.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_bytes(data)
            tmp.replace(path)  # atomic: parallel fetchers never mix bytes
        except OSError:
            # cache is best-effort; the image still renders this session
            _log.warning("could not write image disk cache for %s", key, exc_info=True)
        return b64

    def _fetch_b64(self, key: str, request_url: str) -> str | None:
        """Memory -> disk -> network, with a retry backoff on network errors."""
        cached = self._poster_cache.get(key, _MISS)
        if cached is not _MISS:
            return cached
        try:
            b64 = base64.b64encode(self._disk_path(key).read_bytes()).decode()
        except OSError:
            pass  # not on disk yet — fall through to the network
        else:
            self._cache_set(key, b64)
            return b64
        failed_at = self._fail_at.get(key)
        if failed_at is not None and time.monotonic() - failed_at < _FAIL_RETRY_S:
            return None  # endpoint was just failing — don't block every row on it
        try:
            resp = self._client.get(request_url)
        except Exception:
            # transient (endpoint down/slow): back off for _FAIL_RETRY_S so a
            # rebuild doesn't pay a fresh blocking timeout per image, then retry
            _log.warning("image fetch failed for %s", request_url, exc_info=True)
            self._fail_at[key] = time.monotonic()
            return None
        if resp.status_code != 200:
            self._cache_set(key, None)  # negative cache, memory only
            return None
        return self._store(key, resp.content)

    def poster_b64(self, url: str | None, size: str | None = None) -> str | None:
        """Poster bytes as base64, fetched server-side (Python), never by the
        browser — immune to ad blockers, DNS filters and CORS entirely."""
        if not url:
            return None
        url = _tmdb_resize(url, size)
        return self._fetch_b64(url, self.poster_src(url))

    def image_b64(self, path: str | None) -> str | None:
        """Any backend-served image (e.g. /images/<hash> avatars) as base64."""
        if not path:
            return None
        return self._fetch_b64(path, path)

    def prefetch_posters(self, urls: list, size: str | None = None) -> None:
        """Warm the poster cache in parallel before building a batch of rows."""
        missing = [u for u in {_tmdb_resize(u, size) for u in urls if u} if u not in self._poster_cache]
        if not missing:
            return
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(self.poster_b64, missing))

    # ---------- internals ----------

    def _headers(self) -> dict:
        if self.token:
            return {"Authorization": f"Bearer {self.token}"}
        return {}

    def _handle(self, resp: httpx.Response):
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            if isinstance(detail, list):  # pydantic validation errors
                detail = "; ".join(e.get("msg", str(e)) for e in detail)
            raise ApiError(resp.status_code, str(detail))
        if resp.status_code == 204:
            return None
        return resp.json()

    def _request(self, method: str, path: str, **kwargs):
        resp = self._client.request(method, path, headers=self._headers(), **kwargs)
        return self._handle(resp)

    # ---------- auth ----------

    def register(self, username: str, email: str, password: str) -> dict:
        return self._request(
            "POST",
            "/auth/register",
            json={"username": username, "email": email, "password": password},
        )

    def login(self, username: str, password: str) -> None:
        data = self._request(
            "POST",
            "/auth/login",
            data={"username": username, "password": password},
        )
        self.token = data["access_token"]

    def logout(self) -> None:
        self.token = None
        self.user_id = None
        with self._result_cache_lock:
            self._result_cache.clear()
        if self.on_logout:
            self.on_logout()

    def me(self) -> dict:
        data = self._request("GET", "/auth/me")
        self.user_id = data.get("id")
        return data

    def update_profile(
        self,
        username: str | None = None,
        email: str | None = None,
        language: str | None = None,
        avatar_b64: str | None = None,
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
        return self._request("PATCH", "/auth/profile", json=payload)

    def change_password(self, current: str, new: str) -> None:
        self._request(
            "POST",
            "/auth/change_password",
            json={"current_password": current, "new_password": new},
        )

    def delete_account(self) -> None:
        self._request("DELETE", "/auth/me")
        self.logout()

    # ---------- media ----------

    def list_media(
        self,
        media_type: str | None = None,
        status_filter: str | None = None,
        search: str | None = None,
    ) -> list[dict]:
        params = {}
        if media_type:
            params["media_type"] = media_type
        if status_filter:
            params["status_filter"] = status_filter
        if search:
            params["search"] = search
        return self._request("GET", "/media", params=params)

    def tmdb_search(self, query: str, media_type: str) -> list[dict]:
        return self._request("GET", "/tmdb/search", params={"query": query, "media_type": media_type})

    def tmdb_trending(self, media_type: str) -> list[dict]:
        return self._request("GET", "/tmdb/trending", params={"media_type": media_type})

    def tmdb_popular(self, media_type: str) -> list[dict]:
        return self._request("GET", "/tmdb/popular", params={"media_type": media_type})

    def tmdb_details(self, media_type: str, tmdb_id: int) -> dict:
        return self._request("GET", "/tmdb/details", params={"media_type": media_type, "tmdb_id": tmdb_id})

    def stats(self) -> dict:
        return self._request("GET", "/stats")

    def tmdb_credits(self, media_type: str, tmdb_id: int) -> dict:
        return self._request(
            "GET",
            "/tmdb/credits",
            params={"media_type": media_type, "tmdb_id": tmdb_id},
        )

    def upcoming(self, status_filter: str | None = None) -> list[dict]:
        params = {"status_filter": status_filter} if status_filter else None
        return self._request("GET", "/upcoming", params=params, timeout=_LONG_TIMEOUT)

    # ---------- books ----------

    def books_search(self, query: str) -> list[dict]:
        return self._request("GET", "/books/search", params={"query": query})

    def books_trending(self) -> list[dict]:
        return self._request("GET", "/books/trending")

    # ---------- youtube ----------

    def youtube_resolve(self, url: str) -> dict:
        return self._request("GET", "/youtube/resolve", params={"url": url})

    # ---------- tv time import ----------

    def import_tvtime(self, zip_bytes: bytes, filename: str) -> dict:
        resp = self._client.post(
            "/import/tvtime",
            files={"file": (filename, zip_bytes, "application/zip")},
            headers=self._headers(),
            timeout=300,  # big uploads
        )
        return self._handle(resp)

    def import_tvtime_status(self) -> dict:
        return self._request("GET", "/import/tvtime/status")

    def tmdb_season(self, tmdb_id: int, season_number: int) -> list[dict]:
        return self._request(
            "GET",
            "/tmdb/season",
            params={"tmdb_id": tmdb_id, "season_number": season_number},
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

    def title_ratings(self, media_type: str, tmdb_id: int | None, title: str) -> dict:
        params = {"media_type": media_type}
        if tmdb_id:
            params["tmdb_id"] = tmdb_id
        else:
            params["title"] = title
        return self._request("GET", "/media/ratings", params=params)

    # ---------- social ----------

    def search_users(self, q: str) -> list[dict]:
        return self._request("GET", "/users/search", params={"q": q})

    def get_user(self, user_id: int) -> dict:
        return self._request("GET", f"/users/{user_id}")

    def follow(self, user_id: int) -> None:
        self._request("POST", f"/users/{user_id}/follow")

    def unfollow(self, user_id: int) -> None:
        self._request("DELETE", f"/users/{user_id}/follow")

    def following(self, user_id: int) -> list[dict]:
        return self._request("GET", f"/users/{user_id}/following")

    def followers(self, user_id: int) -> list[dict]:
        return self._request("GET", f"/users/{user_id}/followers")

    def user_media(self, user_id: int) -> list[dict]:
        return self._request("GET", f"/users/{user_id}/media")

    def feed(self) -> list[dict]:
        return self._request("GET", "/feed")

    # ---------- comments ----------

    def comments(
        self,
        media_type: str,
        tmdb_id: int | None,
        title: str,
        season: int | None = None,
        episode: int | None = None,
    ) -> list[dict]:
        params = {"media_type": media_type}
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
    ) -> dict:
        payload = {
            "media_type": media_type,
            "text": text,
            "season": season,
            "episode": episode,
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

    def check_notifications_now(self) -> int:
        return self._request("POST", "/notifications/check_now", timeout=_LONG_TIMEOUT)["created"]

    def create_media(self, payload: dict) -> dict:
        return self._request("POST", "/media", json=payload)

    def get_media(self, item_id: int) -> dict:
        return self._request("GET", f"/media/{item_id}")

    def update_media(self, item_id: int, payload: dict) -> dict:
        return self._request("PATCH", f"/media/{item_id}", json=payload)

    def delete_media(self, item_id: int) -> None:
        self._request("DELETE", f"/media/{item_id}")
