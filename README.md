[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/07/07 13:28:52.220753 )
[//]: # (+ Revised: 	2026/07/09 08:10:02.558103 )
[//]: # ( ---------------------------------------------------------------------- )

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
- **Upcoming** — countdowns to next episodes and film premieres of tracked titles
- **Stats** — TV Time-style watch time totals, counts, top genres
- **Notifications** — bell with unread badge; alerts when tracked shows air new episodes
- **Import** — bring your history over from a TV Time GDPR export zip
- **Account** — persistent login across restarts, profile editing with avatar,
  theme selection, language selection, change password, delete account
- **Localization** — English, Galego, Português, Español, Esperanto

## Setup (uses [uv](https://docs.astral.sh/uv/))

```powershell
uv sync --extra desktop
cp .env.example .env   # adjust XOUTAIM_FRONTEND_PORT / XOUTAIM_API_URL
```

## Run

```powershell
# Desktop window
uv run app

# Web browser
uv run web

# Point at a different backend (or set XOUTAIM_API_URL in .env)
$env:XOUTAIM_API_URL = "http://192.168.0.50:8000"; uv run app
```

Both entry points read the port from `XOUTAIM_FRONTEND_PORT` (default `8550`,
set via `.env` or the real environment); pass `--port`/`-p` to override.

## Mobile

Test on a phone with the [Flet](https://flet.dev/docs/getting-started/testing-on-android) app,
or build installables:

```powershell
flet build apk    # Android
flet build ipa    # iOS (requires macOS)
```

When testing on a phone, set `XOUTAIM_API_URL` to your PC's LAN IP and add that
origin to the backend's `CORS_ORIGINS`.

## Docs

See [docs/design-decisions.md](docs/design-decisions.md) for the reasoning
behind lazy list loading, the poster caching strategy, app startup order,
navigation and localization design.

## License

[PayBack License (PBL)](LICENSE)
