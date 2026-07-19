[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/07/09 08:00:53.945793 )
[//]: # (+ Revised: 	2026/07/19 04:20:26.086729 )
[//]: # ( ---------------------------------------------------------------------- )

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.5.0] - 2026-07-18

### Added

- "About Renar" page (`views/profile/about_view.py`, linked from Profile →
  About): the story behind the name, the mark, and the palette, in every
  supported language; hero logo collapses into the appbar mark on scroll;
  brand-palette swatches show light/dark pairs with correct grounds regardless
  of the current in-app theme
- `image_disk_cache.py` — persistent on-disk poster/avatar cache for
  desktop/mobile; the web build gets this for free from the browser's HTTP
  cache. A bounded 4-worker `ThreadPoolExecutor` and shared `httpx.Client`
  back the cache so a cold grid doesn't open a new TCP+TLS connection per
  image; missed posters are fetched fire-and-forget while the current render
  already shows them over the network
- `drawing_logo()` in `branding/__init__.py` — self-drawing spiral reveal:
  rings appear, the centre dot pops in, the spiral traces out to the tip, then
  holds. Plays once on mount; tap to replay (ignores taps while mid-reveal so
  spamming can't pile up overlapping animations). Used on the login screen
  (replacing the static logo) and the About hero
- `animated_logo()` in `branding/__init__.py` — continuously spinning mark for
  loading states (library overlay, Explore spinner, login/register busy ring,
  `loading_row()`); loops until the control unmounts
- Both animated variants use frame-by-frame PNG playback loaded from packed
  binary assets (`logo_draw_frames_{dark,light}.bin`,
  `logo_spin_frames_{dark,light}.bin`): `[u16 frame count][u32 PNG len][u16
  duration ms][PNG bytes]...`. GIF and WebP both looped indefinitely regardless
  of loop-count encoding; stepping stills under our own control is the only way
  to guarantee "plays once, then stays still"
- `loading-animation.png` — APNG file for the Flet web PWA splash screen
  (browsers sniff the file signature, not the extension, so it plays as a
  spinning mark instead of a static frame)
- `branding-tools/` — offline Python toolchain for regenerating the Renar mark
  as PNG/ICO/SVG/animated-frame assets: `gen_logo.py` (static mark geometry),
  `gen_logo_draw.py` (frame sequence for the self-drawing reveal),
  `gen_logo_spin_frames.py` (spin loop frames), `gen_logo_animated.py` and
  `gen_logo_draw_svg.py` (SVG variants), `logo_video.py` (video export)
- All five locale tables (GL, PT, ES, EO; EN is implicit) updated with the
  full "About Renar" page strings

### Changed

- **Image loading architecture**: `ApiClient.poster_b64()`/`image_b64()` →
  `poster_src()`/`image_src()`. Images now load by URL directly in `ft.Image`
  instead of being fetched server-side (Python), base64-encoded, and inlined
  into the control tree. TMDB posters route through the same-origin
  `/tmdb/image/...` proxy; backend images (`/images/<hash>`) get the base URL
  prefixed. Each `page.update()` for a chunk of rows used to serialize the full
  image bytes as text (~1.2 MB of base64 per 30-row `w342` chunk); with URL
  sources the client fetches and caches images itself. See
  `docs/design-decisions.md` for the full rationale
- `ApiClient` lost its second image-fetch connection pool (`_img_client`), the
  in-memory poster dict (`_poster_cache`), and the prefetch thread pool
  (`_prefetch_pool`); `prefetch_posters()` and `prefetch_images()` removed
  (`api_client.py`)
- `ApiClient.books_search()`/`books_trending()` and the five
  `youtube_*()` methods removed — books and YouTube are no longer exposed in
  this frontend (scope narrowed to films and TV shows)
- `views/lazy_list.fill_chunked()` signature: dropped `api` and `poster_size`
  params; poster prefetching was the only caller-controlled concern and is now
  handled by `image_disk_cache.py` (`lazy_list.py`)
- `views/ui.loading_row()` renders `animated_logo(40)` instead of a
  `ProgressRing`; accepts a `page` arg to pick the light/dark frame set
- `views/ui.poster_image()` passes a URL `src` to `ft.Image`, checks
  `image_disk_cache.cached_path()` for a local file first, and calls
  `warm()` on misses; always returns a `ft.Container` (never a bare
  `ft.Image`) so the themed bgcolor placeholder shows while the image loads
- `views/ui.open_zoom_dialog()` shows the dialog immediately with the URL
  image instead of blocking a background thread to fetch bytes first
- `views/ui.backdrop_banner()` gained `size`/`zoom_size` params so episode
  stills (max `w300`) and backdrops (max `w780`) can each specify their
  valid TMDB bucket
- `branding.avatar()` and `branding.profile_header_stack()` switched from
  `image_b64` to `image_src` (`branding/__init__.py`)
- `branding/brand_flet_web.py`: fixed incorrect mapping that was copying
  `icon-192.png` in place of `loading-animation.png`; the actual APNG file
  is now used
- Explore: Books and YouTube tabs removed; "All" merges film + TV only; search
  hint changed from "Search films, shows & books…" to "Search films & shows…";
  loading spinner replaced with `animated_logo(24)` (`explore_view.py`)
- Explore: `load()` now starts the library-keys fetch concurrently with the
  catalog fetch instead of sequentially before it, removing a full extra round
  trip from every cold Explore visit (`explore_view.py`)
- Login screen: static `logo(96)` replaced with `drawing_logo(96)`; the
  secret-tap gesture moved from the logo to the "Renar" text label (the
  drawing logo needs its tap to replay the reveal) (`auth_views.py`)
- Login and register screens: `ProgressRing` busy indicator replaced with
  `animated_logo(24)` (`auth_views.py`)
- Library loading overlay: `ProgressRing` replaced with `animated_logo(40)`;
  a `_MIN_SPINNER_MS` = 400ms floor prevents the spinner flashing for a single
  frame on fast local responses (`library_view.py`)
- `media_labels.py`: book-specific feed verb overrides (`_BOOK_VERBS`) removed;
  `TYPE_ICONS` entries for `youtube` and `book` removed; `status_verb()` is now
  type-neutral
- All views: `fill_chunked()` calls updated to drop `api`/`poster_size` params;
  `loading_row()` calls updated to pass `page`; `api.prefetch_posters()`/
  `prefetch_images()` call sites removed

### Fixed

- Explore grid cards requested TMDB's `w342` posters (~40 KB) for ~150 px cells
  instead of the closest `w154` bucket (~10 KB) — a 4× reduction in bytes
  fetched per card (`explore_view.py`)
- The "already added" library-keys fetch ran sequentially before the catalog
  fetch on every cold Explore visit; the two now run concurrently, removing a
  full extra round trip from the first visit of a session (`explore_view.py`)
- `loading-animation.png` was never actually served on the Flet web PWA splash:
  `brand_flet_web.py`'s COPIES list was copying `icon-192.png` to that path,
  so the spinner slot showed a static icon instead of the APNG animation
  (`branding/brand_flet_web.py`)

### Removed

- `tests/test_comments_widget.py` — test file deleted (the `comments_widget`
  module and its `CommentsWidget` class are unchanged and still present; this
  test covered the thread-flattening helper which is now tested via
  integration only)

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
