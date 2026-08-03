[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/07/10 13:55:42.679485 )
[//]: # (+ Revised: 	2026/08/02 20:35:00.200349 )
[//]: # ( ---------------------------------------------------------------------- )

# Backlog

Known gaps and follow-ups, not yet scheduled. Some entries are the frontend
half of a gap tracked in renar-backend's `docs/backlog.md`.

Every entry is tagged `[Blocking for 1.0]` or `[Future]` right after the
opening `- **`. "1.0" means the next major version bump (first stable/public
release), not the next minor/patch. Resolved entries are deleted outright,
not marked done/fixed — the historical record lives in git history,
CHANGELOG.md, and `docs/design-decisions.md` instead.

## Flagged during 2026-07-21 full sweep, not fixed (owner decision needed)

- **[Blocking for 1.0] `image_disk_cache.py` uses SHA-256, not blake3, for local cache
  filenames.** See renar-backend's `docs/design-decisions.md` ("Frontend
  disk cache keys: SHA-256 of the URL, not the server's blake3 hash") for
  the full reasoning — left as SHA-256 because `blake3` has no published
  PyPI wheels for the Android/iOS targets this app ships to, and the
  algorithm choice has no correctness/performance impact either way (this
  is a cache-key derivation, not a security-sensitive hash).

## Flagged during 2026-07-30 full sweep, not fixed (owner decision needed)

- **[Blocking for 1.0] `title_view.py`'s `mark_whole_show` has no per-season failure
  accounting.** `do_mark()` calls `api.bulk_episodes()` once per season with
  no per-season try/except; if one season's call raises, the remaining
  seasons are never processed, and `run_action`'s error surface doesn't
  say which seasons made it and which didn't. Fixing it needs restructuring
  the loop into a per-season result accumulator, the same shape
  `mark_earlier_gap`/`mark_later_gap` already use.

- **[Blocking for 1.0] Rapid double-tap on a comment's like/dislike can desync the local
  count from the server.** If both taps dispatch before either `on_liked`
  callback fires, both requests go out; the server itself is idempotent,
  but the second local callback flips the displayed count back, so the
  UI can end up showing "not liked" while the server has it recorded as
  liked. Bounded (no crash, corrects on next reload), but not actually
  fixed.

- **[Blocking for 1.0] `confirm_email_view.py`'s `login_reminder`/`login_blocked` "days left"
  copy always shows the full grace period, never the actual remaining
  days.** `_GRACE_DAYS` is a frontend constant; `/auth/me` doesn't return
  how many of the grace period's days are actually left for a given
  account, so the message reads "you have 7 days left" even on day 6.
  Needs a `grace_days_remaining`-style field added to the backend's `/me`
  response before the frontend can show the real number.

## Performance / responsiveness

- **[Blocking for 1.0] Make the app snappier; find and fix perceived delays.** Several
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

- **[Future] Concerts and live events.** Track attendance at concerts/gigs,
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

- **[Future] Museums and works of art.** Track visits to museums/exhibitions and
  individual works of art seen. Similar shape problem to concerts: no
  TMDB id, no episodes, a work of art may not have a fixed "release
  date" (e.g. undated or centuries-old pieces), and a museum visit may
  cover many works at once (visit-level vs. work-level tracking need to
  be reconciled). Needs its own data source for artwork/exhibition
  metadata (e.g. Wikidata/Wikimedia Commons structured data, or a
  museum-specific API such as the Rijksmuseum, Met, or Art Institute of
  Chicago APIs) — not yet researched in depth.

- **[Future] Monuments, landmarks, and cities visited.** Track travel-style
  "been there" items — monuments, landmarks, cities/places visited —
  same shape problem again: no TMDB id, no release date, and place-level
  data spans a huge range of granularity (a city vs. a single monument
  within it). Candidate data sources: Wikidata/Wikipedia (structured
  place data, coordinates, images) or OpenStreetMap/Nominatim for
  landmark lookup; not yet researched in depth.

## Startup / loading screen

- **[Blocking for 1.0] Loading screen's breathing animation blinks/flickers at the top/bottom of
  each cycle.** `branding.pulsing_logo()` (`branding/__init__.py:402`, per
  the custom-spinner-only convention — no `ft.ProgressRing`) drives the
  breathe via a self-timed `_loop()`: every `_PULSE_HALF_MS` (900ms) it
  flips `scale`/`opacity` between rest (`1.0`/`_PULSE_REST_OPACITY`) and
  grown (`_PULSE_SCALE`/`1.0`) and calls `self.update()`, relying on
  `animate_scale`/`animate_opacity` (both `ft.Animation(_PULSE_HALF_MS,
  EASE_IN_OUT)`) to ease between them client-side. Reported as a visible
  blink right where one half-cycle ends and the next begins — i.e. exactly
  at the rest/grown turning points, not a random stutter mid-ease. Not yet
  investigated; candidates: `asyncio.sleep(_PULSE_HALF_MS / 1000)` drifting
  out of sync with the client-side animation's own duration so the next
  `update()` lands before the previous ease finishes (cutting it off rather
  than reversing smoothly), or the loading screen remounting
  `_PulsingLogo` (re-running `did_mount`) partway through a breath, which
  would snap `scale`/`opacity` back to their initial values without easing.

- **[Blocking for 1.0] Implemented splash doesn't match the designed artifact.** The
  black-screen fix (native splash hand-off to `branding.pulsing_logo()` +
  progress bar in `main.py`) was implemented from the artifact mockup at
  https://claude.ai/code/artifact/d9abc1de-dd23-4681-9738-b2275cbf6853, but
  the shipped result diverges from what was designed there — owner flagged
  it doesn't look like the artifact. Needs a side-by-side review of the
  artifact vs. the running app to pin down what's actually off (layout,
  spacing, bar behavior, logo sizing, timing) before deciding on a fix.

## Bugs

- **[Blocking for 1.0] Users can mark future (unaired) episodes as watched.** No guard exists
  for episodes whose `air_date` is in the future. Touch points:
  `title_view.py` — `episode_row()` checkmark and `toggle()` (disable/skip
  when `air_date > today`); `mark_all()` and `mark_whole_show()` must skip
  future-dated episodes; `episode_view.py` — `toggle()`, `check_btn`, and
  `mark_earlier_gap()` / `mark_later_gap()` must not include them. Disabled
  state must be visually distinct (greyed) with an explanatory tooltip
  ("Airs on DD/MM/YYYY"). Backend enforces this independently — see
  `renar-backend/docs/backlog.md`.

- **[Blocking for 1.0] A show fully caught up with aired episodes still appears in "Watch
  Next".** If all aired episodes are checked, the show should leave the
  "Continue Watching" list and only re-enter once a new episode actually
  airs (even if future episodes are scheduled). Fix is primarily backend-
  side (`list_media` query exclusion); no frontend logic change beyond
  consuming the corrected response. See `renar-backend/docs/backlog.md`.

- **[Blocking for 1.0] New aired episodes should rank #2 in "Watch Next"** (immediately below
  the most recently actively-watched title). Depends on the fully-caught-up
  bug above being fixed first; ordering is controlled by the backend's
  `list_media` query — no frontend ordering change needed. See
  `renar-backend/docs/backlog.md`.

