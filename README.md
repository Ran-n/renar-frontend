# Xoutaim Frontend

Flet app (desktop, web and mobile) for Xoutaim — save and track films, TV shows, books and YouTube videos.

Requires the [backend](../xoutaim-backend) running (default `http://127.0.0.1:8000`).

## Features

- **Library** — watch status, per-episode season tracking with checkboxes,
  favorites, posters, search and type filters
- **Explore** — TMDB trending/popular feeds and search for films/shows, Open Library
  trending/search for books, one-tap add
- **Social** — activity feed, find & follow users, view their profiles/libraries,
  comments with likes on every title
- **Ratings** — grade shows/films 1-10, rate individual episodes; shows get a
  combined score (average of your overall grade and your episode average)
- **Stats** — TV Time-style watch time totals, counts, top genres
- **Notifications** — bell with unread badge; alerts when tracked shows air new episodes
- **Account** — persistent login across restarts, change password, delete account

## Setup (uses [uv](https://docs.astral.sh/uv/))

```powershell
uv venv .venv
uv pip install -r requirements.txt
```

## Run

```powershell
# Desktop window
uv run flet run main.py

# Web browser
uv run flet run --web --port 8550 main.py

# Point at a different backend
$env:XOUTAIM_API_URL = "http://192.168.0.50:8000"; uv run flet run main.py
```

## Mobile

Test on a phone with the [Flet](https://flet.dev/docs/getting-started/testing-on-android) app,
or build installables:

```powershell
flet build apk    # Android
flet build ipa    # iOS (requires macOS)
```

When testing on a phone, set `XOUTAIM_API_URL` to your PC's LAN IP and add that
origin to the backend's `CORS_ORIGINS`.
