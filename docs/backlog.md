[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/07/10 13:55:42.679485 )
[//]: # (+ Revised: 	2026/07/30 18:05:37.656616 )
[//]: # ( ---------------------------------------------------------------------- )

# Backlog

Known gaps and follow-ups, not yet scheduled. Some entries are the frontend
half of a gap tracked in renar-backend's `docs/backlog.md`.

## Flagged during 2026-07-21 full sweep, not fixed (owner decision needed)

- **`image_disk_cache.py` uses SHA-256, not blake3, for local cache
  filenames.** See renar-backend's `docs/design-decisions.md` ("Frontend
  disk cache keys: SHA-256 of the URL, not the server's blake3 hash") for
  the full reasoning — left as SHA-256 because `blake3` has no published
  PyPI wheels for the Android/iOS targets this app ships to, and the
  algorithm choice has no correctness/performance impact either way (this
  is a cache-key derivation, not a security-sensitive hash).

## Flagged during 2026-07-30 full sweep, not fixed (owner decision needed)

- **`title_view.py`'s `mark_whole_show` has no per-season failure
  accounting.** `do_mark()` calls `api.bulk_episodes()` once per season with
  no per-season try/except; if one season's call raises, the remaining
  seasons are never processed, and `run_action`'s error surface doesn't
  say which seasons made it and which didn't. Fixing it needs restructuring
  the loop into a per-season result accumulator, the same shape
  `mark_earlier_gap`/`mark_later_gap` already use.

- **Rapid double-tap on a comment's like/dislike can desync the local
  count from the server.** If both taps dispatch before either `on_liked`
  callback fires, both requests go out; the server itself is idempotent,
  but the second local callback flips the displayed count back, so the
  UI can end up showing "not liked" while the server has it recorded as
  liked. Bounded (no crash, corrects on next reload), but not actually
  fixed.

- **`confirm_email_view.py`'s `login_reminder`/`login_blocked` "days left"
  copy always shows the full grace period, never the actual remaining
  days.** `_GRACE_DAYS` is a frontend constant; `/auth/me` doesn't return
  how many of the grace period's days are actually left for a given
  account, so the message reads "you have 7 days left" even on day 6.
  Needs a `grace_days_remaining`-style field added to the backend's `/me`
  response before the frontend can show the real number.

## Performance / responsiveness

- **Make the app snappier; find and fix perceived delays.** Several
  interactions feel sluggish — view switches, opening title/episode pages,
  and anything that blocks on an API round trip before rendering. Audit
  where the UI waits synchronously on `api_client` calls, show cached or
  skeleton content immediately and fill in data as it arrives, batch or
  parallelize per-item requests (e.g. one request per row/poster), and
  cache images and rarely-changing lookups client-side. Backend-side
  latency has its own entry in renar-backend's `docs/backlog.md`.

  **Done:** the backend's `list_media` no longer returns the caller's whole
  library unbounded by default (see renar-backend's `docs/backlog.md`).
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

  **Also done:** several per-item actions that used to trigger a second
  full list refetch now repaint locally from the mutating call's own
  response instead. `library_view.py`'s status change/favorite/remove/
  watch-next actions, `notifications_view.py`'s mark-read/delete/mark-all/
  delete-all, `comments_widget.py`'s like/dislike/report toggle, and
  `title_view.py`'s single-episode `toggle`/`rate` (via the new
  `apply_item_status` helper, replacing a `GET /media/{id}` round trip)
  all update their already-rendered in-memory list and re-render from that
  instead of re-querying the server. Bulk operations (`mark_all`, `mark_
  whole_show`, `mark_earlier_gap`/`mark_later_gap`) still use the old
  `refresh_item_status()` full refetch, since no single API response covers
  a multi-episode change.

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

## Multi-session sync

- **Fixed — account settings now push live to every open session, instead
  of relying on the receiving session to notice on its own.** Started as a
  report that a language change on the phone wasn't reaching an open
  desktop session at all. Root cause: the only cross-session refresh was
  `refresh_lang_on_resume`, gated solely on `AppLifecycleState.RESUME` —
  reliable on mobile (backgrounding/foregrounding) but not on desktop
  window managers on refocus, so a desktop session could go its whole
  lifetime without a single RESUME firing. (The earlier "tapping Stats
  fixed it" report was coincidental: refocusing the desktop window is what
  generated the RESUME event; the Stats tap just happened right after.)

  A first pass added a throttled poll on every navigation as a desktop
  fallback, but the owner wanted real push, not "eventually, on next
  screen change." Final design: the backend (`renar-backend`'s new
  `routers/events.py` + `events.py`) exposes `GET /events`, a
  Server-Sent-Events stream per session, and `PATCH /auth/profile` /
  `PATCH /premium/style` publish a `settings_changed` event to it after
  committing. `main.py`'s `listen_for_events()` keeps one such stream open
  per session and reacts within about a second — no navigation or resume
  needed. The RESUME trigger and the throttled per-navigation poll both
  stay in place as fallbacks for when the stream itself is down. Covers
  language, theme, show_original_titles, home_hero_enabled,
  home_progress_style, episode_label_style, avatar, background, and the
  premium style picker's colors (ring/name/season/series/status) — not
  general data (watch status, library, comments, notifications), which is
  a separate, unaddressed problem. See `docs/design-decisions.md`'s
  "Account settings sync across open sessions" entry for the full design
  and why SSE rather than a WebSocket (Android/iOS wheel availability).

## Startup / loading screen

- **Implemented splash doesn't match the designed artifact.** The
  black-screen fix (native splash hand-off to `branding.pulsing_logo()` +
  progress bar in `main.py`) was implemented from the artifact mockup at
  https://claude.ai/code/artifact/d9abc1de-dd23-4681-9738-b2275cbf6853, but
  the shipped result diverges from what was designed there — owner flagged
  it doesn't look like the artifact. Needs a side-by-side review of the
  artifact vs. the running app to pin down what's actually off (layout,
  spacing, bar behavior, logo sizing, timing) before deciding on a fix.