- **[Blocking for 1.0] Explore/Trending items already in the library can show the unadded
  "+" state on a fresh load.** Possibly a race between card render and the
  async `api.list_media_keys()` fetch, or a key-format mismatch with
  `result_card()`'s lookup. Not yet investigated.

- **[Blocking for 1.0] Card titles get cut off / truncated.** Home screen hero/continuing cards:
  title text runs past the card's right edge and gets hard-clipped mid-word
  instead of wrapping or ellipsizing. Decide fix: multi-line wrap, font-size
  reduction, wider card, or ellipsis truncation. Not yet scoped.

- **[Blocking for 1.0] Same truncation on Explore search results.** Explore result cards
  already ellipsize ("In the Tall Grass Countr…") rather than hard-clip,
  but the fix should be consistent across both card styles.

- **[Blocking for 1.0] Some items show no poster at all.** In Explore search results, some
  entries render a broken-image placeholder even though title/rating/"+"
  all render fine. Needs investigation: missing poster URL from the API, a
  failed image fetch, or no configured fallback image for that state.

- **[Blocking for 1.0] Upcoming view's poster doesn't match the premium user's selected
  poster.** `upcoming_view.py`'s `tile()` renders each row's leading image via
  `poster_image(api, entry.get("poster_url"), ft.Icons.MOVIE)` — the default
  poster from `/upcoming`'s response — with no apparent path for a premium
  user's chosen alternate poster to override it, unlike wherever else in the
  app that selection is honored. Not yet investigated: whether `/upcoming`
  needs to start returning the user's selected poster (backend-side, see
  `renar-backend/docs/backlog.md`) or the frontend has the data and simply
  isn't using it here.

