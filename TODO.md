[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/11/09 11:43:55.422000 )
[//]: # (+ Revised: 	2026/11/09 11:49:50.837323 )
[//]: # ( ---------------------------------------------------------------------- )

# TODO

The backlog. Each item is self-contained: reading it alone is enough to
implement it fully, without asking anything. Work top to bottom unless an item
says otherwise.

Every item carries a tag line: `[Blocking for 1.0]`, `[Future]` or `[Pending
manual review]`. "1.0" means the next major version bump (first
stable/public release), not the next minor/patch. `[Pending manual review]`
marks an item whose code is done and tested and only a one-time human action
is left (buying an account, safeguarding a credential). Done or dropped items
are deleted, never marked done: history lives in git, `CHANGELOG.md` and
`docs/design-decisions.md`. Some items are the frontend half of an item in
renar-backend's `TODO.md`. Items moved over from the old `docs/backlog.md`
keep their original free-form text; rewrite one into the template below
before implementing it.

Next item number: 32

## Index

1. [`image_disk_cache.py` uses SHA-256, not blake3, for local cache filenames](#1-image_disk_cachepy-uses-sha-256-not-blake3-for-local-cache-filenames)
2. [Home progress indicator: persistent season/series tag, not just color](#2-home-progress-indicator-persistent-seasonseries-tag-not-just-color)
3. [Concerts and live events](#3-concerts-and-live-events)
4. [Museums and works of art](#4-museums-and-works-of-art)
5. [Monuments, landmarks, and cities visited](#5-monuments-landmarks-and-cities-visited)
6. [Loading screen briefly blanks before the first real screen appears](#6-loading-screen-briefly-blanks-before-the-first-real-screen-appears)
7. [Home black screen on first load, root cause unconfirmed](#7-home-black-screen-on-first-load-root-cause-unconfirmed)
8. [Username text readability redesign](#8-username-text-readability-redesign)
9. [Ranking view only has one metric to show; no badges yet](#9-ranking-view-only-has-one-metric-to-show-no-badges-yet)
10. [Reviewer badge: consider a custom mark instead of the plain star](#10-reviewer-badge-consider-a-custom-mark-instead-of-the-plain-star)
11. [No admin panel for the frontend surface itself](#11-no-admin-panel-for-the-frontend-surface-itself)
12. [Registration needs a phone number field and confirmation code step](#12-registration-needs-a-phone-number-field-and-confirmation-code-step)
13. [Diary view — chronological watch/activity log](#13-diary-view--chronological-watchactivity-log)
14. [Reviews: like/dislike and share buttons](#14-reviews-likedislike-and-share-buttons)
15. [Chronological comments view](#15-chronological-comments-view)
16. [Configurable library page size (premium)](#16-configurable-library-page-size-premium)
17. [Share — add a deep link to the image cards already shipped](#17-share--add-a-deep-link-to-the-image-cards-already-shipped)
18. [Share image: whole-show episode grade grid, not just the headline rating](#18-share-image-whole-show-episode-grade-grid-not-just-the-headline-rating)
19. [Per-season grading (once a season is fully watched)](#19-per-season-grading-once-a-season-is-fully-watched)
20. [Share image: option to grade with the viewer's own rating, not just the app's aggregate](#20-share-image-option-to-grade-with-the-viewers-own-rating-not-just-the-apps-aggregate)
21. [Social login: Continue with Google / Continue with Apple](#21-social-login-continue-with-google--continue-with-apple)
22. [Recommendation feed](#22-recommendation-feed)
23. [Payment processor decision: Paddle](#23-payment-processor-decision-paddle)
24. [Ads for non-premium users — parked, not recommended for now](#24-ads-for-non-premium-users--parked-not-recommended-for-now)
25. [Play Console listing not built out yet](#25-play-console-listing-not-built-out-yet)
26. [iOS build has no verified path](#26-ios-build-has-no-verified-path)
27. [Web build isn't hosted anywhere yet](#27-web-build-isnt-hosted-anywhere-yet)
28. [Marketing landing page (`landing/`) not deployed](#28-marketing-landing-page-landing-not-deployed)
29. [No store listing assets exist](#29-no-store-listing-assets-exist)
30. [Publish APK builds to the backend from the build command](#30-publish-apk-builds-to-the-backend-from-the-build-command)
31. [Add an in-app Update button on Android](#31-add-an-in-app-update-button-on-android)

## Adding an item

- Write for someone who has never seen the conversation: what happens today,
  what should happen instead, and why each non-obvious decision was made.
- Be concrete: real file paths, names, sizes, colours, keys. No open "maybe";
  if the implementer must choose, say how to choose and how to check.
- Use the template below. Implementation is a numbered list of steps in the
  order to do them; Done when is a checklist.
- Number it with "Next item number" above, then increase that number.
- File order is priority: the first item is the next one to do.
- Numbers ascend in file order. Deleting leaves a gap; when adding at the top
  or moving an item breaks the order, renumber every item in file order (from
  the lowest number in use) and update every reference to them.
- Keep the Index in file order: one `<n>. [title](#anchor)` line per item;
  update it whenever an item is added, retitled, moved or deleted.
- Screenshots go in `docs/todo/<n>-<slug>.png`, linked from the item.
- Split anything bigger than one sitting into items that ship alone.

## Implementing an item

1. Read the whole item and every file it names; check `git status` first.
2. If the code has drifted from the item, adapt and note it; if the item
   contradicts a newer decision, ask before building.
3. Do the Implementation steps in order.
4. Write the listed tests, plus any others the change needs.
5. Lint, format, update file headers and run the full test suite until clean.
6. For visible changes, run the app and check it in the states the item names.
7. Update the listed docs; write the changelog line when committing.
8. Tick every Done when line, with evidence.
9. Delete the item, its Index line and its screenshots; add follow-up work as
   new items.

## Template

```markdown
## <n>. <short imperative title>

**Why:** what happens today and what is wrong with it.
**Goal:** the result, as the user will see it.

### Behaviour
- One bullet per case, edge cases included.

### Out of scope
- What this item deliberately doesn't change.

### Implementation
1. `<path>`: what changes and why.

### Tests
- `<test file>`: each case and what it proves.

### Docs
- `<doc file>`: what to change. Changelog: "<line>".

### Done when
- [ ] Checkable result.
```

---

## 1. `image_disk_cache.py` uses SHA-256, not blake3, for local cache filenames

**[Future]** · Area: Flagged during 2026-07-21 full sweep, not fixed (owner decision needed)

See renar-backend's `docs/design-decisions.md` ("Frontend
disk cache keys: SHA-256 of the URL, not the server's blake3 hash") for
the full reasoning — left as SHA-256 because `blake3` has no published
PyPI wheels for the Android/iOS targets this app ships to, and the
algorithm choice has no correctness/performance impact either way (this
is a cache-key derivation, not a security-sensitive hash).

## 2. Home progress indicator: persistent season/series tag, not just color

**[Future]** · Area: Performance / responsiveness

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

## 3. Concerts and live events

**[Future]** · Area: Next iteration: new trackable media types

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

## 4. Museums and works of art

**[Future]** · Area: Next iteration: new trackable media types

Track visits to museums/exhibitions and
individual works of art seen. Similar shape problem to concerts: no
TMDB id, no episodes, a work of art may not have a fixed "release
date" (e.g. undated or centuries-old pieces), and a museum visit may
cover many works at once (visit-level vs. work-level tracking need to
be reconciled). Needs its own data source for artwork/exhibition
metadata (e.g. Wikidata/Wikimedia Commons structured data, or a
museum-specific API such as the Rijksmuseum, Met, or Art Institute of
Chicago APIs) — not yet researched in depth.

## 5. Monuments, landmarks, and cities visited

**[Future]** · Area: Next iteration: new trackable media types

Track travel-style
"been there" items — monuments, landmarks, cities/places visited —
same shape problem again: no TMDB id, no release date, and place-level
data spans a huge range of granularity (a city vs. a single monument
within it). Candidate data sources: Wikidata/Wikipedia (structured
place data, coordinates, images) or OpenStreetMap/Nominatim for
landmark lookup; not yet researched in depth.

## 6. Loading screen briefly blanks before the first real screen appears

**[Future]** · Area: Startup / loading screen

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

## 7. Home black screen on first load, root cause unconfirmed

**[Future]** · Area: Bugs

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

## 8. Username text readability redesign

**[Future]** · Area: Visual design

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

## 9. Ranking view only has one metric to show; no badges yet

**[Future]** · Area: Features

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

## 10. Reviewer badge: consider a custom mark instead of the plain star

**[Future]** · Area: Features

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

## 11. No admin panel for the frontend surface itself

**[Future]** · Area: Admin / operations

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

## 12. Registration needs a phone number field and confirmation code step

**[Future]** · Area: Login / register screen (`views/auth/auth_views.py`)

UI half of the backend entry in renar-backend's `TODO.md`:
there's no phone number field in the register form at all today. Once
the backend supports it, the frontend needs a phone input (with
country-code handling) on the register screen and the same kind of
code-entry step as email confirmation, for whichever SMS-verification
flow the backend ends up with. Blocked on the backend's phone field +
SMS-sending + verification-endpoint work landing first, and on the open
question there of whether phone confirmation is required or optional.

## 13. Diary view — chronological watch/activity log

**[Future]** · Area: Planned features

A Letterboxd-style
diary: reverse-chronological log of everything watched/completed, with the
date marked. No equivalent today (`stats_activity_view.py` is a chart, not
a log). Minimum shape: flat list of watch events (film/episode title,
poster, date, rating if any), filterable by type and date range. Needs a
new backend endpoint (e.g. `GET /diary`) and a new frontend view. See
`renar-backend/TODO.md`.

## 14. Reviews: like/dislike and share buttons

**[Future]** · Area: Planned features

`views/title/reviews_widget.py`
ships review composing/editing/deleting but no engagement actions — unlike
the Comments thread (`comments_widget.py`), which already has like/
dislike toggles and per-comment share cards (see the Share entry below).
Add the same like/dislike row and a share button (reusing `share.py`/
`share_image.py`'s card-building pattern) to each review tile. Needs
backend support first — reviews have no like/dislike endpoint or table
today, unlike comments (`comment_likes`) — see renar-backend's
`TODO.md`.

## 15. Chronological comments view

**[Future]** · Area: Planned features

The existing comments thread
(`views/title/comments_widget.py`) renders in the order the server returns
them. Add a sort toggle (oldest first / newest first). Backend needs
`?sort=asc|desc` on `GET /media/{id}/comments`; frontend adds a toggle in
the comments header. See `renar-backend/TODO.md`.

## 16. Configurable library page size (premium)

**[Future]** · Area: Planned features

`_PAGE_SIZE` is hardcoded
to `60` in `library_view.py`. Allow premium users to change items per page
in the Library (premium-gated, visually dimmed/locked for free users).
Persisted locally or server-side. Passed as `limit` param to
`api.list_media()`. See `renar-backend/TODO.md` if persisted server-side.

## 17. Share — add a deep link to the image cards already shipped

**[Future]** · Area: Planned features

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
`renar-backend/TODO.md`'s Share entry for the still-open
redirect-endpoint half, once there's a real destination to point it at.

## 18. Share image: whole-show episode grade grid, not just the headline rating

**[Future]** · Area: Planned features

Show/episode share cards (`share_image.py`) currently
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

## 19. Per-season grading (once a season is fully watched)

**[Future]** · Area: Planned features

No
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
`TODO.md` for the matching entry) before any frontend UI (a rate
control on the season header, and the Season share card's grade gauge
would start reading from it) can land. Not blocking.

## 20. Share image: option to grade with the viewer's own rating, not just the app's aggregate

**[Future]** · Area: Planned features

The share card's grade badge defaults to
Renar's community average, falling back to TMDB's when Renar has none
yet (see title_view.py's `renar_avg`/`vote` precedence, resolved by the
caller and passed as `rating`/`rating_source`) — same as the headline
score shown on the title page itself. There's no way to instead put
*your own* personal rating on the shared image, the way the card
briefly did before this rework. `share_title_card`/`build_title_card`
already take an explicit `rating`/`rating_source` pair, so this is now
just a call-site toggle (or a second share-card variant) away, not a
signature change.

## 21. Social login: Continue with Google / Continue with Apple

**[Future]** · Area: Planned features

Not
committed — revisit once signup-funnel data shows password-registration
drop-off is a problem worth solving. `auth_views.py` (buttons + OAuth flow),
new `ApiClient` methods hitting `/auth/google` and `/auth/apple`. Apple
requires a paid Apple Developer account; defer if Android/web-only for now.
New `GOOGLE_CLIENT_ID` / `APPLE_*` entries in `.env.example`. See
`renar-backend/TODO.md` for the matching backend-side work.

## 22. Recommendation feed

**[Future]** · Area: Planned features

Endless-scroll personalized feed (swipe through
recommendations). Depends on backend taste-inferer/recommendation endpoint.
New feed view with implicit signal capture (dwell time, skip) and explicit
capture (like/save/dismiss) per card. See `renar-backend/TODO.md`.

## 23. Payment processor decision: Paddle

**[Future]** · Area: Monetization (parked)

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

## 24. Ads for non-premium users — parked, not recommended for now

**[Future]** · Area: Monetization (parked)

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

## 25. Play Console listing not built out yet

**[Blocking for 1.0]** · Area: Publishing (app stores, web, going public)

**Context:** Not yet scheduled. General launch prep (HTTPS, privacy policy, payments,
hosting) is tracked in renar-backend's `TODO.md`; this is the
store-packaging half. Domain (`renar.app`) is registered.

Upload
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

## 26. iOS build has no verified path

**[Future]** · Area: Publishing (app stores, web, going public)

`flet build ipa` needs Xcode, i.e.
macOS (or a macOS CI runner like Codemagic/GitHub Actions) — not
confirmed available. Apple Developer Program account ($99/yr) not
created yet. Worth confirming a build path exists before assuming an
App Store release is scoped the same as the Android one.

## 27. Web build isn't hosted anywhere yet

**[Future]** · Area: Publishing (app stores, web, going public)

`flet-web` is already wired for
local `flet run --web`/`serve_web.py` (see the dependency-group comment
in `pyproject.toml:24-32`), but `flet build web` output has never been
deployed. Domain split decided 2026-09-03 (see `docs/design-decisions.md`):
`renar.app` root serves the static marketing landing page (`landing/`),
`app.renar.app` serves this build, pointed at the production backend, not
localhost — blocked on the HTTPS item in the backend backlog.

## 28. Marketing landing page (`landing/`) not deployed

**[Future]** · Area: Publishing (app stores, web, going public)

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

## 29. No store listing assets exist

**[Blocking for 1.0]** · Area: Publishing (app stores, web, going public)

Icon, feature graphic, phone/tablet
screenshots, short/long descriptions, and Google's content-rating
questionnaire are all unstarted for both stores.

## 30. Publish APK builds to the backend from the build command

**[Blocking for 1.0]**

**Why:** the user wants the app to update itself with one button (item 31).
For that the backend must hold each new APK. Today `uv run build apk --split`
writes `build/apk/renar-frontend-<abi>.apk` (arm64-v8a, armeabi-v7a, x86_64)
plus a universal `renar-frontend.apk`, and the only way off the machine is
`--tg`, which sends the arm64 file to Telegram (`launcher._send_apk_to_telegram`).
Do this **after renar-backend `TODO.md` item 254**, which adds the
`POST /admin/app-releases` upload endpoint.

**Goal:** `uv run build apk --split --publish fixed the crash` builds as
usual, then uploads all three per-ABI APKs to the backend the build points at,
with the version from `pyproject.toml` and the trailing words as release
notes, and prints one line per upload. The build also stamps which channel it
is (`apk`, `aab`, …) so the app knows whether it may self-update.

### Behaviour
- Uploads go to the backend this build is compiled against
  (`RENAR_BUILD_API_URL`, the value `_stamp_api_url()` freezes into
  `_api_url.py`), so a dev build never lands on the prod backend and vice versa.
- Each `build/apk/renar-frontend-<abi>.apk` for `<abi>` in `_ANDROID_ABIS` is
  posted as platform `android-<abi>`; the universal `renar-frontend.apk` is
  skipped (installed apps ask for their own ABI).
- Output per file: `published android-arm64-v8a 0.23.0 (31.4 MB)`; an
  idempotent 200 prints `already published android-arm64-v8a 0.23.0 (same file)`.
- Words after `--publish` up to the next flag are the notes (same parsing as
  `--tg`); none → no notes. `--publish` and `--tg` can be combined.
- Refusals, each a `SystemExit` with the reason, **before** the slow build where possible:
  - target isn't `apk` → "--publish is only supported for `uv run build apk`".
  - `--split` missing → "--publish needs --split (one APK per ABI)".
  - Release-signing env vars (`RENAR_ANDROID_KEYSTORE_PATH` etc.,
    `launcher._ANDROID_*_ENV`) not all set → "--publish needs release signing;
    a debug-signed APK can't update a release-signed install". Android
    refuses an update signed with a different key, so publishing one would
    give every phone a failed install.
  - Admin credentials missing from keyring service `renar-backend-admin`
    (keys `username`, `password`) → message with the exact
    `keyring.set_password(...)` setup commands (same style as the Telegram
    comment). Stored in the OS credential manager, never in `.env`, like the
    Telegram token.
- Upload failures stop the command with the HTTP status and response body:
  401 → "admin credentials rejected", 409 → "0.23.0 is already published for
  <platform> with different content — bump the version", network error → the
  exception text. A failure after some ABIs succeeded lists which were
  published, so a re-run (idempotent) is safe.
- Every build (any target) stamps `src/renar_frontend/_build_channel.py` with
  `channel = "<target>"` (`apk`, `aab`, `web`, `windows`, …), the same way
  `_stamp_app_version()` stamps `_version.py`. A source run has no stamp →
  `build_channel()` returns `"source"`.

### Out of scope
- The in-app check and install (item 31).
- Publishing `.aab`/Play builds (Play updates them itself).
- Forge releases.

### Implementation
1. `src/renar_frontend/launcher.py`: add `_stamp_build_channel(target)`
   next to `_stamp_app_version()`, called in `build()` once `target_platform`
   is known (move the stamp calls after target parsing if needed).
2. `src/renar_frontend/api_client.py`: add `build_channel() -> str` next to
   `frontend_version()` (import `_build_channel.channel`, `ImportError` →
   `"source"`, logged at DEBUG).
3. `.gitignore`: add `src/renar_frontend/_build_channel.py` next to the
   existing `_version.py`/`_api_url.py` lines (build-time stamps are never
   committed).
4. `src/renar_frontend/launcher.py`: parse `--publish [notes…]` exactly like
   `--tg` (factor the shared "flag + free-text message" parsing into one
   helper used by both — DRY); run the refusal checks before
   `_run_flet_build()`; after `_verify_android_dependencies_bundled`, call new
   `_publish_apks(notes)`.
5. `src/renar_frontend/launcher.py`: `_publish_apks(notes)` — reads keyring,
   for each ABI posts multipart with `httpx` (timeout 300 s, streamed file),
   prints results, raises `SystemExit` per the rules above. Named logger, no `print` for errors beyond the final CLI line convention the file already uses.
6. `ruff format` / `ruff check` (fix by hand); `metadata -c` on new files, `-m` on edited.

### Tests
- `tests/test_launcher_build_tooling.py`:
  - `test_publish_rejects_non_apk_target`, `test_publish_requires_split`,
    `test_publish_requires_release_signing`, `test_publish_requires_keyring_credentials`
    — each exits before `_run_flet_build` is called (monkeypatched to fail if reached).
  - `test_publish_notes_parsing` and `test_publish_and_tg_together`.
  - `test_publish_maps_files_to_platforms_and_skips_universal` (tmp `build/apk`, `httpx.MockTransport` records requests).
  - `test_publish_409_reports_bump_version`, `test_publish_partial_failure_lists_published`.
  - `test_stamp_build_channel_writes_target` and `test_build_channel_defaults_to_source`.
- `tests/integration/test_contract.py`: `test_admin_app_release_upload_contract`
  — against the live backend, upload a tiny `PK\x03\x04`-prefixed file as a
  throwaway version (`0.0.1`), assert the response shape `_publish_apks`
  relies on, then delete it through `POST /admin/app-releases/{id}/delete`
  (always, in a `finally`).

### Docs
- `README.md` build section: `--publish`, its preconditions and the keyring setup.
- `docs/design-decisions.md`: "Build channel is stamped at build time" (Why:
  Play builds must never self-update; there's no runtime way to tell an aab
  install from an apk install).
- `CHANGELOG.md` `[Unreleased]`: "Added: `uv run build apk --split --publish`
  uploads per-ABI APKs to the backend for in-app updates."

### Done when
- [ ] Listed tests pass; full `uv run pytest` green.
- [ ] A real `uv run build apk --split --publish` against the dev backend shows three rows on `/admin/app-releases`.
- [ ] `_build_channel.py` says `apk` after that build and `aab` after `uv run build aab`.
- [ ] Docs and changelog updated; ruff and metadata clean.

## 31. Add an in-app Update button on Android

**[Blocking for 1.0]**

**Why:** installing a new version today means opening Telegram, downloading
the APK there and installing it by hand. The user wants the app to say a new
version exists and update with one tap. Do this **after item 30 and
renar-backend `TODO.md` item 254**.

**Goal:** on a sideloaded Android install, Profile → About shows "App version
0.22.0 · 0.23.0 available" with an **Update** button. Tapping it downloads the
right APK with a progress line, checks it, and opens Android's own install
screen; after "Update" there, Renar restarts on the new version. A one-time
SnackBar on launch says a new version is out.

### Behaviour
- Runs only when `page.platform == ft.PagePlatform.ANDROID` **and**
  `build_channel() == "apk"`. Play (`aab`), web, desktop and source runs never
  check and the App version tile stays as today. Why: Google Play policy
  forbids self-updating outside Play, and the other targets aren't shipped.
- ABI from `platform.machine()`: `aarch64` → `arm64-v8a`, `armv7l`/`armv8l` →
  `armeabi-v7a`, `x86_64` → `x86_64`; anything else → no check, WARNING logged.
- Check = `api.latest_app_release("android-<abi>")` (`GET
  /app-releases/latest`, no auth needed), once after the first successful
  `server_info()` at startup and again on every Profile load (cached 10 min
  in the existing `api.cache_get/cache_set`).
- Newer version (integer-tuple compare against `frontend_version()`) → the
  **App version** tile (`views/profile/profile_view.py`, icon
  `PHONE_ANDROID`) subtitle becomes "0.22.0 · 0.23.0 available" and gains a
  trailing primary `FilledButton` "Update" (the tile itself stays non-clickable).
- Same or older version, 404, network error or 5xx → tile unchanged; the
  failure is logged at WARNING with the status (a background check isn't
  worth an error popup, but it's never swallowed unlogged).
- Launch SnackBar via `views.ui.make_notifier(page)`: "Renar 0.23.0 is
  available" with action "Update" (opens Profile). Shown once per version:
  the last announced version is persisted in `ft.SharedPreferences` key
  `update_announced_version`.
- Tapping **Update**: the button is replaced by `loading_row()` (the app's
  custom spinner, never `ft.ProgressRing`) and "Downloading… 42%". The
  download streams with `httpx` to `<StoragePaths application cache
  dir>/updates/renar-<version>-<abi>.apk.part`, then is checked against
  `size_bytes` and `sha256` (stdlib `hashlib`; no `blake3` wheel needed on
  Android) and renamed to `.apk`.
- Download state lives in a module-level `UpdateController` (one per app
  run), so leaving Profile doesn't cancel it and coming back shows the live
  progress; a second tap while downloading does nothing.
- Hash/size mismatch → file deleted, error notifier "The download was
  damaged. Try again." and the button returns. Network drop or full disk →
  `.part` deleted, error notifier "Couldn't download the update. Check your
  connection and try again.", logged at ERROR with the exception.
- Verified file → the new `apk_installer` service's `install(path)`:
  - Android hasn't allowed Renar to install apps → it opens the system
    "Install unknown apps" screen for Renar and returns `"needs_permission"`;
    the app shows "Allow Renar to install updates, then tap Update again."
  - Otherwise Android's install dialog opens; returns `"started"`. If the user
    cancels it, the app is still running and the button is back.
  - Any native error → returned as `"error:<message>"`, shown as "Couldn't
    start the installer." and logged at ERROR.
- On every startup, files in `updates/` other than the current latest's
  `.apk` are deleted, so old downloads don't pile up.
- All new strings in every locale: `i18n/translations.py` GL, PT, ES, EO (EN
  derives from the keys).

### Out of scope
- Play Store, iOS, web, Windows updates; forced/minimum-version updates.
- Release notes display beyond the SnackBar text (notes come from item 30 but
  aren't shown yet).
- Updating the backend (renar-backend `TODO.md` item 25).

### Implementation
1. `flutter_packages/apk_installer/` (new Flet service extension, modelled on
   the installed `flet_secure_storage` package: a Python `Service` subclass +
   a Dart package registering it): Dart method `install(path)` calling a
   Kotlin `MethodChannel` in `android/src/main/kotlin/com/breren/apk_installer/`
   that checks `packageManager.canRequestPackageInstalls()`, otherwise
   launches `Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES` with
   `package:<applicationId>`; else builds a `FileProvider` content URI
   (provider + `res/xml/apk_installer_paths.xml` covering the cache
   `updates/` dir) and starts `Intent.ACTION_VIEW` with type
   `application/vnd.android.package-archive` and
   `FLAG_GRANT_READ_URI_PERMISSION | FLAG_ACTIVITY_NEW_TASK`. Its
   `AndroidManifest.xml` declares `REQUEST_INSTALL_PACKAGES` and the provider.
2. `pyproject.toml`: register the extension the same way as
   `icon_theme_switcher` (Flutter path dependency) plus the Python side, so
   `_stage_flutter_extensions()` picks it up.
3. `src/renar_frontend/launcher.py` `_patch_android_manifest()` (or a new
   idempotent patch beside it): for `aab` builds add
   `<uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES"
   tools:node="remove"/>` (and the `tools` namespace) so Play builds never
   request the permission Play restricts; part of the rebuild-trigger contract
   like the other patches.
4. `src/renar_frontend/api_client.py`: `latest_app_release(platform) -> dict | None` (404 → `None`).
5. `src/renar_frontend/app_update.py` (new): `abi_for_machine()`,
   `is_newer(a, b)`, `UpdateController` (check, download with progress
   callback, verify, install, cleanup) — no Flet controls, so it's unit
   testable; named logger; every failure surfaces as a typed result the view maps to a message.
6. `src/renar_frontend/main.py`: after the startup `server_info()`, start the
   check in the background (never blocking first paint), run cleanup, show the
   one-time SnackBar.
7. `src/renar_frontend/views/profile/profile_view.py`: App version tile reads
   the controller's state (available / downloading % / idle) and renders the
   subtitle and trailing button; subscribes to progress updates and
   unsubscribes when the view is left.
8. `src/renar_frontend/i18n/translations.py`: every new string in GL, PT, ES, EO.
9. `ruff format` / `ruff check`; `metadata -c`/`-m`.

### Tests
- `tests/test_app_update.py` (new): `abi_for_machine` table; `is_newer`
  (`0.10.0` > `0.9.9`, equal, older); controller check skips on non-Android /
  non-`apk` channel / unknown ABI; download happy path (`httpx.MockTransport`)
  writes the file and reports progress; sha256 and size mismatch delete the
  file and return the damaged result; network error deletes `.part`;
  second `start()` during a download is a no-op; cleanup keeps only the current
  `.apk`; `install` result mapping for `started`/`needs_permission`/`error:…`.
- `tests/test_profile_view.py`: tile unchanged without an update; shows
  "available" subtitle + enabled Update button with one; shows `loading_row`
  and percentage while downloading.
- `tests/test_main_bootstrap.py`: check runs after `server_info()` only on
  android+apk; SnackBar shown once per version (SharedPreferences key).
- `tests/test_launcher_android_manifest.py`: `aab` manifest gets the
  `tools:node="remove"` line exactly once; `apk` doesn't.
- `tests/test_i18n.py`: the new keys exist in all four locales (the existing completeness test should already cover this).
- `tests/integration/test_contract.py`: `latest_app_release` against the live
  backend returns the shape the controller reads (404 → `None` when empty).
- Real device (adb, per the cross-target testing reference): install build N,
  publish build N+1 with item 30, open Profile, tap Update, accept the
  permission screen, install; Profile then shows N+1 with no button.
  Screenshots of each state in light and dark themes.

### Docs
- `README.md` FAQ/landing section: "How do I update?" → Profile → Update.
- `docs/design-decisions.md`: "Sideloaded APKs update in-app; Play builds
  never do" (Why: Play policy) and "On-device verification uses SHA-256" (Why: stdlib only).
- `docs/play-store-listing.md`: note the aab strips `REQUEST_INSTALL_PACKAGES`.
- `CHANGELOG.md` `[Unreleased]`: "Added: in-app update on Android — Profile
  shows new versions and installs them with one tap."

### Done when
- [ ] Listed tests pass; full `uv run pytest` and integration green.
- [ ] Device run N → N+1 works end to end; screenshots of available, downloading, permission prompt and updated states, light and dark.
- [ ] `aab` build's merged manifest has no `REQUEST_INSTALL_PACKAGES` (checked with `aapt2 dump permissions` / bundletool).
- [ ] Docs, changelog, all locales updated; ruff and metadata clean.
