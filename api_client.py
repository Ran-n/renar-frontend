"""HTTP client for the Xoutaim backend API."""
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
        with httpx.Client(base_url=self.base_url, timeout=15) as client:
            resp = client.request(method, path, headers=self._headers(), **kwargs)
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

    def me(self) -> dict:
        return self._request("GET", "/auth/me")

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

    def create_media(self, payload: dict) -> dict:
        return self._request("POST", "/media", json=payload)

    def update_media(self, item_id: int, payload: dict) -> dict:
        return self._request("PATCH", f"/media/{item_id}", json=payload)

    def delete_media(self, item_id: int) -> None:
        self._request("DELETE", f"/media/{item_id}")
