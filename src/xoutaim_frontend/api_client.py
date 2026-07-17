#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.117216
Revised: 2026/07/17 20:11:30.529830

HTTP client for the Xoutaim backend API.
"""

import base64
import hashlib
import logging
import os
import tempfile
import threading
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version
from pathlib import Path

import httpx

DEFAULT_BASE_URL = "http://127.0.0.1:8000"


@cache  # dist-metadata lookup scans site-packages — do it once, not per render
def frontend_version() -> str:
    """Installed package version; falls back to pyproject.toml when running
    from a source checkout, then to the `_version.py` stamp that
    `launcher.build()` writes into the app dir — packaged builds (APK etc.)
    ship neither dist metadata nor pyproject.toml, only the app dir contents.
    """
    try:
        return _pkg_version("xoutaim-frontend")
    except PackageNotFoundError:
        pass
    pyproject = Path(__file__).resolve().parents[2] / "pyproject.toml"
    try:
        with pyproject.open("rb") as f:
            return tomllib.load(f)["project"]["version"]
    except (OSError, KeyError):
        pass
    try:
        from _version import version

        return version
    except ImportError:
        _log.warning("frontend version unknown: no dist metadata, pyproject.toml or _version.py stamp")
        return "unknown"


@cache  # dist-metadata lookup scans site-packages — do it once, not per render
def configured_base_url() -> str:
    """Backend URL to use when nothing else overrides it: the
    `XOUTAIM_BUILD_API_URL` value `launcher.build()` freezes into
    `_api_url.py` at build time, falling back to DEFAULT_BASE_URL for
    source checkouts that were never built (`uv run app`/`uv run web`).
    """
    try:
        from _api_url import api_url

        return api_url
    except ImportError:
        return DEFAULT_BASE_URL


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
        self.user_id: int | None = None  # populated by me(); scopes per-account shared_preferences keys (e.g. language)
        self.on_logout = None  # optional callback (e.g. clear stored token)
        # one pooled client — avoids a new TCP+TLS handshake per call
        self._client = self._new_client()
        # images get their own pool: a cold-cache poster burst (8 parallel
        # fetches, more chunks queued behind) would otherwise hold every
        # connection and make interactive calls (filter change, navigation)
        # wait seconds for a free slot
        self._img_client = self._new_client()
        self._poster_cache: dict[str, str | None] = {}
        self._cache_lock = threading.Lock()
        self._fail_at: dict[str, float] = {}  # key -> monotonic time of last failure

        # one persistent pool for image prefetching: a burst fires on every
        # scroll chunk and view build, and spinning 8 threads up and down per
        # burst costs more than keeping idle workers parked
        self._prefetch_pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="img-prefetch")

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

    def _new_client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            timeout=15,
            follow_redirects=True,
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )

    def set_base_url(self, base_url: str) -> None:
        """Repoint the client (e.g. phone app connecting to a PC over LAN)."""
        self.base_url = base_url.rstrip("/")
        self._client.close()
        self._img_client.close()
        self._client = self._new_client()
        self._img_client = self._new_client()
        self._poster_cache.clear()
        self._fail_at.clear()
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
            resp = self._img_client.get(request_url)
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

    def _prefetch(self, keys: list, fetch) -> None:
        missing = [k for k in dict.fromkeys(keys) if k and k not in self._poster_cache]
        if not missing:
            return
        # map() consumes the results, so this blocks until the batch is warm
        list(self._prefetch_pool.map(fetch, missing))

    def prefetch_posters(self, urls: list, size: str | None = None) -> None:
        """Warm the poster cache in parallel before building a batch of rows."""
        self._prefetch([_tmdb_resize(u, size) for u in urls if u], self.poster_b64)

    def prefetch_images(self, paths: list) -> None:
        """Warm the cache for backend-served images (avatars) in parallel,
        so lists of users/comments don't fetch each picture sequentially."""
        self._prefetch(list(paths), self.image_b64)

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

    def register(self, username: str, email: str, password: str, invite_code: str | None = None) -> dict:
        payload = {"username": username, "email": email, "password": password}
        if invite_code:
            payload["invite_code"] = invite_code
        return self._request("POST", "/auth/register", json=payload)

    def registration_status(self) -> dict:
        """Unauthenticated: {registration_open, invite_only} — lets the
        signup screen decide whether to show an invite-code field before
        the user submits anything."""
        return self._request("GET", "/auth/registration-status")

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

    def server_info(self) -> dict:
        """Backend version and reachability, from the unauthenticated `GET /`."""
        return self._request("GET", "/")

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
        if has_seen_welcome is not None:
            payload["has_seen_welcome"] = has_seen_welcome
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
        lang: str | None = None,
        favorites_only: bool = False,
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

    def tmdb_credits(self, media_type: str, tmdb_id: int) -> dict:
        return self._request(
            "GET",
            "/tmdb/credits",
            params={"media_type": media_type, "tmdb_id": tmdb_id},
        )

    def upcoming(self, status_filter: str | None = None) -> list[dict]:
        params = {"status_filter": status_filter} if status_filter else {}
        return self._request("GET", "/upcoming", params=params)

    def upcoming_history(
        self, status_filter: str | None = None, before: str | None = None, limit: int = 20
    ) -> list[dict]:
        params: dict = {"limit": limit}
        if status_filter:
            params["status_filter"] = status_filter
        if before:
            params["before"] = before
        return self._request("GET", "/upcoming/history", params=params)

    # ---------- books ----------

    def books_search(self, query: str) -> list[dict]:
        return self._request("GET", "/books/search", params={"query": query})

    def books_trending(self) -> list[dict]:
        return self._request("GET", "/books/trending")

    # ---------- youtube ----------

    def youtube_resolve(self, url: str) -> dict:
        return self._request("GET", "/youtube/resolve", params={"url": url})

    def youtube_search_channels(self, query: str) -> list[dict]:
        return self._request("GET", "/youtube/search_channels", params={"query": query})

    def youtube_trending_channels(self) -> list[dict]:
        return self._request("GET", "/youtube/trending_channels")

    def youtube_channel_videos(self, channel_id: str, page_token: str | None = None) -> dict:
        params = {"channel_id": channel_id}
        if page_token:
            params["page_token"] = page_token
        return self._request("GET", "/youtube/channel_videos", params=params)

    def youtube_video_info(self, url: str) -> dict:
        return self._request("GET", "/youtube/video_info", params={"url": url})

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
        self, ring_color=_UNSET, name_color=_UNSET, home_season_color=_UNSET, home_series_color=_UNSET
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
