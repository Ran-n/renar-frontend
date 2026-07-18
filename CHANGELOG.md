[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/07/09 08:00:53.945793 )
[//]: # (+ Revised: 	2026/07/18 16:51:09.709168 )
[//]: # ( ---------------------------------------------------------------------- )

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.4.0] - 2026-07-18

### Added

- `ApiClient.list_media_keys()`/`get_media_by_tmdb()` (`GET /media/keys`, `GET /media/by_tmdb`)
- Edit profile: username and email each get their own inline save button instead of only
  a combined "Save changes" (`edit_profile_view.py`)

### Fixed

- App icon now switches with system light/dark mode: iOS dark/tinted appearances and
  Android 13+ themed (monochrome) icon were never wired into the launcher-icon build
  config, so the icon stayed static regardless of the phone's theme (`pyproject.toml`,
  new `assets/icon_ios.png`)
- Android 13+ themed icons only render on launchers that implement that API (Pixel,
  OxygenOS, …) — Samsung One UI and Xiaomi MIUI/HyperOS never picked up the fix above.
  Added `flutter_packages/icon_theme_switcher`, a local Flutter plugin that swaps an
  `activity-alias` pair (flat light/dark launcher icons) via `PackageManager`, so the
  icon follows system theme on every launcher
- `icon_theme_switcher` only re-synced the icon on Flutter engine attach (cold launch);
  since `MainActivity` declares `configChanges="...|uiMode"`, Android never recreates
  the activity on a theme change, so the icon never updated after first launch. Now
  also listens for `onConfigurationChanged`, so it re-syncs on every theme toggle,
  foregrounded or backgrounded (actual home-screen refresh still depends on the
  launcher app's own icon-cache rescan, which some OEM launchers throttle)
- `icon_theme_switcher`'s install-time default alias was light; swapped so the dark
  alias starts enabled, matching the app's dark default theme (`AndroidManifest.xml`)
- The app's own default `android:icon` (adaptive icon: pale `icon.png` foreground on a
  white background) is what `PackageInstaller` and the app-info screen show — the
  `icon_theme_switcher` aliases never reach those surfaces. Its background is now
  `#222222` instead of white, so the pre-launch/install icon isn't washed out
  (`adaptive_icon_background` in `pyproject.toml`)
- Disabled register button now renders visually greyed out instead of looking enabled
  (`auth_views.py`)
- Library-key prefetch and stats-ranking fetch failures are now logged instead of being
  silently swallowed (`explore_view.py`, `stats_view.py`)
- `lazy_list.py` no longer aborts an entire batch render when a single row builder raises;
  the failing item is logged and skipped

### Changed

- Home appbar logo enlarged (`logo(28)` → `logo(34)` in `home_view.py`) within its
  existing 56×56 tap target
- `ui.home_button()` (Library, Explore, Upcoming, Stats, Profile) was left at
  `logo(28)`, so the appbar logo was smaller on every tab except Home; matched to
  `logo(34)`
- Project renamed from Xoutaim to Renar: package `xoutaim_frontend` →
  `renar_frontend`, PyPI/project name `xoutaim-frontend` → `renar-frontend`,
  Flet `product` "Xoutaim" → "Renar", and every `XOUTAIM_*` env var (frontend
  port/API URL/build API URL, anti-abuse guard settings) → `RENAR_*`.
  Subdomain decided as `renar.breren.com` (see `docs/backlog.md`, Publishing
  section)
- `explore_view.py`'s "already in my library" check now uses `list_media_keys()` instead
  of fetching the whole library via `list_media()`; `title_view.py`'s detail lookup now
  uses `get_media_by_tmdb()` instead of scanning the whole library for a `tmdb_id` match;
  `home_view.py`'s "continue watching" row now passes `limit=6` — all three needed
  updating once the backend's `list_media` stopped defaulting to unbounded (see
  renar-backend's CHANGELOG)

- Regrouped the flat `src/renar_frontend/` root files and the flat `views/`
  directory into Common-Closure-Principle subpackages (`i18n/`, `branding/`,
  `views/auth/`, `views/home/`, `views/library/`, `views/title/`,
  `views/profile/`, `views/social/`, `views/stats/`, `views/premium/`);
  cross-cutting infra and shared widgets stay at their original root level
  (see `docs/design-decisions.md`)
- Extracted the three near-identical image-picker modules (`poster_picker.py`,
  `backdrop_picker.py`, `episode_still_picker.py`) into a shared
  `views/image_pickers.py` implementation
- Extracted duplicated avatar-display and follow-button logic out of `profile_view.py`,
  `edit_profile_view.py`, `user_profile_view.py`, and `social_view.py` into shared
  `branding.tappable_avatar()` and `views/ui.make_follow_button()` helpers

### Added

- Unit tests for `image_meta.py` and the pan/crop arithmetic in `image_position_dialog.py`

## [0.3.0] - 2026-07-17

### Added

- Welcome onboarding tour (`welcome_view.py`) shown once after first login/registration,
  gated server-side by `has_seen_welcome` so it doesn't reappear on other devices
- Server-side paginated library and following/followers fetches (`limit`/`offset`/
  `favorites_only`); `fill_chunked` gained `load_more`/`suffix` params to support it
- Secret server-address gesture on the login screen (rapid logo taps reveals/hides it)
- Periodic permaban re-sync loop (`anti_abuse.py`): `_sync_loop` re-pulls the backend's
  ban list every `RENAR_ABUSE_SYNC_INTERVAL_SECONDS` (default 3600 s) so a ban recorded
  only on the backend after this process started is picked up without a restart; merge is
  additive-only (permabans never removed, temp-ban expiry takes the later of local vs.
  incoming)
- Invite-only registration gate: `register_view` calls `registration_status()` on load and
  shows an `invite_code` field when `invite_only` is set; the login screen's Register link
  is hidden when `registration_open=false`
- `ApiClient.registration_status()` — unauthenticated `GET /auth/registration-status`,
  used to gate the signup form before the user submits anything
- English (`en`) registered as a first-class language in `translations.py` via an identity
  table (`EN = {key: key …}`) so the fallback locale is swappable rather than implicit
- Four `_sync_once`/merge-semantics tests in `tests/test_anti_abuse.py`: picks up a
  backend-only permaban, never shortens a known temp ban, extends an unknown temp ban,
  tolerates a sync failure without touching existing state

### Changed

- Ranking label and rank-badge lock state now driven by the backend's ranking
  metrics response instead of hardcoded strings
- Flet app org identifier renamed `com.renar` → `com.breren` in `pyproject.toml`
- `ApiClient.register()` now accepts an optional `invite_code` keyword arg, forwarded in
  the JSON body only when set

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
- `RENAR_BUILD_API_URL` (`.env.example`) baked into packaged builds by
  `uv run build`, since packaged builds have no runtime `.env`
- Localization: English, Galego, Português, Español, Esperanto, with a
  language picker in the profile view (`i18n.py`, `translations.py`)
- `uv run app` / `uv run web` launcher entry points that read the serve
  port from `RENAR_FRONTEND_PORT` (`.env`) instead of a random free port
- `.env.example` documenting `RENAR_FRONTEND_PORT` and `RENAR_API_URL`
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
