[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/07/07 13:28:52.220753 )
[//]: # (+ Revised: 	2026/07/17 18:30:12.857160 )
[//]: # ( ---------------------------------------------------------------------- )

# Xoutaim Frontend

Flet app (desktop, web and mobile) for Xoutaim — your personal media tracker (films, TV shows, books, YouTube videos and more).

Requires the [backend](../xoutaim-backend) running (default `http://127.0.0.1:8000`).

> Books and YouTube videos are fully supported by the backend and data model,
> but their tabs/cards are currently hidden in this frontend (scope narrowed
> to tv/movies for now) — see `views/home/explore_view.py`, `views/library/library_view.py`
> and `views/stats/stats_view.py`.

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
- **Home** — "continue watching" screen: a featured hero card for the most
  recent in-progress title (backdrop art, two-ring progress badge for
  season + series progress) and a compact list of everything else in progress;
  progress-style setting (rings / capsule bar / percent) and premium color
  pickers live in a separate style-picker screen
- **Stats** — TV Time-style watch time overview with drill-down detail pages:
  recent activity + streaks + weekday breakdown, full genre breakdown, full
  rating distribution, most-watched shows ranking, and a leaderboard (ranking
  by watch time and other metrics; premium unlocks rank badge on the overview)
- **Notifications** — bell with unread badge; alerts when tracked shows air new episodes
- **Import** — bring your history over from a TV Time GDPR export zip
- **Account** — persistent login across restarts, profile editing with avatar,
  background image, theme selection, language selection, change password,
  delete account
- **Premium** — avatar ring color and username color pickers, verified-badge
  request flow, custom posters/backdrops (TMDB alternate or upload) and
  custom episode stills (TMDB alternate) on owned library entries; progress
  ring accent colors for the Home screen; free accounts see every control
  dimmed and locked with a link to the premium page, the backend is the
  actual enforcement
- **Localization** — English, Galego, Português, Español, Esperanto
- **Onboarding** — a one-time welcome tour shown after first login/registration,
  gated server-side (`has_seen_welcome`) so it doesn't reappear on other devices

## Setup (uses [uv](https://docs.astral.sh/uv/))

```powershell
uv sync --extra desktop
cp .env.example .env   # adjust XOUTAIM_FRONTEND_PORT / XOUTAIM_API_URL
```

`XOUTAIM_BUILD_API_URL` is a separate setting for packaged builds (APK/IPA):
`uv run build` stamps it into the app since packaged builds have no runtime
`.env` — set it to your PC's LAN IP before building an APK for phone testing.

## Run

```powershell
# Desktop window
uv run app

# Web browser (own guarded FastAPI/uvicorn server, not the flet CLI's — see
# XOUTAIM_ABUSE_GUARD_ENABLED and friends in .env.example)
uv run web

# Point at a different backend (or set XOUTAIM_API_URL in .env)
$env:XOUTAIM_API_URL = "http://192.168.0.50:8000"; uv run app
```

Both entry points read the port from `XOUTAIM_FRONTEND_PORT` (default `8550`,
set via `.env` or the real environment); pass `--port`/`-p` to override.

## Mobile

Test on a phone with the [Flet](https://flet.dev/docs/getting-started/testing-on-android) app,
or build installables with `uv run build` (wraps `flet build` — stamps the app
version into the package, clears a stale `build/flutter` template on flet
version bumps, and on Windows re-execs itself with `PYTHONUTF8=1` so Unicode
status glyphs in flet's build output don't crash the console):

```powershell
uv run build apk --split   # Android, one APK per ABI (arm64-v8a is the one to
                            # ship — the unsplit "universal" APK is much bigger)
uv run build ipa           # iOS (requires macOS)
```

Grab the built APK from `build/apk/app-arm64-v8a-release.apk`.

When testing on a phone, set `XOUTAIM_API_URL` to your PC's LAN IP and add that
origin to the backend's `CORS_ORIGINS`.

## Tests

```powershell
uv run pytest
```

Covers the pure modules: locale-table completeness (every `_()` string in
every language, placeholder integrity), the status label/verb mappings,
`ApiClient`'s caching/prefetch helpers, the web server's anti-abuse guard,
the comments widget's thread-flattening logic, and the navigation helpers
(`open_user_profile`, `back_button`). Views are otherwise exercised
manually — see `../manual-checks.md`.

## Docs

See [docs/design-decisions.md](docs/design-decisions.md) for the reasoning
behind lazy list loading, the poster caching strategy, app startup order,
navigation, localization and premium/badge design, and
[docs/backlog.md](docs/backlog.md) for known gaps and follow-ups not yet
scheduled.

## License

[PayBack License (PBL)](LICENSE)
