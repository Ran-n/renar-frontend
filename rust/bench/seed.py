#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/24 09:41:10.566949
Revised: 2026/12/24 23:00:17.399771

Fills the running bench server (`serve.py`) with one account and its library, through the same API the app uses.

    uv run --project <renar-backend> python seed.py <base url> --password <any> [--ca <ca.pem>]

`RENAR_BENCH_FILMS`, set for the server too, makes the library longer (thousands, to try its scrolling).
Warms every picture and title page the timings open, so no timed run pays for a first fetch on the server.
"""

import argparse
import ssl
from concurrent.futures import ThreadPoolExecutor

import httpx
from catalog import FILMS, SHOWS, name_of

USER = "bench_reader"  # an account of the throwaway schema only
ADDERS = 1 if FILMS <= 50 else 6  # the timings' library is always added in the same order
_FILM_STATUSES = ("completed", "want_to_watch", "completed", "dropped")
_SHOW_STATUSES = ("watching", "completed", "want_to_watch", "paused")


def sign_in(client: httpx.Client, password: str) -> None:
    made = client.post(
        "/auth/register",
        json={
            "username": USER,
            "email": "bench@example.org",
            "password": password,
            "language": "en",
            "accepts_terms": True,
            "turnstile_token": "XXXX.DUMMY.TOKEN.XXXX",  # what Cloudflare's test keys hand out; ignored without --check
        },
    )
    made.raise_for_status()
    client.post(f"/_itest/confirm_email/{USER}").raise_for_status()
    token = client.post("/auth/login", data={"username": USER, "password": password}).raise_for_status().json()
    client.headers["Authorization"] = f"Bearer {token['access_token']}"
    # both apps then open straight on the Library
    client.patch("/auth/profile", json={"has_seen_welcome": True, "home_on_launch": False}).raise_for_status()


def add(client: httpx.Client, index: int) -> dict:
    film = index < FILMS
    kind = "film" if film else "tv_show"
    name = name_of(index)
    rows = (
        client
        .get("/catalog/search", params={"q": name, "type": "film" if film else "series"})
        .raise_for_status()
        .json()
    )
    found = next(r for r in rows if r["title"] == name)
    status = (_FILM_STATUSES if film else _SHOW_STATUSES)[index % 4]
    body = {"media_type": kind, "title_id": found["id"], "status": status, "is_favorite": index % 7 == 0}
    if status == "completed":
        body["rating"] = 50 + index % 50
    return client.post("/media", json=body).raise_for_status().json()


def track(client: httpx.Client, show: dict) -> None:
    """The show the title page is timed on: season 1 watched, comments under it."""
    client.post(
        f"/media/{show['id']}/episodes/bulk",
        json={
            "season": 1,
            "episodes": list(range(1, 11)),
            "watched": True,
        },
    ).raise_for_status()
    for n in range(8):
        client.post(
            "/comments",
            json={
                "media_type": "tv_show",
                "title_id": show["title_id"],
                "text": f"An invented comment, number {n + 1}.",
            },
        ).raise_for_status()


def warm(client: httpx.Client, rows: list[dict]) -> None:
    for row in rows:
        for url in filter(None, (row.get("poster_url"), row.get("backdrop_url"))):
            client.get(url).raise_for_status()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("--password", required=True, help="for the throwaway account it makes")
    parser.add_argument("--ca")
    args = parser.parse_args()
    verify = ssl.create_default_context(cafile=args.ca) if args.ca else True
    with httpx.Client(base_url=args.base, verify=verify, timeout=60) as client:
        sign_in(client, args.password)
        with ThreadPoolExecutor(ADDERS) as pool:
            rows = list(pool.map(lambda i: add(client, i), range(FILMS + SHOWS)))
        show = next(r for r in reversed(rows) if r["media_type"] == "tv_show" and r["status"] == "watching")
        track(client, show)
        page = client.get("/media", params={"limit": 60}).raise_for_status()
        warm(client, page.json())
        print(
            "library:",
            len(rows),
            "| first page:",
            len(page.json()),
            "of",
            page.headers.get("X-Page-Size"),
            "| show:",
            show["id"],
            show["title"],
            "| on top:",
            page.json()[0]["title"],
        )
        print("sample:", page.json()[0])


if __name__ == "__main__":
    main()
