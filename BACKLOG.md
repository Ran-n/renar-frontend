<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/14 16:40:50.486066
+ Revised: 	2026/12/29 02:12:10.701292
-->

# Backlog

Ideas worth keeping that don't block 1.0 and aren't planned yet. Planned
work (everything that blocks 1.0) lives in `TODO.md`; nothing here is picked
up by "do next". Items are light on purpose: the full spec is written when
an item is promoted to `TODO.md`, against the code as it is then. Items
parked from `TODO.md` on 2026-11-14 keep their original text under Notes.

| To do | Backlog |
|:-----:|:-------:|
| **16** | **38** |

Next backlog number: 73

## Index

- [B1. `image_disk_cache.py` uses SHA-256, not blake3, for local cache filenames](#b1-image_disk_cachepy-uses-sha-256-not-blake3-for-local-cache-filenames)
- [B2. Home progress indicator: persistent season/series tag, not just color](#b2-home-progress-indicator-persistent-seasonseries-tag-not-just-color)
- [B3. Concerts and live events](#b3-concerts-and-live-events)
- [B4. Museums and works of art](#b4-museums-and-works-of-art)
- [B5. Monuments, landmarks, and cities visited](#b5-monuments-landmarks-and-cities-visited)
- [B6. Loading screen briefly blanks before the first real screen appears](#b6-loading-screen-briefly-blanks-before-the-first-real-screen-appears)
- [B7. Home black screen on first load, root cause unconfirmed](#b7-home-black-screen-on-first-load-root-cause-unconfirmed)
- [B8. Username text readability redesign](#b8-username-text-readability-redesign)
- [B9. Rankings by something other than total watch time](#b9-rankings-by-something-other-than-total-watch-time)
- [B10. Reviewer badge: consider a custom mark instead of the plain star](#b10-reviewer-badge-consider-a-custom-mark-instead-of-the-plain-star)
- [B11. No admin panel for the frontend surface itself](#b11-no-admin-panel-for-the-frontend-surface-itself)
- [B12. Registration needs a phone number field and confirmation code step](#b12-registration-needs-a-phone-number-field-and-confirmation-code-step)
- [B14. Social login: Continue with Google / Continue with Apple](#b14-social-login-continue-with-google--continue-with-apple)
- [B15. Recommendation feed](#b15-recommendation-feed)
- [B16. Payment processor decision: Paddle](#b16-payment-processor-decision-paddle)
- [B17. Ads for non-premium users — parked, not recommended for now](#b17-ads-for-non-premium-users--parked-not-recommended-for-now)
- [B18. iOS build has no verified path](#b18-ios-build-has-no-verified-path)
- [B19. Web build isn't hosted anywhere yet](#b19-web-build-isnt-hosted-anywhere-yet)
- [B20. Publish the home page of renar.app](#b20-publish-the-home-page-of-renarapp)
- [B21. Cover the diary, season grades and review reactions in the live-backend tests](#b21-cover-the-diary-season-grades-and-review-reactions-in-the-live-backend-tests)
- [B22. Library filter: only what my streaming services have where I am](#b22-library-filter-only-what-my-streaming-services-have-where-i-am)
- [B25. Make `uv run build` write versioned file names and `.b3` files](#b25-make-uv-run-build-write-versioned-file-names-and-b3-files)
- [B28. Add a coverage gate](#b28-add-a-coverage-gate)
- [B31. Give every screen a web baseline, at narrow width and in the longest locale](#b31-give-every-screen-a-web-baseline-at-narrow-width-and-in-the-longest-locale)
- [B32. Run the rendered UI suite on Android too](#b32-run-the-rendered-ui-suite-on-android-too)
- [B35. Set logging up to the standard](#b35-set-logging-up-to-the-standard)
- [B47. Rename `master` to `main` on both forges](#b47-rename-master-to-main-on-both-forges)
- [B53. No pause on the first visit to a screen in the app's first seconds](#b53-no-pause-on-the-first-visit-to-a-screen-in-the-apps-first-seconds)
- [B54. Crop and shrink images on the device before uploading](#b54-crop-and-shrink-images-on-the-device-before-uploading)
- [B55. Compute personal statistics on the device](#b55-compute-personal-statistics-on-the-device)
- [B56. Search and filter the library on a local copy](#b56-search-and-filter-the-library-on-a-local-copy)
- [B57. Unpack and filter import files on the device](#b57-unpack-and-filter-import-files-on-the-device)
- [B58. Load posters straight from TMDB](#b58-load-posters-straight-from-tmdb)
- [B59. Loading rings keep the other look's frames after a light/dark switch](#b59-loading-rings-keep-the-other-looks-frames-after-a-lightdark-switch)
- [B68. Send the browser's UTC offset from the web app](#b68-send-the-browsers-utc-offset-from-the-web-app)
- [B70. Write Arabic, Hebrew, Hindi and Thai on the pictures to share](#b70-write-arabic-hebrew-hindi-and-thai-on-the-pictures-to-share)
- [B71. Name the Windows program "Renar" in its product name too](#b71-name-the-windows-program-renar-in-its-product-name-too)
- [B72. Fill the season bar for series that number their episodes on](#b72-fill-the-season-bar-for-series-that-number-their-episodes-on)

## Using the backlog

- Write for someone who has never seen the conversation: what happens today,
  what is wrong with it, and the result wanted.
- Number new items with "Next backlog number" (B1, B2, …), add them at the
  end, then increase that number. Deleting leaves a gap; nothing is renumbered.
- Keep the Index in file order: one `- [B<n>. title](#anchor)` line per item;
  update it whenever an item is added, retitled or deleted.
- Keep the count table above the Index equal to the items here and in `TODO.md`,
  in both files.
- Screenshots go in `docs/todo/B<n>-<slug>.png`, linked from the item.
- To build an item, promote it: it becomes a full `TODO.md` item and leaves
  this file.
- Items older than 6 months get reviewed: keep, promote or drop.

## Template

```markdown
## B<n>. <short imperative title>

**Added:** YYYY-MM-DD · Area: <area>
**Why:** what happens today and what is wrong with it.
**Goal:** the result, as the user will see it.

### Notes
- What is already known: files involved, constraints, related items, links.
```

---

## B1. `image_disk_cache.py` uses SHA-256, not blake3, for local cache filenames

**Added:** 2026-11-14 · Area: Flagged during 2026-07-21 full sweep, not fixed (owner decision needed)
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

See renar-backend's `docs/design-decisions.md` ("Frontend
disk cache keys: SHA-256 of the URL, not the server's blake3 hash") for
the full reasoning — left as SHA-256 because `blake3` has no published
PyPI wheels for the Android/iOS targets this app ships to, and the
algorithm choice has no correctness/performance impact either way (this
is a cache-key derivation, not a security-sensitive hash).

## B2. Home progress indicator: persistent season/series tag, not just color

**Added:** 2026-11-14 · Area: Performance / responsiveness
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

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

## B3. Concerts and live events

**Added:** 2026-11-14 · Area: Next iteration: new trackable media types
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

Track attendance at concerts/gigs,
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

## B4. Museums and works of art

**Added:** 2026-11-14 · Area: Next iteration: new trackable media types
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

Track visits to museums/exhibitions and
individual works of art seen. Similar shape problem to concerts: no
TMDB id, no episodes, a work of art may not have a fixed "release
date" (e.g. undated or centuries-old pieces), and a museum visit may
cover many works at once (visit-level vs. work-level tracking need to
be reconciled). Needs its own data source for artwork/exhibition
metadata (e.g. Wikidata/Wikimedia Commons structured data, or a
museum-specific API such as the Rijksmuseum, Met, or Art Institute of
Chicago APIs) — not yet researched in depth.

## B5. Monuments, landmarks, and cities visited

**Added:** 2026-11-14 · Area: Next iteration: new trackable media types
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

Track travel-style
"been there" items — monuments, landmarks, cities/places visited —
same shape problem again: no TMDB id, no release date, and place-level
data spans a huge range of granularity (a city vs. a single monument
within it). Candidate data sources: Wikidata/Wikipedia (structured
place data, coordinates, images) or OpenStreetMap/Nominatim for
landmark lookup; not yet researched in depth.

## B6. Loading screen briefly blanks before the first real screen appears

**Added:** 2026-11-14 · Area: Startup / loading screen
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

When `main.py` finally navigates, `page.views` stops being empty,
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

## B7. Home black screen on first load, root cause unconfirmed

**Added:** 2026-11-14 · Area: Bugs
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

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

## B8. Username text readability redesign

**Added:** 2026-11-14 · Area: Visual design
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

`branding.py`'s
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

## B9. Rankings by something other than total watch time

**Added:** 2026-11-14 · Area: Features
**Why:** the Ranking has one list, by total watch time. The badges this item also asked for are there since 0.31.0.
**Goal:** more lists to rank by: series against films, one series, a franchise, a genre.

### Notes
- The app needs no work for a new list: `rust/crates/ui/stats/src/ranking.rs` shows whatever the server names, with a
  row of tabs once there is more than one. The lists are the server's to add (renar-backend's `TODO.md`).

## B10. Reviewer badge: consider a custom mark instead of the plain star

**Added:** 2026-11-14 · Area: Features
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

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

## B11. No admin panel for the frontend surface itself

**Added:** 2026-11-14 · Area: Admin / operations
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

renar-backend has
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

## B12. Registration needs a phone number field and confirmation code step

**Added:** 2026-11-14 · Area: Login / register screen (`views/auth/auth_views.py`)
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

UI half of the backend entry in renar-backend's `TODO.md`:
there's no phone number field in the register form at all today. Once
the backend supports it, the frontend needs a phone input (with
country-code handling) on the register screen and the same kind of
code-entry step as email confirmation, for whichever SMS-verification
flow the backend ends up with. Blocked on the backend's phone field +
SMS-sending + verification-endpoint work landing first, and on the open
question there of whether phone confirmation is required or optional.

## B14. Social login: Continue with Google / Continue with Apple

**Added:** 2026-11-14 · Area: Planned features
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

Not
committed — revisit once signup-funnel data shows password-registration
drop-off is a problem worth solving. `auth_views.py` (buttons + OAuth flow),
new `ApiClient` methods hitting `/auth/google` and `/auth/apple`. Apple
requires a paid Apple Developer account; defer if Android/web-only for now.
New `GOOGLE_CLIENT_ID` / `APPLE_*` entries in `.env.example`. See
`renar-backend/TODO.md` for the matching backend-side work.

## B15. Recommendation feed

**Added:** 2026-11-14 · Area: Planned features
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

Endless-scroll personalized feed (swipe through
recommendations). Depends on backend taste-inferer/recommendation endpoint.
New feed view with implicit signal capture (dwell time, skip) and explicit
capture (like/save/dismiss) per card. See `renar-backend/TODO.md`.

## B16. Payment processor decision: Paddle

**Added:** 2026-11-14 · Area: Monetization (parked)
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

Premium-access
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
consumption. See renar-backend's `TODO.md` for the backend
half once scoped there.

## B17. Ads for non-premium users — parked, not recommended for now

**Added:** 2026-11-14 · Area: Monetization (parked)
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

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
- **It is work of its own:** the app draws in a WebView, and AdMob's own
  banners are native Android views. They could be put beside it from the
  Kotlin side (`rust/packaging/android/`), which nobody has tried, and
  Windows would have none. The privacy pages and the Play declarations
  ("no ads", no `AD_ID`) would change too.

Revisit if/when there's a large free-tier segment that isn't converting
to premium and won't (rather than adding ads as a first move). If
revisited, a self-sold sponsor banner (movie/show/book-adjacent
advertisers) was floated as a lower-friction alternative to programmatic
ad networks, worth the same look then.

## B18. iOS build has no verified path

**Added:** 2026-11-14 · Area: Publishing (app stores, web, going public)
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

`flet build ipa` needs Xcode, i.e.
macOS (or a macOS CI runner like Codemagic/GitHub Actions) — not
confirmed available. Apple Developer Program account ($99/yr) not
created yet. Worth confirming a build path exists before assuming an
App Store release is scoped the same as the Android one.

## B19. Web build isn't hosted anywhere yet

**Added:** 2026-11-14 · Area: Publishing (app stores, web, going public)
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

`flet-web` is already wired for
local `flet run --web`/`serve_web.py` (see the dependency-group comment
in `pyproject.toml:24-32`), but `flet build web` output has never been
deployed. Domain split decided 2026-09-03 (see `docs/design-decisions.md`):
`renar.app` root serves the static marketing landing page (`landing/`),
`app.renar.app` serves this build, pointed at the production backend, not
localhost — blocked on the HTTPS item in the backend backlog.

`serve_web.py` forces CanvasKit because skwasm locks the page up in Chrome and
Edge (0.25.1, `docs/design-decisions.md`): pass the same choice to
`flet build web`. Both engines load from Google's CDN (`www.gstatic.com`)
unless `no_cdn` is set, which tells Google each visitor's address: serve the
copy in `flet_web` instead before this goes public, or name Google in the
privacy policy.

## B20. Publish the home page of renar.app

**Added:** 2026-11-14 · Area: Publishing (app stores, web, going public)
**Why:** `renar.app` is live with the four legal pages, but its root sends visitors to the privacy policy: the home page,
`landing/index.html`, isn't published.
**Goal:** `renar.app` opens a page that says what Renar is and where to get it.

### Notes
- What it waits for, the owner's part included, is in `docs/development.md`, "What the home page waits for".

## B21. Cover the diary, season grades and review reactions in the live-backend tests

**Added:** 2026-11-14 · Area: Testing
**Why:** the Diary page, the season rate button, the review like/dislike
pills, the comment sort toggle and the episode grade grid are covered by
unit tests with a mocked `ApiClient` and by renar-backend's own tests, but
no frontend test runs them against a live backend. A change to one of
those response shapes on the backend would pass both suites and break the
app.
**Goal:** `uv run pytest -m "integration or ui" tests/integration` fails
when any of those endpoints stops matching what the app sends and reads.

### Notes

**Behaviour**

- Contract: each new endpoint's real response validates against the
  backend's OpenAPI schema.
- Live API: each new `ApiClient` method works against a real backend,
  happy path and the main refusal (season grade on an unfinished season →
  `ApiError` with status 409).
- UI: the Diary page opens from Stats and lists a watched episode.

**Out of scope**

- Visual baselines for the new share cards (`tests/test_share_cards.py`
  already asserts their pixels).

**Implementation**

1. `tests/integration/test_contract.py`: in the existing JSON-endpoint
   walk, add `GET /diary`, `GET /comments?sort=asc`,
   `PUT /media/{id}/seasons/{season}/rating`,
   `GET /media/episode-ratings/show` and
   `POST /media/reviews/{id}/like`, each with `_assert_valid`; update the
   endpoint count in the module docstring.
2. `tests/integration/test_api_live.py`: one test per `ApiClient` method
   (`diary`, `comments(sort="asc")`, `set_season_rating`,
   `clear_season_rating`, `show_episode_ratings`, `like_review`,
   `dislike_review`, `unlike_review`, `undislike_review`), using the
   file's existing registered-user fixtures; delete what each test creates.
3. `tests/integration/test_e2e_stats.py`: a test that marks an episode
   watched through the API, opens Stats → Diary in the browser and finds
   the row.
4. `docs/design-decisions.md`, Testing section: update the list of
   endpoints the contract test doesn't validate.

## B22. Library filter: only what my streaming services have where I am

**Added:** 2026-11-14 · Area: Features
**Why:** the Library can be filtered by type, status, favorites and search
(`views/library/library_view.py`), but not by where a title can be watched.
With a long "Planned" list the user has to look every title up in each
streaming app to find one they can start now. Nothing in the app records
which services they have or which country they are in.
**Goal:** in Profile the user picks their country and ticks the streaming
services they have; in the Library one tap keeps only the titles (any
status: planned, in progress, paused, finished, dropped) that one of those
services carries in that country. This is the frontend half of
renar-backend's backlog item B17 and is done after it.

### Notes

**Behaviour**

- Profile gets a "Streaming services" row that opens a new page
  (`/profile/streaming`). The page has a country dropdown and, under it,
  the services offered in that country as logo tiles with their name; a
  tap ticks or unticks one. Every change saves at once, in place: no
  dialog and no Save button.
- First visit: the dropdown is pre-set to the country the server suggests
  (`suggested_country`) when there is one, and saved only once the user
  picks a service or changes the country. No suggestion: the dropdown
  shows "Choose your country" and the service list stays empty until one
  is chosen.
- Changing the country reloads the service list; services not offered in
  the new country are dropped from the selection, and a notice says how
  many were dropped.
- When the stored country differs from the suggested one (the user is
  travelling), the page shows "You seem to be in {country}" with a
  "Switch" button that changes the country.
- The Library gets a filter button next to the favorites button. Off:
  outlined icon. On: filled icon in the primary colour. It combines with
  the type tabs, the status chips, favorites and search, and is remembered
  per account like the other filters.
- Tapping it with no country or no service saved opens
  `/profile/streaming` and shows "Choose your country and streaming
  services first"; the filter stays off.
- Filter on and nothing matches: the empty state reads "Nothing here is on
  your streaming services in {country}".
- A failed save or load shows a translated sentence and logs the error;
  a failed save puts the tile or dropdown back as it was.
- The streaming page and About carry the line "Streaming availability by
  JustWatch", which TMDB's terms require for this data.
- Free for every account.

**Out of scope**

- A "where to watch" row on the title page, rent/buy offers and links
  into the services' apps.
- Using the filter on Home, Explore or custom lists.

**Implementation**

1. `src/renar_frontend/api_client.py`: add `streaming_regions()`,
   `streaming_providers(country)`, `my_streaming()`,
   `set_my_streaming(country_code, provider_ids)` and an
   `available_only: bool = False` parameter on `list_media` (sent only
   when true). Grep `list_media(` callers first; none needs changing since
   the parameter is optional.
2. `src/renar_frontend/views/profile/streaming_view.py` (new): the page
   above. Service logos through `api.image_src`; loading states with
   `loading_row()`, never `ft.ProgressRing`; every network call off the UI
   thread (`page.run_thread`), with a latest-wins token so a slow service
   list for a previous country never paints over the current one.
3. `src/renar_frontend/main.py`: register the lazy view and the
   `/profile/streaming` route.
4. `src/renar_frontend/views/profile/profile_view.py`: the "Streaming
   services" row, with an icon no other row uses (grep the file for the
   chosen `ft.Icons` name first).
5. `src/renar_frontend/views/library/library_view.py`: the filter button;
   `available_only` added to `fetch_page`, to `cache_key()`, to
   `save_library_filters`/`load_library_filters` (a fourth key in
   `_filter_keys`), and to `matches_active_filters` (an item patched in
   place keeps its place; availability cannot be judged locally). A 409
   from the server turns the filter off and opens the streaming page.
6. `src/renar_frontend/views/profile/about_view.py`: the JustWatch line.
7. `src/renar_frontend/i18n/translations.py`: every new string in GL, PT,
   ES and EO.

## B25. Make `uv run build` write versioned file names and `.b3` files

**Added:** 2026-11-21 · Area: Build
**Why:** the build script should put the version in each file's name, and a `.b3` next to every file. `uv run build apk --split` still writes
`build/apk/renar-frontend-<abi>.apk`; the versioned names and `.b3` files
on the v0.24.1 release (`renar-frontend-0.24.1-arm64-v8a.apk` and its `.b3`) were made by hand at release time.
**Goal:** every `uv run build` target leaves `dist/renar-frontend-<version>-<target>.<ext>` plus its `.b3`, and
`--tg` and `--publish` send those files.

### Notes
- `launcher.py`: `_project_version()` (line ~961) reads the version; the APK globs at lines ~816, ~991 and ~1158
  pick files by ABI in the stem and must follow the new names.
- `.b3` line format: `<64 hex>  <file name>`; the `blake3` package is fine here (build tooling, not the app).
- Names like `<app>-<version>-<target>-portable` and `-setup` apply only once the desktop targets
  are decided; until then keep today's release names so links don't move.

## B28. Add a coverage gate

**Added:** 2026-11-21 · Area: Tests
**Why:** a change can lower the test coverage without anybody noticing. The limit belongs in `fail_under`, at the current
whole number, and `uv run pytest --cov` in `docs/development.md`. `pyproject.toml`'s `[tool.coverage.report]` has no
`fail_under` (its comment says "no threshold enforced yet"), and that guide's Tests section never mentions
`--cov`. On 2026-11-21 the unit run (`uv run pytest --cov`) gave 97 % with branch coverage (10958 statements, 259
missed, 82 partial branches; 2942 passed, 32 xfailed, 62 deselected).
**Goal:** `uv run pytest --cov` fails below 97 %, `docs/development.md` says so, and the uncovered lines are covered or
deleted.

### Notes
- Uncovered spots in that run include `serve_web.py:62-91`, `views/profile/app_update_tile.py:52-56`,
  `views/nav.py:31` and `views/title/rating_dialog.py:24`.
- Don't put `--cov` in `addopts`.

## B31. Give every screen a web baseline, at narrow width and in the longest locale

**Added:** 2026-11-21 · Area: Tests (rendered UI)
**Why:** a screen that breaks at a narrow width, in one look or in a language with long words is only seen by a rendered
test of that case, so every screen should have a picture to compare with in each. `tests/integration/visual_baselines/`
has 7 images (boot, library, light library, premium style, profile, stats, title), all at one width and in
English; Home, Explore, Upcoming, episode, social, notifications, diary, lists, import and export, themes and the
auth screens have none. The browser runs headless (`tests/integration/conftest.py:339`), but nothing shows it on
request.
**Goal:** every route in `main.py`'s `routes` dict has a baseline in dark and light, at a phone width and the
minimum width, plus one in the locale with the longest labels (measure it); `RENAR_SHOW_TEST_WINDOW=1` runs the
browser headed and is documented next to the test commands.

### Notes
- Harness: Playwright on `uv run web`; never pipe the server's stdout, or the page hangs while it starts.
- Profile UI tests click by pixel after a fixed scroll.
- Look at every new baseline for private data before committing it.

## B32. Run the rendered UI suite on Android too

**Added:** 2026-11-21 · Area: Tests (rendered UI)
**Why:** every system the app ships for should get the same rendered tests. Android is the target Renar ships to users, yet every rendered test drives
the web build; nothing runs the APK.
**Goal:** a `device` marker runs the same flows and baselines against the APK on the emulator (`-no-window` by
default), through a target-neutral driver shared with the web suite, and must pass before a bump.

### Notes
- An emulator does it: adb installs and starts the APK, and takes the log and the screenshots.
- `adb shell input tap` doesn't touch the host's mouse.
- Android baselines get their own folder.

## B35. Set logging up to the standard

**Added:** 2026-11-21 · Area: Logging
**Why:** the app's log should be one named logger tree (`renar.*`) with `propagate = False`,
the format `%(asctime)s [%(levelname)-8s] %(name)s: %(message)s` with `datefmt="%Y-%m-%d %H:%M:%S"`, and the level
from `LOG_LEVEL`. `main.py:25` configures the root logger at a fixed `logging.INFO` with
`%(asctime)s %(levelname)s %(name)s: %(message)s`, and modules log under bare module names (`api_client`,
`views.title.title_view`), so the app's lines mix with every library's.
**Goal:** every app log line is under `renar.*`, in the standard format, at the level `LOG_LEVEL` sets (INFO by
default), with libraries at WARNING.

### Notes
- Keep `async_logging.configure()` (logging off the UI thread, design decision "The UI loop is kept
  responsive"); change what it is given.
- `logging.getLogger(__name__)` is used everywhere: a `get_logger(__name__)` helper that prefixes `renar.` keeps
  the change mechanical. Grep the tests that assert logger names with `caplog`.

## B47. Rename `master` to `main` on both forges

**Added:** 2026-11-21 · Area: Repository
**Why:** new branches are called `main`, and this repository's is still `master`, on GitHub and GitLab and in what
`CONTRIBUTING.md` and `docs/development.md` tell people to branch from and push to.
**Goal:** `main` everywhere, `master` gone, and every doc, workflow and script that names the branch updated.

### Notes
- Together with renar-backend, so that both repositories read the same.
- GitHub: rename it in the settings, which keeps redirects. GitLab: create `main`, make it the default, move the
  protection, delete `master`.
- `grep -rn master` over the docs, `.github/workflows/` and `scripts/` first.

## B53. No pause on the first visit to a screen in the app's first seconds

**Added:** 2026-11-24 · Area: Start-up
**Why:** screens are loaded in the background after the start (`prewarm.py`). Someone who opens a screen before its
turn still waits for it to load, and the UI can pause meanwhile, most on a cold disk or a slow phone.
**Goal:** opening any screen in the first seconds shows a loading state at once and never freezes.

### Notes
- `prewarm.load_screens` goes in a fixed order; a route asked for could jump the queue and load off the UI loop.
- The rendered tests wait for `prewarm.DONE_MESSAGE` before checking for freezes, so they don't see it: the fix needs
  a test that doesn't wait.

## B54. Crop and shrink images on the device before uploading

**Added:** 2026-11-25 · Area: Device-side work
**Why:** avatars, backgrounds, posters, backdrops and stills are uploaded as picked, as base64, and the server decodes
up to 50 megapixels, crops and shrinks them (`media/image_utils.py` in renar-backend). A phone photo costs the server
its memory and CPU, and the user several MB, for a much smaller picture.
**Goal:** the app sends a cropped JPEG at its final size; uploads are faster and the server only re-checks a small file.

### Notes
- The server must keep decoding and re-encoding everything: it removes metadata and can't trust a client.
- `image_meta.py` already turns photos upright with Pillow; `image_position_dialog.py` has the crop.
  `edit_profile_view.py`, `premium_view.py` and `title/image_pickers.py` upload.
- Limits: `POSTER_MAX` 800x1200, `BACKDROP_MAX` 1280x720 in `routers/media.py`; the avatar's are in `routers/auth.py`.
  Grep them when promoting; the app shouldn't hold a second copy that can drift.
- No gain in the web app, where the app's Python runs on a server. Off the UI loop; an unreadable photo is sent as is.
- Measure first: how many uploads, and the server's time and memory for each. Nothing here was measured.

## B55. Compute personal statistics on the device

**Added:** 2026-11-25 · Area: Device-side work
**Why:** `GET /stats` loads the whole library and every watch date of the user on each visit (`routers/stats.py` in
renar-backend) and counts in Python.
**Goal:** Stats is computed by the app from data it has, works offline, and costs the server nothing.

### Notes
- Needs the whole watch history on the device: do it with or after B56's local copy, otherwise it downloads more than it
  saves.
- Must give the same numbers as the server, which still needs them for profiles and ranking: shared test cases for both.
- Ranking, community ratings and other users' numbers stay on the server: a client could make them up.
- The cheaper alternative is SQL aggregates instead of Python loops in `get_stats`; measure both.
- Local days: renar-backend's items 59 and 61 first (TODO item 51, the frontend half, is done).

## B56. Search and filter the library on a local copy

**Added:** 2026-11-25 · Area: Device-side work
**Why:** every library page, filter and search is a request; search runs `ILIKE` over titles and over JSON in
`tmdb_cache` for each one (`list_media` in renar-backend).
**Goal:** the app keeps the account's library in a local database, searches and filters it at once and offline, and only
asks the server for what changed.

### Notes
- Probably the biggest saving and the most work: sync by `updated_at`, deletions (there is no record of them today),
  translated titles, several accounts on a device, sign-out erasing the copy, a schema version.
- `GET /events` already announces `library_changed`; `GET /media/keys` is the one full, light list.
- The web app has no per-visitor disk: it keeps using the server.
- Related: renar-backend's item 45 (page size caps) must leave a way to sync.

## B57. Unpack and filter import files on the device

**Added:** 2026-11-25 · Area: Device-side work
**Why:** an import uploads the whole export (up to 200 MB) and the server holds it in memory, unpacks it and reads it
(`routers/imports.py`, `users/tvtime_import.py` in renar-backend), with at most 5 uploads at once on a machine with 1 GB.
A TV Time export is mostly files Renar never reads: addresses, devices, tokens, notifications.
**Goal:** the app reads the file and sends only the rows the import needs; uploads are small and the rest never leaves
the device.

### Notes
- A privacy gain too: the policy could say the rest of the file isn't sent.
- The eleven files used are listed in `tvtime_import.py`; a Renar export is `.7z` (`py7zr`, native parts: check Android).
- Matching against TMDB stays on the server: the API key and the shared catalog are there.
- The server keeps validating every row and its limits, and keeps taking whole files for the web app and older versions.
- Needs an endpoint for rows, so a backend half too.

## B58. Load posters straight from TMDB

**Added:** 2026-11-25 · Area: Device-side work
**Why:** every catalog picture goes through the server's `/images/` routes, which fetch, store and serve it:
bandwidth, disk and up to 40 threads.
**Goal:** the owner has decided, and if yes, the app loads TMDB's images from `image.tmdb.org` and the `/images/`
routes stay only as the fallback.

### Notes
- **Not recommended:** TMDB would see each user's IP address and what they look at, and the privacy policy says "images
  are fetched by our server, so your device doesn't contact them". It would need new legal texts and telling users.
- The `/images/` routes also give one address for the web app, which avoids cross-origin trouble (`serve_web.py`).
- Images are immutable and sent with a one-year cache: check first how many requests Cloudflare answers without
  reaching the server, and let it cache more. That may give the saving without the cost.
- `ApiClient.poster_src` is the one place that builds the addresses.

## B59. Loading rings keep the other look's frames after a light/dark switch

**Added:** 2026-11-29 · Area: Visual
**Why:** the spinning rings of the sign-in, sign-up and confirm e-mail screens (`animated_logo`, shown while a request
runs) pick their frames when they are built. A switch while one is spinning keeps the other look's rings until the
screen is built again.
**Goal:** the rings take the new look's frames at once, the way the mark does since item 41.

### Notes
- `animated_logo` and `pulsing_logo` keep their frames in the loop's closure. `interactive_mark`'s `set_look` and
  `look_changed` (`branding/__init__.py`) are the pattern to copy.

## B68. Send the browser's UTC offset from the web app

**Added:** 2026-12-16
**Why:** the web app sends no clock (`ApiClient.sends_clock` is off in `api_client.py`, because the web app runs in a
server process whose clock isn't the visitor's), so the backend counts Stats days, the Activity drill-down and the
diary in UTC for web users. A visitor east of UTC who watches something between local midnight and UTC midnight sees
it on the previous day; the native apps send `X-UTC-Offset` and are right. Found on 2026-12-16 when
`tests/integration/test_e2e_stats.py::test_activity_drilldown_renders_streak_bar` failed just after local midnight
(the test now expects the UTC day, which is what the web app shows today).
**Goal:** a web visitor's days follow their own clock, as on the phone.

### Notes
- The browser knows its offset (`new Date().getTimezoneOffset()`); Flet's page may expose it, or a small client
  hook can send it once per session. The backend already takes `X-UTC-Offset` and `utc_offset` (stats).
- Once done, revert the UTC expectation in `test_activity_drilldown_renders_streak_bar` to the local day.

## B70. Write Arabic, Hebrew, Hindi and Thai on the pictures to share

**Added:** 2026-12-28 · Area: Sharing
**Why:** the share cards place one letter after the other from left to right (`rust/crates/platform/share/src/font.rs`).
Arabic and Hebrew run the other way, and in Arabic, the scripts of India, Thai, Khmer, Burmese and others the letters
change or move with their neighbours. So these are treated as letters no font has: a title takes the app's own name for
it, and a comment loses them, or reads "…" when nothing else is left.
**Goal:** such a title or comment is written on the card as the app's own screens show it.

### Notes
- `needs_shaping` in `letters.rs` lists the scripts. The device's fonts for them exist on Windows (Segoe UI, Nirmala UI,
  Leelawadee UI) and Android (Noto); Poppins itself has Devanagari.
- Measured on 2026-12-28 in a small program built as the app is: `rustybuzz` 0.20.1 and `unicode-bidi` 0.3.18 add
  0.52 MB. Check first which shaping crate is kept up.
- Widths, ink and outlines would go by runs of shaped letters instead of single ones, each line put in order after it is
  broken, and Thai broken by a dictionary or between letter groups.

## B71. Name the Windows program "Renar" in its product name too

**Added:** 2026-12-29 · Area: Windows packaging
**Why:** Properties, Details of `renar.exe` shows "renar-rust" as the product name; its description and icon are right.
dx takes it from `name` in `rust/crates/app/renar/Dioxus.toml`, which also names the build folders and the Android
project.
**Goal:** the product name reads "Renar".

### Notes
- The paths that carry the old name: `git grep renar-rust rust`. Seen in 0.31.1 and 0.32.0.

## B72. Fill the season bar for series that number their episodes on

**Added:** 2026-12-29 · Area: Home
**Why:** `season_share` (`rust/crates/ui/home/src/progress.rs`) takes the next episode's number for its place in the
season. Where the numbers go on from one season to the next, season 2 begins at, say, 13 of 12, and its bar is full.
**Goal:** the bar shows how much of that season is watched.

### Notes
- The server would have to send the season's first number, or how many of its episodes were watched.
