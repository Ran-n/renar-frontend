[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/07/09 08:10:02.006265 )
[//]: # (+ Revised: 	2026/07/09 08:10:02.006265 )
[//]: # ( ---------------------------------------------------------------------- )

# Design decisions

Non-obvious architectural and tuning choices, grouped by area, with the
reasoning behind each so future changes don't accidentally re-break the
original problem. Setup/run/feature docs are in the [top-level README](../README.md).

## Rendering & data loading

### Chunked ("lazy") list rendering instead of rendering everything up front

`views/lazy_list.py` renders `CHUNK_SIZE` (30) rows at a time, warming only
that batch's posters in parallel, and appends the next chunk when the user
scrolls near the bottom (`_PRELOAD_PX` = 900px early, so the next batch is
ready before the user hits the end).

**Why:** a large library rendered and poster-fetched in one pass means a
slow first paint proportional to library size. Chunking bounds first-paint
work to a screenful regardless of how many items the user is tracking.

**Non-obvious edge case handled:** `on_scroll` only fires once the user
actually scrolls, so if the first chunk doesn't overflow the viewport
there'd be no scroll event to trigger loading the rest. `fill_chunked`
works around this by loading chunks synchronously up front until the
estimated content height exceeds the viewport, using a conservative
`_MIN_ROW_PX` (40px) lower bound so it doesn't over-fetch on a tall window.

**Generation counter:** each call to `fill_chunked` bumps a generation
number stored on the column. If the user switches a filter while a
background chunk-append is mid-flight (e.g. seconds into a network call),
the stale thread checks the generation before appending and bails instead
of splicing old-filter rows into the new list.

### Two-tier poster cache: in-memory (per session) + on-disk (per device)

`ApiClient` keeps a bounded in-memory dict (`_POSTER_CACHE_MAX` = 1024
entries, evicted oldest-first) on top of a persistent on-disk cache under
`FLET_APP_STORAGE_TEMP` (the app's private storage on packaged
Android/iOS/desktop builds; system temp dir during `flet run` development).

**Why two tiers:** the disk cache means a library's posters are downloaded
once per *device*, not once per *app launch* — restarting the app doesn't
re-fetch everything. The in-memory tier avoids even a disk read for images
already decoded this session. Failed fetches are remembered with a 60s
retry backoff (`_FAIL_RETRY_S`) rather than either hammering a broken URL
every render or caching the failure forever.

### Requesting TMDB's smallest poster bucket for list rows

`_tmdb_resize()` rewrites poster URLs to request TMDB's `w92` bucket
(~4 KB) instead of the stored `w342` (~40 KB) for the 44×66 thumbnails used
in list rows — roughly a 10x reduction in first-load image traffic. It only
rewrites URLs that are actually posters: TMDB's size buckets differ by image
kind (profile photos and episode stills use a different set entirely), so
blindly requesting a poster-only size for those would 404.

## App structure

### `main.py` does env/logging/branding setup before importing Flet or the views

Environment loading (`.env`), logging configuration, and `flet_web` asset
branding (see below) all happen at module scope in `main.py` before `import
flet` and the view modules. This is why `main.py` has a linter exemption for
`E402` (import not at top of file) in `pyproject.toml`.

**Why:** `flet_web`'s default favicon/PWA icons need to be overwritten in
`site-packages` before Flet's web server starts serving them, and the
random per-process `FLET_SECRET_KEY` (needed for signed upload URLs; see
below) must exist before `ft.app()` is called.

### `launcher.py` bridges `.env`'s port setting to Flet's `--port` flag

The `flet` CLI only accepts a port via `-p`/`--port` — it ignores
`FLET_SERVER_PORT` and any pyproject setting, and picks a random free port
if no flag is given. `uv run app` / `uv run web` (defined in
`[project.scripts]`) load `.env`, then re-invoke `flet run` with
`--port <XOUTAIM_FRONTEND_PORT>` inserted, so the app consistently serves
on a predictable port without every developer needing to remember the flag.

### `flet_web` asset re-branding runs automatically, every start

`brand_flet_web.py` overwrites Flet's default favicon/PWA icons/splash
screen with Xoutaim's own, copying into `flet_web`'s `site-packages`
install. It runs on every app start (idempotently — only writes files that
differ) rather than once at install time.

**Why:** a `flet` package upgrade or a fresh virtualenv would silently
restore the generic Flet logo, since those assets live inside the
dependency's install directory, not the app's own source tree. Running it
on every start means there's no manual "remember to re-brand" step, and a
read-only install (where the copy fails) just falls back to Flet's
defaults instead of crashing.

### Random per-process `FLET_SECRET_KEY`

`main.py` sets `FLET_SECRET_KEY` to a random value once at startup if unset.
Flet's web build signs upload URLs (used for profile picture uploads) with
this key; without it, uploads fail silently.

**Why random-per-process instead of a fixed key:** the same process signs
and verifies its own upload URLs within a single run, so there's no need
for the key to be stable across restarts or shared across processes —
generating it fresh avoids a secret that would otherwise need to be
distributed/rotated for no benefit.

## Navigation

### Manual view-stack management instead of relying on Flet's route history alone

`route_change` in `main.py` distinguishes three cases explicitly: replaying
the same route (e.g. after a `view_pop`-triggered `page.go`), the first
authenticated screen after login (clears history so "back" can't return to
the login screen), and normal forward navigation (push onto the stack).

**Why:** Flet's default view stack doesn't know about the login/logout
boundary — without clearing `page.views` on login, the Android back button
would let a user navigate back into an authenticated session's history
after logging in fresh, or back to a stale login screen after already
being authenticated.

### Double-press-to-exit on Android hardware back

At the root of the view stack, the first back-button press shows a
"press back again to exit" snackbar and starts a 2-second timer instead of
closing the app immediately; a second press within that window exits.

**Why:** matches the platform convention most Android apps follow, and
prevents an accidental single back-press (common when navigating a deep
stack) from exiting the whole app instead of just going up one screen.

## Localization

### English source strings are the translation keys — no key namespace

`i18n.py`'s `tr(page)` returns a function that looks up the literal English
string in the current language's table (`translations.py`); an untranslated
or brand-new string just falls through and displays in English.

**Why:** avoids maintaining a separate symbolic key (`"library.title"`) for
every string on top of the English text itself — the English string *is*
the key, so adding a new UI string never requires touching the translation
tables, and a missing translation degrades gracefully instead of showing a
raw key like `library.title` to the user.

### Language names are never translated

The `LANGUAGES` dict maps each code to its own native name ("Português",
not "Portuguese" translated into the current UI language) — each language
names itself.

**Why:** a language picker showing translated names (e.g. "Portugués" while
the UI is in Spanish) is harder to scan than one where every entry is in
its own script/spelling, which is also the universal convention other apps
follow (a Spanish speaker looks for "Español", not a translation of it).

## Shared UI components

### Cast/crew and guest-star rows share one component

`views/people_row.py` is used by both the title page's cast/crew section
and the episode page's guest-star section, rather than each view
implementing its own horizontally scrolling person-card layout.

**Why:** the layout (photo + name + role, horizontal scroll) is identical
in both places; keeping one implementation means a layout tweak or bug fix
only needs to happen once.

### Comment threads and rating dialogs are shared across title and episode pages

`views/comments_widget.py` and `views/rating_dialog.py` are parameterized by
a scope (media type + tmdb id/title, optionally season/episode) rather than
each page owning its own comment-list or rating-slider implementation.

**Why:** same reasoning as the people row — title-level and episode-level
comments/ratings are the same UI and interaction pattern with a different
scope, not two different features.
