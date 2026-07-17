[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/07/10 13:55:42.679485 )
[//]: # (+ Revised: 	2026/07/17 19:31:12.120903 )
[//]: # ( ---------------------------------------------------------------------- )

# Backlog

Known gaps and follow-ups, not yet scheduled. Some entries are the frontend
half of a gap tracked in xoutaim-backend's `docs/backlog.md`.

## Performance / responsiveness

- **Make the app snappier; find and fix perceived delays.** Several
  interactions feel sluggish — view switches, opening title/episode pages,
  and anything that blocks on an API round trip before rendering. Audit
  where the UI waits synchronously on `api_client` calls, show cached or
  skeleton content immediately and fill in data as it arrives, batch or
  parallelize per-item requests (e.g. one request per row/poster), and
  cache images and rarely-changing lookups client-side. Backend-side
  latency has its own entry in xoutaim-backend's `docs/backlog.md`.

  **Done:** the backend's `list_media` no longer returns the caller's whole
  library unbounded by default (see xoutaim-backend's `docs/backlog.md`).
  Fixing that required updating three frontend call sites that relied on
  the old unbounded default:
  - `explore_view.py`'s "already in my library" icon check now calls the
    new `api.list_media_keys()` (`GET /media/keys`) instead of
    `api.list_media()` — same full-library coverage, much smaller payload.
  - `title_view.py`'s `load()` now calls `api.get_media_by_tmdb(media_type,
    tmdb_id)` (`GET /media/by_tmdb`) instead of fetching the whole library
    and scanning it for a `tmdb_id` match.
  - `home_view.py`'s "continue watching" row now passes `limit=6` (the most
    it ever renders) to `list_media(status_filter="watching")` instead of
    letting the default hand back everything.

  `library_view.py` already paginated (`_PAGE_SIZE = 60`, matches the
  backend's new default) and needed no change. The rest of this item —
  skeleton/cached-first rendering, request batching, image caching — is
  still open.

## Next iteration: new trackable media types

- **Concerts and live events.** Track attendance at concerts/gigs,
  including multi-act events (festivals, package tours) with their own
  lineup. Doesn't fit the existing movie/series/book model: no TMDB id,
  no episodes/seasons, and status should be "attending/attended" rather
  than a watch/read status; needs venue + date fields instead of a
  release date. Candidate data source: **Ticketmaster Discovery API**
  (free self-serve key, 2 req/s / 5000 req/day, covers event/venue/date/
  lineup search) — see https://developer.ticketmaster.com/products-and-docs/apis/discovery-api/v2/.
  Songkick has richer gigography data but no longer issues hobbyist API
  keys (partnership/license fee required as of 2026). Setlist.fm has a
  free API but is post-hoc (setlists after the show) — useful as a
  secondary source once an event is marked attended, not for discovery.
  Bandsintown API keys are scoped per-artist, not usable as a general
  search API.

- **Museums and works of art.** Track visits to museums/exhibitions and
  individual works of art seen. Similar shape problem to concerts: no
  TMDB id, no episodes, a work of art may not have a fixed "release
  date" (e.g. undated or centuries-old pieces), and a museum visit may
  cover many works at once (visit-level vs. work-level tracking need to
  be reconciled). Needs its own data source for artwork/exhibition
  metadata (e.g. Wikidata/Wikimedia Commons structured data, or a
  museum-specific API such as the Rijksmuseum, Met, or Art Institute of
  Chicago APIs) — not yet researched in depth.

- **Monuments, landmarks, and cities visited.** Track travel-style
  "been there" items — monuments, landmarks, cities/places visited —
  same shape problem again: no TMDB id, no release date, and place-level
  data spans a huge range of granularity (a city vs. a single monument
  within it). Candidate data sources: Wikidata/Wikipedia (structured
  place data, coordinates, images) or OpenStreetMap/Nominatim for
  landmark lookup; not yet researched in depth.

## Features

- **Ranking view only has one metric to show; no badges yet.** UI half of
  the backend entry in xoutaim-backend's `docs/backlog.md`.
  `views/ranking_view.py` already renders whatever leaderboards
  `/stats/ranking/metrics` returns (a tab strip appears once there's more
  than one), so no frontend rework is needed to show additional
  time-based rankings (shows vs. movies, per-show, per-franchise, per-
  genre) once the backend adds them. A TV Time-style unlockable
  **badge/achievement shelf** is a separate, currently nonexistent UI
  surface — distinct from the existing single premium/verified badge
  rendered via `branding.py`'s `badge_icon()`/`premium_icon()` — blocked
  on the backend's `Achievement`/unlock data model landing first.

## Admin / operations

- **No admin panel for the frontend surface itself.** xoutaim-backend has
  an admin panel (`routers/admin.py`) with a Site Settings page for
  runtime toggles (e.g. `bans_check_enabled`, `episode_check_enabled`,
  `film_check_enabled`), but xoutaim-frontend has nothing equivalent —
  its own runtime knobs (`anti_abuse.py`'s `XOUTAIM_ABUSE_GUARD_ENABLED`,
  `XOUTAIM_ABUSE_SYNC_INTERVAL_SECONDS`, rate/flood/ban thresholds) are
  env-var-only, requiring a restart to change. Came up when considering
  whether to toggle the frontend's hourly ban-list sync loop
  (`AbuseGuardMiddleware._sync_loop`) from the backend's admin page —
  decided against reaching across process boundaries for that (backend
  admin shouldn't own behavior it doesn't run), which leaves no live
  toggle for frontend-only settings today. Would need its own settings
  store (this process has no DB of its own, per `anti_abuse.py`'s module
  docstring) and its own protected admin surface.

## Login / register screen (`views/auth_views.py`)

- **Registration needs an email-confirmation code step.** UI half of the
  backend entry in xoutaim-backend's `docs/backlog.md`: today
  `auth_views.py`'s register flow creates the account directly with no
  verification step. Once the backend sends a one-time code to the
  registering email, the frontend needs a new screen/step after register
  submission that prompts for that code, calls the new verify endpoint,
  and handles wrong-code/expired-code/resend cases — plus probably a
  "pending verification" state if unconfirmed accounts are login-blocked.
  Blocked on the backend's email-sending + verification-endpoint work
  landing first.

- **Registration needs a phone number field and confirmation code step.**
  UI half of the backend entry in xoutaim-backend's `docs/backlog.md`:
  there's no phone number field in the register form at all today. Once
  the backend supports it, the frontend needs a phone input (with
  country-code handling) on the register screen and the same kind of
  code-entry step as email confirmation, for whichever SMS-verification
  flow the backend ends up with. Blocked on the backend's phone field +
  SMS-sending + verification-endpoint work landing first, and on the open
  question there of whether phone confirmation is required or optional.

## TV Time import (`views/import_view.py`)

- **A lost/failed import is rendered as success.** `poll_status()`
  ([import_view.py:30](../src/xoutaim_frontend/views/import_view.py#L30))
  treats any `finished: true` status with no `error` as a completed import
  and shows "Import complete ✓". If the backend process restarts mid-import,
  `/import/tvtime/status` falls back to `{"stage": "Never run", "finished":
  true}` (no error, no summary) — which renders as success with all-zero
  counts instead of prompting the user to retry. Needs the backend to
  distinguish "never run" from "lost mid-run" (see corresponding backend
  backlog entry) before this can be fixed correctly on this side.

## Publishing (app stores, web, going public)

Not yet scheduled. General launch prep (HTTPS, privacy policy, payments,
hosting) is tracked in xoutaim-backend's `docs/backlog.md`; this is the
store-packaging half. Domain (`breren.com`) is registered; this app's
subdomain isn't picked yet since the app is being renamed away from
"xoutaim".

- **Android release build/signing not set up.** Google Play wants an
  `.aab`, not the `.apk` used for ad-hoc distribution today (see the
  Flet-split-APK staleness note in project memory). Needs `flet build
  appbundle` wired with a real upload keystore, generated once and stored
  safely — losing it blocks future updates to the same listing. Google
  Play Console account ($25 one-time) not created yet.

- **iOS build has no verified path.** `flet build ipa` needs Xcode, i.e.
  macOS (or a macOS CI runner like Codemagic/GitHub Actions) — not
  confirmed available. Apple Developer Program account ($99/yr) not
  created yet. Worth confirming a build path exists before assuming an
  App Store release is scoped the same as the Android one.

- **Web build isn't hosted anywhere yet.** `flet-web` is already wired for
  local `flet run --web`/`serve_web.py` (see the dependency-group comment
  in `pyproject.toml:24-32`), but `flet build web` output has never been
  deployed. Needs a static host behind the app's future subdomain on
  `breren.com` (e.g. `app.<subdomain>.breren.com`) pointed at the
  production backend, not localhost — blocked on the subdomain name
  (pending the app rename) and the HTTPS item in the backend backlog.

- **No store listing assets exist.** Icon, feature graphic, phone/tablet
  screenshots, short/long descriptions, and Google's content-rating
  questionnaire are all unstarted for both stores.