## Bugs

- **Users can mark future (unaired) episodes as watched.** No guard exists
  for episodes whose `air_date` is in the future. Touch points:
  `title_view.py` — `episode_row()` checkmark and `toggle()` (disable/skip
  when `air_date > today`); `mark_all()` and `mark_whole_show()` must skip
  future-dated episodes; `episode_view.py` — `toggle()`, `check_btn`, and
  `mark_earlier_gap()` / `mark_later_gap()` must not include them. Disabled
  state must be visually distinct (greyed) with an explanatory tooltip
  ("Airs on DD/MM/YYYY"). Backend enforces this independently — see
  `renar-backend/BACKLOG.md`.

- **A show fully caught up with aired episodes still appears in "Watch
  Next".** If all aired episodes are checked, the show should leave the
  "Continue Watching" list and only re-enter once a new episode actually
  airs (even if future episodes are scheduled). Fix is primarily backend-
  side (`list_media` query exclusion); no frontend logic change beyond
  consuming the corrected response. See `renar-backend/BACKLOG.md`.

- **New aired episodes should rank #2 in "Watch Next"** (immediately below
  the most recently actively-watched title). Depends on the fully-caught-up
  bug above being fixed first; ordering is controlled by the backend's
  `list_media` query — no frontend ordering change needed. See
  `renar-backend/BACKLOG.md`.

- **Explore/Trending "added" state goes stale after navigating away and
  back.** `explore_view.py` — `_load_keys()` populates `state["library_keys"]`
  once and sets `library_keys_loaded = True`; that flag is never reset on
  re-entry, so additions made on the title page aren't reflected. Fix:
  reset `library_keys_loaded` (or re-trigger `_load_keys()`) on every
  re-entry into Explore, or invalidate the key set whenever a library
  add/remove happens. Also reported on a fresh load (no prior navigation
  away/back): items already in the library show the unadded "+" state —
  possibly a race between card render and the async key fetch, or a key-
  format mismatch between `api.list_media_keys()` and `result_card()`'s
  lookup. Needs separate investigation.

- **Card titles get cut off / truncated.** Home screen hero/continuing cards:
  title text runs past the card's right edge and gets hard-clipped mid-word
  instead of wrapping or ellipsizing. Decide fix: multi-line wrap, font-size
  reduction, wider card, or ellipsis truncation. Not yet scoped.