## Features

- **[Future] Ranking view only has one metric to show; no badges yet.** UI half of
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

- **[Future] No admin panel for the frontend surface itself.** renar-backend has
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

- **[Blocking for 1.0] Registration needs a phone number field and confirmation code step.**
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

## Planned features

- **[Blocking for 1.0] Diary view — chronological watch/activity log.** A Letterboxd-style
  diary: reverse-chronological log of everything watched/completed, with the
  date marked. No equivalent today (`stats_activity_view.py` is a chart, not
  a log). Minimum shape: flat list of watch events (film/episode title,
  poster, date, rating if any), filterable by type and date range. Needs a
  new backend endpoint (e.g. `GET /diary`) and a new frontend view. See
  `renar-backend/docs/backlog.md`.

- **[Blocking for 1.0] Chronological comments view.** The existing comments thread
  (`views/title/comments_widget.py`) renders in the order the server returns
  them. Add a sort toggle (oldest first / newest first). Backend needs
  `?sort=asc|desc` on `GET /media/{id}/comments`; frontend adds a toggle in
  the comments header. See `renar-backend/docs/backlog.md`.

- **[Blocking for 1.0] Reviews.** A Reviews section alongside Comments on the title page:
  longer, more considered write-ups distinct from the casual comment thread.
  Frontend: new section on the title page (review composer + reviews list),
  optionally a structured rating alongside the text. See
  `renar-backend/docs/backlog.md` for the backend side.

- **[Blocking for 1.0] Configurable library page size (premium).** `_PAGE_SIZE` is hardcoded
  to `60` in `library_view.py`. Allow premium users to change items per page
  in the Library (premium-gated, visually dimmed/locked for free users).
  Persisted locally or server-side. Passed as `limit` param to
  `api.list_media()`. See `renar-backend/docs/backlog.md` if persisted server-side.

- **[Blocking for 1.0] Share — film, show, episode, comment.** Copy a shareable deep link to
  clipboard (minimum); native share sheet on mobile (enhanced). Needs a URL
  scheme / redirect endpoint for title pages and comments; backend needs
  shareable URL generation. Touch points: share buttons on title cards, title
  pages, and comment tiles. See `renar-backend/docs/backlog.md`.

- **[Future] Social login: Continue with Google / Continue with Apple.** Not
  committed — revisit once signup-funnel data shows password-registration
  drop-off is a problem worth solving. `auth_views.py` (buttons + OAuth flow),
  new `ApiClient` methods hitting `/auth/google` and `/auth/apple`. Apple
  requires a paid Apple Developer account; defer if Android/web-only for now.
  New `GOOGLE_CLIENT_ID` / `APPLE_*` entries in `.env.example`. See
  `renar-backend/docs/backlog.md` for the matching backend-side work.

- **[Blocking for 1.0] Recommendation feed.** Endless-scroll personalized feed (swipe through
  recommendations). Depends on backend taste-inferer/recommendation endpoint.
  New feed view with implicit signal capture (dwell time, skip) and explicit
  capture (like/save/dismiss) per card. See `renar-backend/docs/backlog.md`.

## Monetization (parked)

