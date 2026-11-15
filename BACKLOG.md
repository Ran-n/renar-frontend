[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/11/14 16:40:50.486066 )
[//]: # (+ Revised: 	2026/11/14 16:40:50.486066 )
[//]: # ( ---------------------------------------------------------------------- )

# Backlog

Ideas worth keeping that don't block 1.0 and aren't planned yet. Planned
work (everything that blocks 1.0) lives in `TODO.md`; nothing here is picked
up by "do next". Items are light on purpose: the full spec is written when
an item is promoted to `TODO.md`, against the code as it is then. Items
parked from `TODO.md` on 2026-11-14 keep their original text under Notes.

Next backlog number: 23

## Index

- [B1. `image_disk_cache.py` uses SHA-256, not blake3, for local cache filenames](#b1-image_disk_cachepy-uses-sha-256-not-blake3-for-local-cache-filenames)
- [B2. Home progress indicator: persistent season/series tag, not just color](#b2-home-progress-indicator-persistent-seasonseries-tag-not-just-color)
- [B3. Concerts and live events](#b3-concerts-and-live-events)
- [B4. Museums and works of art](#b4-museums-and-works-of-art)
- [B5. Monuments, landmarks, and cities visited](#b5-monuments-landmarks-and-cities-visited)
- [B6. Loading screen briefly blanks before the first real screen appears](#b6-loading-screen-briefly-blanks-before-the-first-real-screen-appears)
- [B7. Home black screen on first load, root cause unconfirmed](#b7-home-black-screen-on-first-load-root-cause-unconfirmed)
- [B8. Username text readability redesign](#b8-username-text-readability-redesign)
- [B9. Ranking view only has one metric to show; no badges yet](#b9-ranking-view-only-has-one-metric-to-show-no-badges-yet)
- [B10. Reviewer badge: consider a custom mark instead of the plain star](#b10-reviewer-badge-consider-a-custom-mark-instead-of-the-plain-star)
- [B11. No admin panel for the frontend surface itself](#b11-no-admin-panel-for-the-frontend-surface-itself)
- [B12. Registration needs a phone number field and confirmation code step](#b12-registration-needs-a-phone-number-field-and-confirmation-code-step)
- [B13. Share — add a deep link to the image cards already shipped](#b13-share--add-a-deep-link-to-the-image-cards-already-shipped)
- [B14. Social login: Continue with Google / Continue with Apple](#b14-social-login-continue-with-google--continue-with-apple)
- [B15. Recommendation feed](#b15-recommendation-feed)
- [B16. Payment processor decision: Paddle](#b16-payment-processor-decision-paddle)
- [B17. Ads for non-premium users — parked, not recommended for now](#b17-ads-for-non-premium-users--parked-not-recommended-for-now)
- [B18. iOS build has no verified path](#b18-ios-build-has-no-verified-path)
- [B19. Web build isn't hosted anywhere yet](#b19-web-build-isnt-hosted-anywhere-yet)
- [B20. Marketing landing page (`landing/`) not deployed](#b20-marketing-landing-page-landing-not-deployed)
- [B21. Cover the diary, season grades and review reactions in the live-backend tests](#b21-cover-the-diary-season-grades-and-review-reactions-in-the-live-backend-tests)
- [B22. Library filter: only what my streaming services have where I am](#b22-library-filter-only-what-my-streaming-services-have-where-i-am)

## Using the backlog

- Write for someone who has never seen the conversation: what happens today,
  what is wrong with it, and the result wanted.
- Number new items with "Next backlog number" (B1, B2, …), add them at the
  end, then increase that number. Deleting leaves a gap; nothing is renumbered.
- Keep the Index in file order: one `- [B<n>. title](#anchor)` line per item;
  update it whenever an item is added, retitled or deleted.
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

## B9. Ranking view only has one metric to show; no badges yet

**Added:** 2026-11-14 · Area: Features
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

UI half of
the backend entry in renar-backend's `TODO.md`.
`views/ranking_view.py` already renders whatever leaderboards
`/stats/ranking/metrics` returns (a tab strip appears once there's more
than one), so no frontend rework is needed to show additional
time-based rankings (shows vs. movies, per-show, per-franchise, per-
genre) once the backend adds them. A TV Time-style unlockable
**badge/achievement shelf** is a separate, currently nonexistent UI
surface — distinct from the existing single premium/verified badge
rendered via `branding.py`'s `badge_icon()`/`premium_icon()` — blocked
on the backend's `Achievement`/unlock data model landing first.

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

## B13. Share — add a deep link to the image cards already shipped

**Added:** 2026-11-14 · Area: Planned features
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

Share buttons on the title page, season row, library cards, episode page,
and comment tiles (`share.py`, `share_image.py`) build a branded PNG and
hand it to the native share sheet (`ft.Share.share_files`), falling back
to a clipboard image copy where the share sheet isn't available
(`ft.Clipboard.set_image`; desktop gets neither today). Title/episode/
season cards are a full-bleed backdrop (or episode still) with a bottom
scrim, an elevated poster tile, and a grade badge — Renar's community
average, falling back to TMDB, or the viewer's own rating when they turn
on "My rating on share cards" in Profile; season cards carry the viewer's
season grade once given. Comment cards lead with the show/film poster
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
`renar-backend/TODO.md`'s Share entry for the still-open
redirect-endpoint half, once there's a real destination to point it at.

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

## B20. Marketing landing page (`landing/`) not deployed

**Added:** 2026-11-14 · Area: Publishing (app stores, web, going public)
**Why / Goal:** free-form text carried over from `TODO.md`, kept whole under Notes; split it into
Why and Goal when the item is promoted.

### Notes

Static
HTML/CSS mockup-turned-real-page exists at `landing/index.html`, matches
the Claude Design mockup approved 2026-09-03, verified responsive at
desktop/phone widths. Not yet hosted anywhere — needs a static host (e.g.
Cloudflare Pages, given DNS is already on Cloudflare) wired to `renar.app`
root. Content placeholders still open: `[PREMIUM PRICE]`, beta-tester/
titles-tracked/episodes-logged stats, `[CONTACT EMAIL]`, and real Privacy
Policy/Terms of Service pages (the latter also blocks the Play Console
listing — see below). Nav/footer/CTA links are inert `#` placeholders
until `app.renar.app` and the legal pages exist.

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

- Visual baselines for the new share cards (`tests/test_share_image.py`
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