- **Same truncation on Explore search results.** Explore result cards
  already ellipsize ("In the Tall Grass Countr…") rather than hard-clip,
  but the fix should be consistent across both card styles.

- **Some items show no poster at all.** In Explore search results, some
  entries render a broken-image placeholder even though title/rating/"+"
  all render fine. Needs investigation: missing poster URL from the API, a
  failed image fetch, or no configured fallback image for that state.

- **Tap-to-zoom poster/backdrop popup padded itself out with empty
  bands — fixed.** Reported as the popup window growing bigger with visible
  bands around the image that weren't part of it. Root cause:
  `open_zoom_dialog` (`views/ui.py`) forced the image into a fixed-size box
  guessed from the caller (16:9 for backdrops, a hardcoded 2:3 for posters)
  with `BoxFit.CONTAIN` — any real TMDB image whose actual aspect ratio
  didn't match that guess got letterboxed, with the gap filled by the box's
  own themed background color. Fix: the dialog no longer forces a height:
  only `width` is fixed and the `Image`'s height is left to Flet, so it
  renders at the image's real aspect ratio and the dialog hugs it exactly,
  with no leftover bands. `open_zoom_dialog`'s now-unused `height` parameter
  was removed along with the one caller that passed it
  (`title_view.py`'s `open_poster_zoom`).

- **Changing a poster/backdrop gave no visible feedback while the change was
  applying, and the current image wasn't marked as selected — fixed.** In
  the "Change poster"/"Change backdrop"/"Change episode still" picker
  (`open_alternate_image_picker` in `views/ui.py`, opened via
  `image_pickers.py`): the alternates grid now takes a `current_url` param
  and marks the matching tile with a primary-color border + check-circle
  badge, disabling its own tap (already the active choice). Tapping any
  other alternate, upload, or restore now dims the whole grid under the
  brand spinner (`loading_row()` — not a generic `ProgressRing`, matching
  every other loading state in the app) and disables every button/tile for
  the duration of the request, instead of relying solely on the
  easy-to-miss "Applying…" status line.

  Making the "current" match actually fire needed a **renar-backend**
  change, not just a frontend one: `item["custom_poster_url"]`/
  `custom_backdrop_url` point at the backend's own re-hosted,
  content-addressed copy (`/images/<hash>`), which has no relationship to
  the TMDB CDN URL (`https://image.tmdb.org/t/p/...`) the alternates grid
  compares against — direct string equality could never match, so the
  first version of this fix silently never highlighted anything. Fixed by
  adding `Image.source_url` (renar-backend, migration `40c05acfeddb`):
  `image_row_for()` now records the TMDB URL an alternate was downloaded
  from (uploads still have none), and `LibraryEntry` exposes it back out as
  `custom_poster_source_url`/`custom_backdrop_source_url`
  (`EpisodeCustomStill`'s equivalent rides along on `list_episodes`'
  `custom_stills[].still_source_url`) — see renar-backend's
  `docs/backlog.md`/CHANGELOG for the backend side. The frontend now
  compares against *_source_url, not the re-hosted path.

  Two follow-up rounds after the initial fix, both owner-reported against
  the live app:

  - **Contrast:** a same-hue primary-color border around the current tile
    was invisible against a matching poster background (reported: a gold/
    yellow poster). Replaced with a solid primary-color mat behind the
    image (eats into the tile's own box rather than growing it, so the grid
    stays aligned) and an opaque white backing circle behind the check
    badge — visible regardless of the photo's own colors.
  - **Default pick, and pre-existing custom picks:** `current_url` now
    falls back to the item's actual on-screen poster/backdrop/still URL
    when there's no custom override, so the *default* TMDB image
    highlights too (not just a previously-chosen alternate) — matching is
    also now by TMDB filename rather than the full URL, since a default
    episode still is served at `w300` while this picker's own alternates
    are `original`; comparing full URLs would've silently never matched
    there even with a real source_url recorded. Separately, a **custom**
    pick made *before* this feature existed has `source_url = NULL` with
    no way to recover which TMDB URL it came from — reported as "doesn't
    work for [an item] I edited before this change." Re-picking the same
    alternate doesn't fix it on its own either: dedup finds the existing
    (pre-fix) image row by content hash and returns early, never touching
    its `source_url` — see renar-backend's `docs/design-decisions.md`
    ("`images.source_url`: a best-effort provenance hint") for the
    backfill-on-dedup-hit fix that makes re-picking work. Bottom line for
    any custom pick made before this feature shipped: open the picker and
    tap the alternate again once — the highlight then works on every
    reopen after that.

## Features

- **Ranking view only has one metric to show; no badges yet.** UI half of
  the backend entry in renar-backend's `docs/backlog.md`.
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

- **No admin panel for the frontend surface itself.** renar-backend has
  an admin panel (`routers/admin.py`) with a Site Settings page for
  runtime toggles (e.g. `bans_check_enabled`, `episode_check_enabled`,
  `film_check_enabled`), but renar-frontend has nothing equivalent —
  its own runtime knobs (`anti_abuse.py`'s `RENAR_ABUSE_GUARD_ENABLED`,
  `RENAR_ABUSE_SYNC_INTERVAL_SECONDS`, rate/flood/ban thresholds) are
  env-var-only, requiring a restart to change. Came up when considering
  whether to toggle the frontend's hourly ban-list sync loop
  (`AbuseGuardMiddleware._sync_loop`) from the backend's admin page —
  decided against reaching across process boundaries for that (backend
  admin shouldn't own behavior it doesn't run), which leaves no live
  toggle for frontend-only settings today. Would need its own settings
  store (this process has no DB of its own, per `anti_abuse.py`'s module
  docstring) and its own protected admin surface.

## Login / register screen (`views/auth/auth_views.py`)

- **Registration needs an email-confirmation code step — done.** New
  `views/auth/confirm_email_view.py` (route `/confirm-email`): reached from
  `register_view` right after account creation, from `login_view` when
  `/auth/login` 403s with `email_not_confirmed` (grace period expired), and
  from `main.py`'s session-restore when a restored token belongs to a
  still-unconfirmed account. The first two are credential-based
  (username + password, since an account past its grace period has no
  token to authenticate with); session-restore already holds a valid token,
  so the view switches to bearer-token mode (`use_session`, wired to
  `/auth/confirm-email-session` + `/auth/resend-confirmation-session`) and
  skips asking for the password again. Handles wrong/expired code (a
  client-side TTL timer plus reactive detection of the backend's
  expired/burned/no-pending-code errors, both collapsing to the same "send
  a new one" state), resend, and the two-step email-change flow's "check
  your new address" intermediate state. A soft snackbar nudge (not a block)
  appears after login when still within the grace period but unconfirmed —
  see `complete_login` in `auth_views.py`. A sent code's TTL and the
  "Resend code" cooldown both survive the view being torn down and rebuilt
  (every navigation) and a full app restart — see design-decisions.md's
  "A sent confirmation code survives navigating away and an app restart".

  A fourth entry point is purely optional: `profile_view.py`'s "Verify
  email" tile, shown only when `/auth/me` reports
  `email_confirmation_bypassed` (the account was auto-confirmed because
  registration didn't require it at the time — see renar-backend's
  `docs/design-decisions.md` on `email_confirmed` vs.
  `email_confirmation_bypassed`). It reuses the same session-mode
  `confirm_email_view` with a distinct `confirm_reason: "voluntary"`
  framing (no grace/cleanup warnings — there is nothing to lose by not
  doing it). Nothing in the app gates on this; it exists purely so a
  bypassed user who wants to prove ownership of their address for real can.

- **Registration needs a phone number field and confirmation code step.**
  UI half of the backend entry in renar-backend's `docs/backlog.md`:
  there's no phone number field in the register form at all today. Once
  the backend supports it, the frontend needs a phone input (with
  country-code handling) on the register screen and the same kind of
  code-entry step as email confirmation, for whichever SMS-verification
  flow the backend ends up with. Blocked on the backend's phone field +
  SMS-sending + verification-endpoint work landing first, and on the open
  question there of whether phone confirmation is required or optional.

## Import (`views/profile/import_view.py`)

Moved from `views/library/` and reworked into a multi-source picker (Renar
export restore, TV Time migration) backed by the backend's generalized
`GET /import/sources` / `POST /import` / `GET /import/status` — see
`renar-backend/docs/backlog.md`'s "Import system" section for the backend
side.

- **A lost/failed import is rendered as success — fixed.** `poll_status()`
  (`import_view.py`) treats any `finished: true` status with no `error` as
  a completed import and shows "Import complete ✓"; it already checks
  `st.get("error")` and renders "Import failed: {error}" when present. The
  backend's `GET /import/status` now distinguishes "never run" from
  "lost mid-run" (an explicit "Import was interrupted by a server restart"
  error) instead of the old fallback that looked identical to a genuine
  never-run state, so this no longer misrenders as success.

## Planned features

- **Diary view — chronological watch/activity log.** A Letterboxd-style
  diary: reverse-chronological log of everything watched/completed, with the
  date marked. No equivalent today (`stats_activity_view.py` is a chart, not
  a log). Minimum shape: flat list of watch events (film/episode title,
  poster, date, rating if any), filterable by type and date range. Needs a
  new backend endpoint (e.g. `GET /diary`) and a new frontend view. See
  `renar-backend/BACKLOG.md`.

- **Chronological comments view.** The existing comments thread
  (`views/title/comments_widget.py`) renders in the order the server returns
  them. Add a sort toggle (oldest first / newest first). Backend needs
  `?sort=asc|desc` on `GET /media/{id}/comments`; frontend adds a toggle in
  the comments header. See `renar-backend/BACKLOG.md`.

- **Reviews.** A Reviews section alongside Comments on the title page:
  longer, more considered write-ups distinct from the casual comment thread.
  Frontend: new section on the title page (review composer + reviews list),
  optionally a structured rating alongside the text. See
  `renar-backend/BACKLOG.md` for the backend side.

- **Configurable library page size (premium).** `_PAGE_SIZE` is hardcoded
  to `60` in `library_view.py`. Allow premium users to change items per page
  in the Library (premium-gated, visually dimmed/locked for free users).
  Persisted locally or server-side. Passed as `limit` param to
  `api.list_media()`. See `renar-backend/BACKLOG.md` if persisted server-side.

- **Share — film, show, episode, comment.** Copy a shareable deep link to
  clipboard (minimum); native share sheet on mobile (enhanced). Needs a URL
  scheme / redirect endpoint for title pages and comments; backend needs
  shareable URL generation. Touch points: share buttons on title cards, title
  pages, and comment tiles. See `renar-backend/BACKLOG.md`.

- **Social login: Continue with Google / Continue with Apple.** Not
  committed — revisit once signup-funnel data shows password-registration
  drop-off is a problem worth solving. `auth_views.py` (buttons + OAuth flow),
  new `ApiClient` methods hitting `/auth/google` and `/auth/apple`. Apple
  requires a paid Apple Developer account; defer if Android/web-only for now.
  New `GOOGLE_CLIENT_ID` / `APPLE_*` entries in `.env.example`. See
  `renar-backend/BACKLOG.md` for the matching backend-side work.

- **Recommendation feed.** Endless-scroll personalized feed (swipe through
  recommendations). Depends on backend taste-inferer/recommendation endpoint.
  New feed view with implicit signal capture (dwell time, skip) and explicit
  capture (like/save/dismiss) per card. See `renar-backend/BACKLOG.md`.

## Publishing (app stores, web, going public)

Not yet scheduled. General launch prep (HTTPS, privacy policy, payments,
hosting) is tracked in renar-backend's `docs/backlog.md`; this is the
store-packaging half. Domain (`breren.com`) is registered; app renamed to
Renar, subdomain is `renar.breren.com`.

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
  deployed. Needs a static host behind `renar.breren.com` pointed at the
  production backend, not localhost — blocked on the HTTPS item in the
  backend backlog.

- **No store listing assets exist.** Icon, feature graphic, phone/tablet
  screenshots, short/long descriptions, and Google's content-rating
  questionnaire are all unstarted for both stores.
