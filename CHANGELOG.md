[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/07/09 08:00:53.945793 )
[//]: # (+ Revised: 	2026/07/16 09:54:35.477528 )
[//]: # ( ---------------------------------------------------------------------- )

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Welcome onboarding tour (`welcome_view.py`) shown once after first login/registration,
  gated server-side by `has_seen_welcome` so it doesn't reappear on other devices
- Server-side paginated library and following/followers fetches (`limit`/`offset`/
  `favorites_only`); `fill_chunked` gained `load_more`/`suffix` params to support it
- Secret server-address gesture on the login screen (rapid logo taps reveals/hides it)

### Changed

- Ranking label and rank-badge lock state now driven by the backend's ranking
  metrics response instead of hardcoded strings

## [0.2.0] - 2026-07-15

### Added

- Home view: "continue watching" hero card + list, progress ring/capsule/percent
  style picker with premium color pickers
- Premium page: avatar ring / username color pickers, verified-badge request,
  profile background upload; poster/backdrop/episode-still pickers (TMDB
  alternate or upload, premium-gated) with drag-to-crop positioning
- Stats split into overview + detail pages (activity, genres, ratings, shows,
  ranking leaderboard) backed by `stats_shared.py`
- Own guarded web server (`anti_abuse.py` + `serve_web.py`, `uv run web`)
  replacing `flet run --web`: honeypot permaban, flood strikes forwarded to
  the backend's `/svc/bans` and `/svc/strikes`
- Full test suite under `tests/` (translations, media labels, `ApiClient`
  caching, anti-abuse guard, comment thread flattening, navigation helpers)
- `XOUTAIM_BUILD_API_URL` (`.env.example`) baked into packaged builds by
  `uv run build`, since packaged builds have no runtime `.env`
- Localization: English, Galego, Português, Español, Esperanto, with a
  language picker in the profile view (`i18n.py`, `translations.py`)
- `uv run app` / `uv run web` launcher entry points that read the serve
  port from `XOUTAIM_FRONTEND_PORT` (`.env`) instead of a random free port
- `.env.example` documenting `XOUTAIM_FRONTEND_PORT` and `XOUTAIM_API_URL`
- Episode detail page (still image, synopsis, guest cast, comments),
  browsable even for shows not yet in the library
- Shared comment threads (title and episode pages) with likes
- Shared 1-10 slider rating dialog for shows/films and individual episodes
- Chunked/lazy list rendering so posters load on scroll instead of all at
  once on first paint
- Shared horizontally scrolling cast/crew and guest-star row component
- Shared status filter chip bar (library and upcoming views)
- On-disk poster/avatar cache (`api_client.py`), so a cold start no longer
  re-downloads images already fetched in a previous run
- Bulk episode watched/unwatched toggling and rewatch tracking, per-title
  and per-episode ratings, and comment thread endpoints in `ApiClient`

### Changed

- Migrated Flet 0.28.3 → 0.85.3 (async `SharedPreferences`,
  `show_dialog`/`pop_dialog`, `Padding`/`Alignment` renames)
- Reworked library, title, episode, stats, social, and profile views to
  share the new UI components instead of duplicating layout code
