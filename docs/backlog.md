[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/07/10 13:55:42.679485 )
[//]: # (+ Revised: 	2026/09/03 20:02:48.490393 )
[//]: # ( ---------------------------------------------------------------------- )

# Backlog

Known gaps and follow-ups, not yet scheduled. Some entries are the frontend
half of a gap tracked in renar-backend's `docs/backlog.md`.

Every entry is tagged `[Blocking for 1.0]`, `[Future]`, or `[Pending manual
review]` right after the opening `- **`. "1.0" means the next major version
bump (first stable/public release), not the next minor/patch. `[Pending
manual review]` marks an item whose code side is fully implemented and
tested — what's left is a real-world, one-time action only a human can take
(buying an account, generating and safeguarding a credential, etc.), not
further engineering work. Resolved entries are deleted outright, not marked
done/fixed — the historical record lives in git history, CHANGELOG.md, and
`docs/design-decisions.md` instead.

## Testing

- **[Blocking for 1.0] Full test coverage across every test type, not just
  the modules that happen to have tests today.** The suite now has every
  commonly-recognized *category* of test set up (unit, integration, ui,
  smoke, regression, contract, property, snapshot, visual, security), but
  having the category doesn't mean coverage is complete within it. Updated
  2026-09-03 after a coverage push across E2E, contract, property, and
  visual:
  - **E2E journeys**: now covers register → log in → search Explore → add a
    title → rate it → sign out → log back in (`test_e2e_journey.py`);
    comments post/delete/like/reply (`test_e2e_comments.py`); profile
    editing — username change + over-length rejection
    (`test_e2e_profile.py`); password change (verified by re-login) and
    account deletion — asserts the grace-period `deletion_requested_at`
    flag, not a hard delete (`test_e2e_account.py`); social follow/search/
    feed/unfollow across two accounts (`test_e2e_social.py`); plus the
    boot-only smoke check (`test_ui_e2e.py`). Still zero coverage:
    episode-level tracking/rewatch (a discovery pass was started but not
    landed — see the note below), notifications, Upcoming's countdown
    tiers, every Stats drill-down page, every Premium feature (colors,
    custom posters/backdrops/episode stills, verification request), Import
    (TV Time + Renar export), Export (GDPR data download), language
    switching, admin panel. Each one needs the same pixel-coordinate
    discovery work `test_e2e_journey.py` took to build (see
    `docs/design-decisions.md`'s entry on it) — there's no shortcut, the
    canvas has no DOM to select against. An episode-tracking/rewatch
    discovery pass (`test_e2e_episodes.py`) was attempted 2026-09-03 but the
    agent doing the coordinate discovery was cut off mid-work by a spend
    limit before landing a working test — worth resuming, not restarting
    from scratch (some coordinates were already found: episode-row toggle
    interaction still needed).
  - **Contract**: `test_contract.py` no longer just checks that every
    `ApiClient` call site's `(METHOD, path)` exists in the backend's
    OpenAPI schema — it now also validates real response bodies against
    the backend's declared `response_model` schemas
    (`test_documented_response_schemas_match_reality`), covering ~20
    endpoints across auth, media, comments, notifications, lists, social,
    import, export, and upcoming. Backend response_model coverage went
    from 26/149 to 63/149 endpoints in the same push (see renar-backend's
    `docs/backlog.md`) — the remaining ~86 (mostly `media.py`'s 15
    still-uncovered endpoints, plus the CustomPosterSet-based ones) aren't
    yet wired into this test even where the backend does have a schema for
    them; growing the curated probe list further is a low-effort follow-up
    once more backend endpoints get a `response_model`.
  - **Property**: 26 new tests added 2026-09-02, covering
    `media_labels.show_status_fact`/`season_run_fact`/`show_facts`, i18n's
    translation-fallback behavior, and `image_meta` (PNG/JPEG/WebP header
    round-trips) — alongside the pre-existing coverage of
    `media_labels.is_future_episode`, `api_client._tmdb_resize`,
    `format_air_date`, `episode_air_status_fact`, `upcoming_fact`, and
    `show_years_fact`. `share_image` was deliberately skipped — it's pure
    Pillow image I/O with no algebraic invariant to test cleanly.
  - **Unit/integration**: coverage exists per-module (`tests/test_*.py`).
    Raised from the **16% branch coverage** baseline to **97%** (`pytest
    --cov`, default marker set) — every view, widget, and dialog module is
    now at 90%+ (most at 100%), built on the established pattern of
    constructing the real widget/view tree against a fake synchronous
    `Page` and a `MagicMock(spec=ApiClient)`, then walking the control tree
    to invoke closures (button `on_click`, dialog confirms) directly. Three
    genuine production bugs surfaced and were fixed in the process: two
    stale Flet API calls (`ft.Tab(text=...)` → `label=...`,
    `ft.border.all(...)` → `ft.Border.all(...)`) and an `isinstance(x, str)`
    check in `branding/themes.py`'s `cache_splash_colors()` that never
    caught `ft.Colors` enum members (they're `str` subclasses), silently
    writing non-hex tokens into the splash-color cache the native loading
    screen tries to paint. What's left below 95% is genuinely out of
    unit-test reach without a live renderer/backend: `main.py`'s SSE/
    streaming coroutines (74%), a handful of Flutter-scroll-only and
    concurrent-async-race branches across `upcoming_view.py`/
    `explore_view.py`/`library_view.py`/`lazy_list.py` (all `xfail`-
    documented with the specific reason), and `serve_web.py`/
    `image_meta.py` (untouched this round, pre-existing gaps). See
    `../manual-checks.md` for what's still only checked by hand.
  - **Visual**: added 2026-09-02 — pixel-diff baselines (2% tolerance) for
    Library, Title, Profile, and Stats, each seeded with deterministic
    offline data so they don't flake on live content. Explore is
    deliberately not covered: with the plain (non-TMDB) fixtures its
    initial content is trending/popular data that needs a real TMDB key,
    which would make a visual baseline network-dependent and
    rate-limit-sensitive — pulling it into the TMDB-backed fixture instead
    of the plain one is the option if this gets prioritized. No dark/light
    theme variants or premium color customization baselines yet.

  Getting to "full coverage, all test types, 100%" means, in rough order:
  finish the episode/rewatch E2E journey (discovery in progress, see
  above), then script one journey per remaining feature (notifications,
  Upcoming, Stats, Premium, Import, Export, language switching, admin
  panel), reusing `test_e2e_journey.py`'s pixel-coordinate/API-assertion
  pattern; grow the contract test's probe list as renar-backend adds more
  `response_model` coverage; add dark/light + premium-color visual variants.
  Unit/integration coverage is effectively done; property coverage is now
  broad; the remaining gap is E2E breadth (the largest piece) and visual
  variants.

## Flagged during 2026-07-21 full sweep, not fixed (owner decision needed)

- **[Future] `image_disk_cache.py` uses SHA-256, not blake3, for local cache
  filenames.** See renar-backend's `docs/design-decisions.md` ("Frontend
  disk cache keys: SHA-256 of the URL, not the server's blake3 hash") for
  the full reasoning — left as SHA-256 because `blake3` has no published
  PyPI wheels for the Android/iOS targets this app ships to, and the
  algorithm choice has no correctness/performance impact either way (this
  is a cache-key derivation, not a security-sensitive hash).

## Performance / responsiveness

- **[Future] Home progress indicator: persistent season/series tag, not just color.**
  Currently the two progress values (season, series/show) are distinguished
  only by color (`home_season_color`/`home_series_color`, picked in
  `home_progress_style_view.py`) — nothing labels which fill is which if the
  user can't recall the color mapping, picks two similar colors, or is
  colorblind. Requested: an always-visible short tag ("S"/"Se" or
  "Season"/"Series") on each of the three indicator styles
  (`views/home/home_view.py`'s `progress_control()` dispatch, rings/capsule/
  chips), independent of color.

  Feasibility per style (all rendered via `_ring_badge`/`_capsule_bar`/
  `_percent_chips` in `home_view.py:70-215`):
  - **Chips** (`_percent_chips`/`_chip`, line 186): easiest fit. Each chip
    is already a `dot + "NN%"` text pill with room to spare at 10px font; a
    1-2 letter prefix ("S 50%"/"Se 32%") adds width but no structural
    change — straightforward.
  - **Capsule bar** (`_capsule_bar`, line 152): hardest fit. The two bands
    are only 3-4px tall each (`height=8` hero/`6` row, split in half when
    both values are present) — far too thin for inline text at either
    band's own height, so "one label on top of the other, matching each
    band's height" isn't legible at that scale. Workable alternative: a
    single small 2-line label column ("S"/"Se") to the left of the whole
    pill, sized to the pill's *full* height, not literally aligned to each
    3-4px band.
  - **Rings** (`_ring_badge`, line 70): concentric, 64px hero/34px row —
    the row size in particular is very tight. The inner ring's hollow
    center is currently empty and could hold one label (season, since it's
    the inner ring); there's no equivalent empty spot for the outer/series
    label without extending outside the badge's own bounding box. "Season
    centered inside, series as a caption above the badge" is geometrically
    plausible for the hero context (backdrop space above) but risks
    colliding with the title/meta text in the row context, where vertical
    space is already tight.

  **Better alternative worth weighing**: tagging every single indicator
  repeats the same two words across potentially dozens of Home cards —
  noise, not information, once the mapping's been learned once. A one-time
  legend (small "● Season  ● Series" swatch row using the user's actual
  chosen colors) shown once per Home section, instead of tagging every
  card, teaches the same mapping without the repetition. Worth deciding
  between "tag every indicator" and "legend once per section" before
  implementing either.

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

- **[Future] Loading screen briefly blanks before the first real screen
  appears.** When `main.py` finally navigates, `page.views` stops being empty,
  Flet drops the loading screen immediately, and the destination view takes a
  moment to actually render — leaving one short blank. Measured at **215ms**
  on a Redmi Note 8 Pro, which is unobtrusive, but **3.6s** on the API-34
  emulator (software GPU), so it is proportional to how slow the device is and
  would be visible on weak hardware. This is the only gap left in the startup
  sequence; the screen no longer reloads or duplicates itself. Fixing it needs
  the loading screen to stay up until the destination's *first frame* is on
  screen, which Flet has no hook for today — `loading_page.dart` is only
  rendered while `page.views` is empty, and by the time the view exists Python
  has already handed off.

## Bugs

- **[Future] Home black screen on first load, root cause unconfirmed.**
  Observed once after a backend restart: Home rendered as a totally black
  screen on its first load, only recovering after navigating to Library
  and back. No Python-side exception appeared anywhere in the frontend
  console at the time, which rules out a fetch/logic bug (`refresh()`
  would have logged via `log_api_failure` or shown a notification) —
  points to a client-side (Flet/Flutter canvas) first-paint race instead.
  `home_view.py` now has two defensive mitigations (auto-retry on a
  failed first load, a follow-up `page.update()` kick after the first
  render — see `docs/design-decisions.md`), but neither is a confirmed
  fix since the actual trigger was never reproduced. If it recurs despite
  these, next step is reproducing it live with Playwright against the web
  renderer to get a real repro instead of another blind mitigation.

## Visual design

- **[Future] Username text readability redesign.** `branding.py`'s
  `username_controls()` renders the username in the user's chosen
  `name_color` with a halo style (`_name_halo()`) applied only when
  `needs_halo(name_color)` decides the color is too close to the
  background to read on its own. Current look isn't liked — wanted:
  a redesign of how the colored username renders so it stays legible
  against every background (dark/light theme, avatar backgrounds,
  card backgrounds) it appears next to, not just a contrast-triggered
  halo patch. Used everywhere a username is shown (comments, reviews,
  profile, social lists) since `username_controls()` is the shared
  entry point.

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

- **[Future] Reviewer badge: consider a custom mark instead of the plain star.**
  `branding.py`'s `reviewer_badge_icon()` uses `ft.Icons.STAR` (no embedded
  SVG, unlike the premium/verified badges) — settled on after a custom
  clay-tablet/cuneiform mark was explored and shelved. Several hand-drawn
  SVG attempts (organic tablet silhouette, ruled rows, wedge/bone glyphs, a
  single Winkelhaken pair) didn't hold up once actually rendered at the
  badge's real 14-20px size (`username_controls`' `badge_size` default is
  14, up to 20 on profile pages) — they either collapsed into an
  unreadable blob or looked like a stray smudge. The stock star is a
  deliberate, working choice, not a placeholder — only revisit this if a
  custom mark is wanted later, built size-first (one bold shape, tested at
  14px before refining detail) rather than scaled down from a larger
  illustration. Nice-to-have, not blocking.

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

- **[Future] Registration needs a phone number field and confirmation code step.**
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

- **[Future] Diary view — chronological watch/activity log.** A Letterboxd-style
  diary: reverse-chronological log of everything watched/completed, with the
  date marked. No equivalent today (`stats_activity_view.py` is a chart, not
  a log). Minimum shape: flat list of watch events (film/episode title,
  poster, date, rating if any), filterable by type and date range. Needs a
  new backend endpoint (e.g. `GET /diary`) and a new frontend view. See
  `renar-backend/docs/backlog.md`.

- **[Future] Reviews: like/dislike and share buttons.** `views/title/reviews_widget.py`
  ships review composing/editing/deleting but no engagement actions — unlike
  the Comments thread (`comments_widget.py`), which already has like/
  dislike toggles and per-comment share cards (see the Share entry below).
  Add the same like/dislike row and a share button (reusing `share.py`/
  `share_image.py`'s card-building pattern) to each review tile. Needs
  backend support first — reviews have no like/dislike endpoint or table
  today, unlike comments (`comment_likes`) — see renar-backend's
  `docs/backlog.md`.

- **[Future] Chronological comments view.** The existing comments thread
  (`views/title/comments_widget.py`) renders in the order the server returns
  them. Add a sort toggle (oldest first / newest first). Backend needs
  `?sort=asc|desc` on `GET /media/{id}/comments`; frontend adds a toggle in
  the comments header. See `renar-backend/docs/backlog.md`.

- **[Future] Configurable library page size (premium).** `_PAGE_SIZE` is hardcoded
  to `60` in `library_view.py`. Allow premium users to change items per page
  in the Library (premium-gated, visually dimmed/locked for free users).
  Persisted locally or server-side. Passed as `limit` param to
  `api.list_media()`. See `renar-backend/docs/backlog.md` if persisted server-side.

- **[Future] Share — add a deep link to the image cards already shipped.**
  Share buttons on the title page, season row, library cards, episode page,
  and comment tiles (`share.py`, `share_image.py`) build a branded PNG and
  hand it to the native share sheet (`ft.Share.share_files`), falling back
  to a clipboard image copy where the share sheet isn't available
  (`ft.Clipboard.set_image`; desktop gets neither today). Title/episode/
  season cards are a full-bleed backdrop (or episode still) with a bottom
  scrim, an elevated poster tile, and a grade badge — Renar's community
  average, falling back to TMDB, never the viewer's personal rating (see
  the entry below); season cards have no grade badge at all (see the
  per-season-grading entry). Comment cards lead with the show/film poster
  next to a `kind` eyebrow and title, the same eyebrow/subtitle/title
  language as the title/episode/season cards, then the author (avatar
  ring + name + premium/verified badge, post date, a "seen" glyph and a
  personal-grade pill when the commenter watched/rated it — see
  `renar-backend`'s `_build_watch_info`), the quote, and a like/dislike
  row. Deliberately **not** on
  Explore's result grid — tried and reverted (2026-08-14): those cells are
  only ~150px wide and already carry a rating badge + add button, and a
  third tap target read as crowded even dense-sized. This ships and works
  standalone today; the only thing missing is a shareable URL, since
  there's no public web frontend hosted yet to link to, so the shared
  image doesn't take the recipient anywhere in the app — see
  `renar-backend/docs/backlog.md`'s Share entry for the still-open
  redirect-endpoint half, once there's a real destination to point it at.

- **[Future] Share image: whole-show episode grade grid, not just the
  headline rating.** Show/episode share cards (`share_image.py`) currently
  render only the single aggregate rating badge. Add a new share-card
  variant — a full grid of every episode in the show, each cell colored by
  its grade tier (reusing `_score_color`/`_SCORE_BANDS` from
  `rating_widget.py`, including the 99 Tyrian-purple tier and the 100
  rainbow-gradient special case). Distinct from `stats_ratings_view.py`'s
  rating-distribution graph, which aggregates grades across the whole
  library, not per-episode within a single show.
  - **Layout:** grid with one column per season, one cell per episode going
    down the column (not row-per-season, not a single flat strip).
  - **Cell content:** each cell shows its color *and* the grade number on
    it (like `compact_rating_chip`), not just a colored dot.
  - **Grade source:** user-selectable at share time, not fixed — a toggle
    between (a) the viewer's own grade (`episode_watches.rating`) vs. the
    aggregate, and (b) within aggregate, Renar's community average vs.
    TMDB — same source options `rating_source` already distinguishes
    elsewhere, just exposed as a choice here rather than the current
    fixed "Renar, falling back to TMDB" order.
  - **Ungraded/unwatched episodes:** rendered as a grey filled cell, same
    size/shape as a graded cell, just colorless — not omitted, not an
    outline.

- **[Future] Per-season grading (once a season is fully watched).** No
  season-level rating exists today — checked the schema directly while
  building the share-card mockups: `media_items.rating` is per title,
  `episode_watches.rating` is per episode, nothing is per season, and
  nothing rolls episode ratings up into one either. This is why the
  Season share card (`build_season_card` in `share_image.py`, wired up from
  the season row's share button in `title_view.py`) ships with no grade
  badge at all — not a fallback state, a real gap. Wanted: let a season be
  rated once every aired episode in it is checked off, same "only after
  actually watching it" gate the title-level rating already implies. The
  season rate control should *not* default/pre-fill to the last episode's
  grade — that would bias the score toward whatever the finale happened to
  be rather than the season as a whole; prompt with an empty/neutral
  control instead. Needs backend support (new rating fact per (user,
  title, season), most likely its own table — see renar-backend's
  `docs/backlog.md` for the matching entry) before any frontend UI (a rate
  control on the season header, and the Season share card's grade gauge
  would start reading from it) can land. Not blocking.

- **[Future] Share image: option to grade with the viewer's own rating,
  not just the app's aggregate.** The share card's grade badge defaults to
  Renar's community average, falling back to TMDB's when Renar has none
  yet (see title_view.py's `renar_avg`/`vote` precedence, resolved by the
  caller and passed as `rating`/`rating_source`) — same as the headline
  score shown on the title page itself. There's no way to instead put
  *your own* personal rating on the shared image, the way the card
  briefly did before this rework. `share_title_card`/`build_title_card`
  already take an explicit `rating`/`rating_source` pair, so this is now
  just a call-site toggle (or a second share-card variant) away, not a
  signature change.

- **[Future] Social login: Continue with Google / Continue with Apple.** Not
  committed — revisit once signup-funnel data shows password-registration
  drop-off is a problem worth solving. `auth_views.py` (buttons + OAuth flow),
  new `ApiClient` methods hitting `/auth/google` and `/auth/apple`. Apple
  requires a paid Apple Developer account; defer if Android/web-only for now.
  New `GOOGLE_CLIENT_ID` / `APPLE_*` entries in `.env.example`. See
  `renar-backend/docs/backlog.md` for the matching backend-side work.

- **[Future] Recommendation feed.** Endless-scroll personalized feed (swipe through
  recommendations). Depends on backend taste-inferer/recommendation endpoint.
  New feed view with implicit signal capture (dwell time, skip) and explicit
  capture (like/save/dismiss) per card. See `renar-backend/docs/backlog.md`.

## Monetization (parked)

- **[Future] Payment processor decision: Paddle.** Premium-access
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
store-packaging half. Domain (`renar.app`) is registered.

- **[Blocking for 1.0] Play Console listing not built out yet.** Upload
  keystore is generated (`keytool -genkeypair`, kept at
  `renar/secrets/renar-upload.jks`, outside both repos) and `uv run build
  aab` produces a correctly release-signed `.aab` — verified via `jarsigner
  -verify -certs` showing the real cert, not the Android Debug one. Play
  Console developer account is created ($25 paid) but under a personal
  Google account rather than a `breren.com` one; decided to keep it as-is
  since the login account is never public — only fixing the account's
  **Developer name** field to `Breren` matters, and that's a once-per-12-months
  change so it needs doing before anything else. Still needed: set that
  Developer name, create the app entry (name Renar), upload the `.aab` to
  an Internal testing track, and complete the mandatory store-listing
  pieces — description, screenshots, icon, feature graphic, content rating
  questionnaire, target audience, data safety form, and a live (non-draft)
  privacy policy URL on `renar.app`. Also still open: back up
  `renar-upload.jks` somewhere durable *outside* this machine (password
  manager attachment, encrypted cloud drive) — the local copy in
  `renar/secrets/` is a single point of failure, and losing it blocks all
  future updates to the Play listing permanently.

- **[Future] iOS build has no verified path.** `flet build ipa` needs Xcode, i.e.
  macOS (or a macOS CI runner like Codemagic/GitHub Actions) — not
  confirmed available. Apple Developer Program account ($99/yr) not
  created yet. Worth confirming a build path exists before assuming an
  App Store release is scoped the same as the Android one.

- **[Future] Web build isn't hosted anywhere yet.** `flet-web` is already wired for
  local `flet run --web`/`serve_web.py` (see the dependency-group comment
  in `pyproject.toml:24-32`), but `flet build web` output has never been
  deployed. Domain split decided 2026-09-03 (see `docs/design-decisions.md`):
  `renar.app` root serves the static marketing landing page (`landing/`),
  `app.renar.app` serves this build, pointed at the production backend, not
  localhost — blocked on the HTTPS item in the backend backlog.

- **[Future] Marketing landing page (`landing/`) not deployed.** Static
  HTML/CSS mockup-turned-real-page exists at `landing/index.html`, matches
  the Claude Design mockup approved 2026-09-03, verified responsive at
  desktop/phone widths. Not yet hosted anywhere — needs a static host (e.g.
  Cloudflare Pages, given DNS is already on Cloudflare) wired to `renar.app`
  root. Content placeholders still open: `[PREMIUM PRICE]`, beta-tester/
  titles-tracked/episodes-logged stats, `[CONTACT EMAIL]`, and real Privacy
  Policy/Terms of Service pages (the latter also blocks the Play Console
  listing — see below). Nav/footer/CTA links are inert `#` placeholders
  until `app.renar.app` and the legal pages exist.

- **[Blocking for 1.0] No store listing assets exist.** Icon, feature graphic, phone/tablet
  screenshots, short/long descriptions, and Google's content-rating
  questionnaire are all unstarted for both stores.
