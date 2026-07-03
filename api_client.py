"""HTTP client for the Xoutaim backend API."""
import base64
from concurrent.futures import ThreadPoolExecutor

import httpx

DEFAULT_BASE_URL = "http://127.0.0.1:8000"


class ApiError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"{status_code}: {detail}")


class ApiClient:
    def __init__(self, base_url: str = DEFAULT_BASE_URL):
        self.base_url = base_url.rstrip("/")
        self.token: str | None = None
        self.on_logout = None  # optional callback (e.g. clear stored token)
        # one pooled client — avoids a new TCP+TLS handshake per call
        self._client = httpx.Client(
            base_url=self.base_url, timeout=15, follow_redirects=True,
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )
        self._poster_cache: dict[str, str | None] = {}

    def set_base_url(self, base_url: str) -> None:
        """Repoint the client (e.g. phone app connecting to a PC over LAN)."""
        self.base_url = base_url.rstrip("/")
        self._client.close()
        self._client = httpx.Client(
            base_url=self.base_url, timeout=15, follow_redirects=True,
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )
        self._poster_cache.clear()

    def poster_src(self, url: str | None) -> str | None:
        """Route poster URLs through the backend proxy so they always load."""
        prefix = "https://image.tmdb.org/t/p/"
        if url and url.startswith(prefix):
            return f"{self.base_url}/tmdb/image/{url[len(prefix):]}"
        return url

    def poster_b64(self, url: str | None) -> str | None:
        """Poster bytes as base64, fetched server-side (Python), never by the
        browser — immune to ad blockers, DNS filters and CORS entirely."""
        if not url:
            return None
        cached = self._poster_cache.get(url)
        if cached is not None or url in self._poster_cache:
            return cached
        b64 = None
        try:
            resp = self._client.get(self.poster_src(url))
            if resp.status_code == 200:
                b64 = base64.b64encode(resp.content).decode()
        except Exception:
            pass
        self._poster_cache[url] = b64
        return b64

    def image_b64(self, path: str | None) -> str | None:
        """Any backend-served image (e.g. /images/<hash> avatars) as base64."""
        if not path:
            return None
        if path in self._poster_cache:
            return self._poster_cache[path]
        b64 = None
        try:
            resp = self._client.get(path)
            if resp.status_code == 200:
                b64 = base64.b64encode(resp.content).decode()
        except Exception:
            pass
        self._poster_cache[path] = b64
        return b64

    def prefetch_posters(self, urls: list) -> None:
        """Warm the poster cache in parallel before building a list view."""
        missing = [u for u in set(urls) if u and u not in self._poster_cache]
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
        if self.on_logout:
            self.on_logout()

    def me(self) -> dict:
        return self._request("GET", "/auth/me")

    def update_profile(
        self,
        username: str | None = None,
        email: str | None = None,
        avatar_b64: str | None = None,
    ) -> dict:
        payload = {}
        if username is not None:
            payload["username"] = username
        if email is not None:
            payload["email"] = email
        if avatar_b64 is not None:
            payload["avatar_b64"] = avatar_b64
        return self._request("PATCH", "/auth/profile", json=payload)

    def change_password(self, current: str, new: str) -> None:
        self._request(
            "POST", "/auth/change_password",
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
        return self._request(
            "GET", "/tmdb/search", params={"query": query, "media_type": media_type}
        )

    def tmdb_trending(self, media_type: str) -> list[dict]:
        return self._request("GET", "/tmdb/trending", params={"media_type": media_type})

    def tmdb_popular(self, media_type: str) -> list[dict]:
        return self._request("GET", "/tmdb/popular", params={"media_type": media_type})

    def tmdb_details(self, media_type: str, tmdb_id: int) -> dict:
        return self._request(
            "GET", "/tmdb/details", params={"media_type": media_type, "tmdb_id": tmdb_id}
        )

    def stats(self) -> dict:
        return self._request("GET", "/stats")

    def tmdb_credits(self, media_type: str, tmdb_id: int) -> dict:
        return self._request(
            "GET", "/tmdb/credits",
            params={"media_type": media_type, "tmdb_id": tmdb_id},
        )

    def upcoming(self) -> list[dict]:
        return self._request("GET", "/upcoming")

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
            "GET", "/tmdb/season",
            params={"tmdb_id": tmdb_id, "season_number": season_number},
        )

    # ---------- episodes ----------

    def list_episodes(self, item_id: int) -> dict:
        return self._request("GET", f"/media/{item_id}/episodes")

    def set_episode(
        self, item_id: int, season: int, episode: int,
        watched: bool = True, rating: int | None = None,
    ) -> dict:
        return self._request(
            "PUT", f"/media/{item_id}/episodes/{season}/{episode}",
            json={"watched": watched, "rating": rating},
        )

    def bulk_episodes(
        self, item_id: int, season: int, episodes: list[int], watched: bool = True
    ) -> dict:
        return self._request(
            "POST", f"/media/{item_id}/episodes/bulk",
            json={"season": season, "episodes": episodes, "watched": watched},
        )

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

    def comments(self, media_type: str, tmdb_id: int | None, title: str) -> list[dict]:
        params = {"media_type": media_type}
        if tmdb_id:
            params["tmdb_id"] = tmdb_id
        else:
            params["title"] = title
        return self._request("GET", "/comments", params=params)

    def post_comment(
        self, media_type: str, tmdb_id: int | None, title: str, text: str
    ) -> dict:
        payload = {"media_type": media_type, "text": text}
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
        return self._request(
            "GET", "/notifications", params={"unread_only": unread_only}
        )

    def unread_count(self) -> int:
        return self._request("GET", "/notifications/unread_count")["count"]

    def mark_notification_read(self, notification_id: int) -> None:
        self._request("POST", f"/notifications/{notification_id}/read")

    def mark_all_notifications_read(self) -> None:
        self._request("POST", "/notifications/read_all")

    def delete_notification(self, notification_id: int) -> None:
        self._request("DELETE", f"/notifications/{notification_id}")

    def check_notifications_now(self) -> int:
        return self._request("POST", "/notifications/check_now")["created"]

    def create_media(self, payload: dict) -> dict:
        return self._request("POST", "/media", json=payload)

    def get_media(self, item_id: int) -> dict:
        return self._request("GET", f"/media/{item_id}")

    def update_media(self, item_id: int, payload: dict) -> dict:
        return self._request("PATCH", f"/media/{item_id}", json=payload)

    def delete_media(self, item_id: int) -> None:
        self._request("DELETE", f"/media/{item_id}")