- **[Blocking for 1.0] Payment processor decision: Paddle.** Premium-access
  subscriptions will be sold via **Paddle**, not Stripe. Paddle is
  merchant-of-record, so it handles EU VAT/tax compliance automatically —
  avoids the tax-filing burden Stripe would leave on the project as a
  solo/small team, in exchange for a somewhat higher fee than Stripe's.
  Covers cards, Apple Pay, and Google Pay; does not cover Bizum (not a
  requirement) or crypto. LemonSqueezy was the fallback if Paddle's
  approval process or minimums don't work out. Crypto, if ever wanted,
  would need a separate integration (e.g. BTCPay Server) gating the same
  premium flag independently — not scoped. Implementation not started:
  needs a `subscriptions` table (BCNF, keyed by `user_fk`) in
  renar-backend, a Paddle webhook endpoint (checkout/subscription
  lifecycle events), and premium-gating middleware/dependency consuming
  it; frontend side needs a checkout entry point and premium-state
  consumption. See renar-backend's `docs/backlog.md` for the backend
  half once scoped there.

- **[Future] Ads for non-premium users — parked, not recommended for now.**
  Considered showing ads (e.g. AdMob banner/interstitial) to free-tier users
  as an additional revenue stream alongside the existing premium
  subscription. Blockers/reasons against pursuing it currently:
  - **Audience fit:** Renar's userbase (movie/show/book trackers) skews
    toward people who value control and a clean experience — the segment
    most likely to churn or adblock rather than tolerate ads, unlike a
    casual attention-driven app.
  - **Revenue math doesn't clear the bar yet:** at realistic DAU (not total
    signups — DAU for a tracking app is typically only ~15-25% of
    registered users), ad revenue via AdMob-style eCPM ($1.50-$4.00,
    ~2.5 impressions/user/day) comes out to low hundreds to low thousands
    of dollars/month even at 100k-1M registered users. A 3-5% premium
    conversion at $3-5/mo beats this at nearly every tier, with no UX
    cost and no new integration work.
  - **No clean technical path today:** Flet compiles to Flutter, but
    doesn't expose a plugin bridge for AdMob's native Flutter package
    (`google_mobile_ads`) — would need a custom Flutter wrapper around the
    Flet view, non-trivial engineering for a low-payoff feature at current
    scale.

  Revisit if/when there's a large free-tier segment that isn't converting
  to premium and won't (rather than adding ads as a first move). If
  revisited, a self-sold sponsor banner (movie/show/book-adjacent
  advertisers) was floated as a lower-friction alternative to programmatic
  ad networks, worth the same look then.

## Publishing (app stores, web, going public)

Not yet scheduled. General launch prep (HTTPS, privacy policy, payments,
hosting) is tracked in renar-backend's `docs/backlog.md`; this is the
store-packaging half. Domain (`breren.com`) is registered; app renamed to
Renar, subdomain is `renar.breren.com`.

- **[Blocking for 1.0] Android release build/signing not set up.** Google Play wants an
  `.aab`, not the `.apk` used for ad-hoc distribution today (see the
  Flet-split-APK staleness note in project memory). Needs `flet build
  appbundle` wired with a real upload keystore, generated once and stored
  safely — losing it blocks future updates to the same listing. Google
  Play Console account ($25 one-time) not created yet.

- **[Blocking for 1.0 if iOS ships alongside Android] iOS build has no verified path.** `flet build ipa` needs Xcode, i.e.
  macOS (or a macOS CI runner like Codemagic/GitHub Actions) — not
  confirmed available. Apple Developer Program account ($99/yr) not
  created yet. Worth confirming a build path exists before assuming an
  App Store release is scoped the same as the Android one.

- **[Blocking for 1.0] Web build isn't hosted anywhere yet.** `flet-web` is already wired for
  local `flet run --web`/`serve_web.py` (see the dependency-group comment
  in `pyproject.toml:24-32`), but `flet build web` output has never been
  deployed. Needs a static host behind `renar.breren.com` pointed at the
  production backend, not localhost — blocked on the HTTPS item in the
  backend backlog.

- **[Blocking for 1.0] No store listing assets exist.** Icon, feature graphic, phone/tablet
  screenshots, short/long descriptions, and Google's content-rating
  questionnaire are all unstarted for both stores.
