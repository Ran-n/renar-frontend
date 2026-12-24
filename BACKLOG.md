<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/14 16:40:50.486066
+ Revised: 	2026/12/24 21:29:08.150496
-->

# Backlog

Ideas worth keeping that don't block 1.0 and aren't planned yet. Planned
work (everything that blocks 1.0) lives in `TODO.md`; nothing here is picked
up by "do next". Items are light on purpose: the full spec is written when
an item is promoted to `TODO.md`, against the code as it is then. Items
parked from `TODO.md` on 2026-11-14 keep their original text under Notes.

| To do | Backlog |
|:-----:|:-------:|
| **22** | **58** |

Next backlog number: 70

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
- [B25. Make `uv run build` write versioned file names and `.b3` files](#b25-make-uv-run-build-write-versioned-file-names-and-b3-files)
- [B26. Title releases `Renar X.Y.Z` and attach the web build](#b26-title-releases-renar-xyz-and-attach-the-web-build)
- [B27. Build and draft releases from the tag in CI](#b27-build-and-draft-releases-from-the-tag-in-ci)
- [B28. Add a coverage gate](#b28-add-a-coverage-gate)
- [B29. Run lint and the unit suite in CI on GitHub and GitLab](#b29-run-lint-and-the-unit-suite-in-ci-on-github-and-gitlab)
- [B31. Give every screen a web baseline, at narrow width and in the longest locale](#b31-give-every-screen-a-web-baseline-at-narrow-width-and-in-the-longest-locale)
- [B32. Run the rendered UI suite on Android too](#b32-run-the-rendered-ui-suite-on-android-too)
- [B33. Move the source into the approved Flet layout](#b33-move-the-source-into-the-approved-flet-layout)
- [B35. Set logging up to the standard](#b35-set-logging-up-to-the-standard)
- [B36. Split `views/title/` into small modules](#b36-split-viewstitle-into-small-modules)
- [B37. Split `views/profile/` into small modules](#b37-split-viewsprofile-into-small-modules)
- [B38. Split the Home and Library views into small modules](#b38-split-the-home-and-library-views-into-small-modules)
- [B39. Split the auth views into small modules](#b39-split-the-auth-views-into-small-modules)
- [B40. Split `views/ui.py` by component](#b40-split-viewsuipy-by-component)
- [B41. Turn `main.py` into a small composition root](#b41-turn-mainpy-into-a-small-composition-root)
- [B42. Move the build tooling out of `launcher.py`](#b42-move-the-build-tooling-out-of-launcherpy)
- [B44. Split `api_client.py` by resource](#b44-split-api_clientpy-by-resource)
- [B45. Split `branding/` and record the translations table exception](#b45-split-branding-and-record-the-translations-table-exception)
- [B47. Rename `master` to `main` on every forge](#b47-rename-master-to-main-on-every-forge)
- [B52. Windows installer and signed release files](#b52-windows-installer-and-signed-release-files)
- [B53. No pause on the first visit to a screen in the app's first seconds](#b53-no-pause-on-the-first-visit-to-a-screen-in-the-apps-first-seconds)
- [B54. Crop and shrink images on the device before uploading](#b54-crop-and-shrink-images-on-the-device-before-uploading)
- [B55. Compute personal statistics on the device](#b55-compute-personal-statistics-on-the-device)
- [B56. Search and filter the library on a local copy](#b56-search-and-filter-the-library-on-a-local-copy)
- [B57. Unpack and filter import files on the device](#b57-unpack-and-filter-import-files-on-the-device)
- [B58. Load posters straight from TMDB](#b58-load-posters-straight-from-tmdb)
- [B59. Loading rings keep the other look's frames after a light/dark switch](#b59-loading-rings-keep-the-other-looks-frames-after-a-lightdark-switch)
- [B60. Split `views/stats/` into small modules](#b60-split-viewsstats-into-small-modules)
- [B61. Split `views/social/` into small modules](#b61-split-viewssocial-into-small-modules)
- [B62. Split the premium, update and image-position views into small modules](#b62-split-the-premium-update-and-image-position-views-into-small-modules)
- [B63. Split the test modules over 500 lines by behaviour](#b63-split-the-test-modules-over-500-lines-by-behaviour)
- [B64. Move to Flet 1.1.4](#b64-move-to-flet-114)
- [B65. Wait for the screen, not the clock, in the pixel UI tests](#b65-wait-for-the-screen-not-the-clock-in-the-pixel-ui-tests)
- [B67. Bring the updater, signing, tooling and shared view helpers within the clean-code limits](#b67-bring-the-updater-signing-tooling-and-shared-view-helpers-within-the-clean-code-limits)
- [B68. Send the browser's UTC offset from the web app](#b68-send-the-browsers-utc-offset-from-the-web-app)
- [B69. Decide whether to rewrite the app in Rust with Dioxus](#b69-decide-whether-to-rewrite-the-app-in-rust-with-dioxus)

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
and comment tiles (`share.py`, `share_comment.py`, `share_title_cards.py`, `share_grid_card.py`) build a branded PNG and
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

`serve_web.py` forces CanvasKit because skwasm locks the page up in Chrome and
Edge (0.25.1, `docs/design-decisions.md`): pass the same choice to
`flet build web`. Both engines load from Google's CDN (`www.gstatic.com`)
unless `no_cdn` is set, which tells Google each visitor's address: serve the
copy in `flet_web` instead before this goes public, or name Google in the
privacy policy.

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
**Why:** `~/.claude/memory/feedback_versioned_build_filenames.md` says the version belongs in the project's build
script, and `feedback_releases.md` wants a `.b3` next to every artifact. `uv run build apk --split` still writes
`build/apk/renar-frontend-<abi>.apk` (project memory `project_apk_build.md`); the versioned names and `.b3` files
on the v0.24.1 release (`renar-frontend-0.24.1-arm64-v8a.apk` and its `.b3`) were made by hand at release time.
**Goal:** every `uv run build` target leaves `dist/renar-frontend-<version>-<target>.<ext>` plus its `.b3`, and
`--tg` and `--publish` send those files.

### Notes
- `launcher.py`: `_project_version()` (line ~961) reads the version; the APK globs at lines ~816, ~991 and ~1158
  pick files by ABI in the stem and must follow the new names.
- `.b3` line format: `<64 hex>  <file name>`; the `blake3` package is fine here (build tooling, not the app).
- The global build-matrix names (`<app>-<version>-<target>-portable|setup`) apply only once the desktop targets
  are decided; until then keep today's release names so links don't move.

## B26. Title releases `Renar X.Y.Z` and attach the web build

**Added:** 2026-11-21 · Area: Releases
**Why:** `~/.claude/memory/feedback_releases.md`: every forge gets the same title `<App> X.Y.Z` and, for a Flet
app, the web build as a zip too. GitHub and GitLab title the releases `renar-frontend 0.24.1`, and they carry the
APKs (per ABI and universal), the AAB and a Windows zip, but no web build.
**Goal:** the next release is titled `Renar X.Y.Z` on all three forges and carries
`renar-frontend-<version>-web.zip` with its `.b3`.

### Notes
- Web build: `uv run build web` (check it stamps like the APK build). Hosting it is B19, not this.
- Old releases keep their titles unless asked; if edited, their dates stay (`feedback_releases.md`).

## B27. Build and draft releases from the tag in CI

**Added:** 2026-11-21 · Area: Releases
**Why:** `~/.claude/memory/feedback_build_matrix.md` ("Release workflow") wants pushing `vX.Y.Z` to run CI that
checks the tag against `pyproject.toml`, builds each target with the lockfile enforced, writes and checks the
`.b3` files, attests provenance and publishes a draft release with the CHANGELOG section as notes. Releases are
built and uploaded by hand from this PC (`/dbp`), and the repo has no CI at all.
**Goal:** a pushed tag produces a draft GitHub release with the artifacts hosted runners can build, their `.b3`
and attestations; the maintainer checks and publishes it.

### Notes
- After B25 (versioned names) and B29 (CI exists).
- The upload keystore never goes to CI (design decision "Android release signing reads the upload keystore from
  env vars, never a checked-in file"): decide in the item whether CI builds unsigned artifacts that are signed
  locally, or the AAB stays a local step.
- Whether `.minisig` files join this depends on the open updater decision (backend vs forges, signatures).

## B28. Add a coverage gate

**Added:** 2026-11-21 · Area: Tests
**Why:** `~/.claude/memory/feedback_tests.md` ("Coverage gate"): `fail_under` set to the current whole-number
total, and `uv run pytest --cov` documented in `docs/development.md`. `pyproject.toml`'s `[tool.coverage.report]` has no
`fail_under` (its comment says "no threshold enforced yet"), and that guide's Tests section never mentions
`--cov`. On 2026-11-21 the unit run (`uv run pytest --cov`) gave 97 % with branch coverage (10958 statements, 259
missed, 82 partial branches; 2942 passed, 32 xfailed, 62 deselected).
**Goal:** `uv run pytest --cov` fails below 97 %, `docs/development.md` says so, and the uncovered lines are covered or
deleted.

### Notes
- Uncovered spots in that run include `serve_web.py:62-91`, `views/profile/app_update_tile.py:52-56`,
  `views/nav.py:31` and `views/title/rating_dialog.py:24`.
- Don't put `--cov` in `addopts`.

## B29. Run lint and the unit suite in CI on GitHub and GitLab

**Added:** 2026-11-21 · Area: Tests, tooling
**Why:** `~/.claude/memory/feedback_clean_code.md` ("Enforcement") and `feedback_tests.md` want linters and tests
to fail CI on a violation. There is no `.github/workflows/` and no `.gitlab-ci.yml`: lint and tests run only when
someone remembers.
**Goal:** every push runs `ruff format --check`, `ruff check` and `uv run pytest --cov` on GitHub Actions and
GitLab CI, and a failure shows on the commit.

### Notes
- Python 3.14, `uv sync --locked`; the unit suite takes about 3 minutes.
- The `integration`, `ui` and `visual` markers need a live renar-backend and Postgres: leave them out of CI at
  first and say so in the workflow.
- `ruff` isn't in the dev dependency group; add it so CI and local runs use one version.

## B31. Give every screen a web baseline, at narrow width and in the longest locale

**Added:** 2026-11-21 · Area: Tests (rendered UI)
**Why:** `~/.claude/memory/feedback_tests_rendered_ui.md` wants every screen to have a rendered assertion and a
baseline, dark and light, at normal and minimum width, plus the longest locale at the minimum width;
`feedback_ui_tests_hidden.md` wants an opt-in `<APP>_SHOW_TEST_WINDOW=1`. `tests/integration/visual_baselines/`
has 7 images (boot, library, light library, premium style, profile, stats, title), all at one width and in
English; Home, Explore, Upcoming, episode, social, notifications, diary, lists, import and export, themes and the
auth screens have none. The browser runs headless (`tests/integration/conftest.py:339`), but nothing shows it on
request.
**Goal:** every route in `main.py`'s `routes` dict has a baseline in dark and light, at a phone width and the
minimum width, plus one in the locale with the longest labels (measure it); `RENAR_SHOW_TEST_WINDOW=1` runs the
browser headed and is documented next to the test commands.

### Notes
- Harness: Playwright on `uv run web`; never pipe the server's stdout (memory
  `renar-frontend-playwright-flutter-boot-hang.md`).
- Profile UI tests click by pixel after a fixed scroll (memory `renar-test-suites-one-at-a-time.md`).
- Look at every new baseline for private data before committing it.

## B32. Run the rendered UI suite on Android too

**Added:** 2026-11-21 · Area: Tests (rendered UI)
**Why:** `~/.claude/memory/feedback_tests_rendered_ui.md` ("Same test depth on every UI target"): every target the
app ships gets the same rendered suite. Android is the target Renar ships to users, yet every rendered test drives
the web build; nothing runs the APK.
**Goal:** a `device` marker runs the same flows and baselines against the APK on the emulator (`-no-window` by
default), through a target-neutral driver shared with the web suite, and must pass before a bump.

### Notes
- The emulator is set up (renar-common memory `project_android_emulator_testing.md`: WHPX, adb install, launch,
  logcat, screenshot).
- `adb shell input tap` doesn't touch the host's mouse (`feedback_ui_tests_no_input_hijack.md`).
- Android baselines get their own folder.

## B33. Move the source into the approved Flet layout

**Added:** 2026-11-21 · Area: Code structure · **Layout approved 2026-12-07**
**Why:** the user approved the Python + Flet skeleton (docs/design-decisions.md, "Source layout: a package under
`src/`"): app path `src/` with a thin `src/main.py` and `src/assets/`, the code in one package
`src/renar_frontend/{app,model,ui,platform,tools}` imported absolutely, `tools/` left out of the bundle, boundaries
as `import-linter` contracts. Today `src/renar_frontend/` is the app path and one flat folder of top-level modules
(`from api_client import ...`) with nothing enforcing direction.
**Goal:** the tree in that layout, every import absolute, the contracts passing in a test, and the Android, web and
Windows builds working from it.

### Notes
- Checked 2026-12-07 with a probe app in this layout (Flet 1.1.2): on the `renar_test` emulator and in Chromium the
  package imports from `src/main.py` work, Python's own `platform` module is untouched by `<pkg>/platform/`, and
  `src/assets/` files load. `exclude` needs both spellings on Windows: Flet 1.1.2 passes each entry to its packager
  unchanged and the packager matches Windows paths with backslashes, so `exclude = ["renar_frontend/tools",
  'renar_frontend	ools']` (forward for Linux/macOS builds). Add a build check that the bundled `app.zip` holds no
  `renar_frontend/tools/`.
- Move in steps that each keep the suite green: the package skeleton and `main.py` first, then `tools/` (launcher,
  release_sign, build_paths, serve_web), then `platform/`, `model/`, and `ui/` last, so each later split (B36-B45,
  B60-B62) lands in its final place.
- `[tool.ruff.lint.isort] known-first-party` (the flat module list) goes once every import is absolute.
- Comes before B36-B45 and B60-B62.

## B35. Set logging up to the standard

**Added:** 2026-11-21 · Area: Logging
**Why:** `~/.claude/memory/feedback_logging.md` wants one named logger tree (`<app>.*`) with `propagate = False`,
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

## B36. Split `views/title/` into small modules

**Added:** 2026-11-21 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md` (files over 500 lines and functions over 40 are split).
`views/title/title_view.py` is 1849 lines and `title_view()` is one 1788-line function of nested closures
(`build_episodes` 949 lines, `load_season_work` 646, `episode_row` 472); `episode_view.py` is 797 lines
(`episode_view()` 762) and `rating_widget.py` 672.
**Goal:** no file in `views/title/` over 500 lines and no function over 40, behaviour unchanged, tests green.

### Notes
- Done for the episode screen: `episode_view.py` is now the entry, and `views/title/episode_screen.py` with
  `episode_state`, `episode_header`, `episode_watch`, `episode_watch_handlers`, `episode_history`, `episode_gaps`,
  `episode_loading` and `episode_nav` holds the screen, each file under 500 lines and each function within the limits.
  Still open in `views/title/` (measured at the end of the latest pass): `title_view.py` (1959 lines; `title_view()`
  1419 lines, cc 332; `build_episodes` 797 lines; `load_season_work` 547 lines), `comments_widget.py` (`build_comments`
  278 lines, cc 40), `rating_widget.py` (688 lines, not split yet), `reviews_widget.py`, `reactions.py`, `relink_dialog.py`,
  `rewatch_widget.py` and `episode_grid.py` (`load_episode_grid`, cc 13): 40 function hits in all. The latest pass
  moved the call sites in `views/title/` onto the API parameter objects (`EpisodeKey`, `EpisodeWrite`, `BulkEpisodes`,
  `ThreadRef`) and split `status_options` into `status_options` and `active_status_options`; none of these files is split yet.
- Named for the file-size reasons (every function over the limits carries `# noqa: <codes> until BACKLOG B36 splits it` or `# Size reason: over the limits until BACKLOG B36 splits it.` (`grep -rn "BACKLOG B36" src tests` lists them), and a file over 500 lines its `# File-size reason:` until this lands): `episode_watch.py`
  (`_check_tooltip`, bool flag `unaired`), `image_pickers.py` (`open_episode_still_picker`, 10 params), `people_row.py`
  (`build_people_row`, 46 code lines), `rating_history_dialog.py` (`open_rating_history_dialog`, 7 params), `comments_widget.py`
  (`build_comments` 278 code lines, 13 params, cc 40; `comment_tile` 166 lines, cc 21), `episode_grid.py` (`load_episode_grid`,
  cc 13, nesting 4, 6 params), `reactions.py` (`reaction_pill`, bool flag `active`; `build_reaction_pills`, 7 params),
  `relink_dialog.py` (`open_relink_dialog` 127 lines, cc 12, 6 params; `set_busy` and `set_status`, bool flags),
  `reviews_widget.py` (`_open_composer` 41 lines, 8 params; `build_reviews` 146 lines, cc 18, 9 params, bool flag `can_review`;
  `review_tile` 94 lines), `rewatch_widget.py` (`rewatch_icon_button`, 6 params and bool flag `visible`;
  `open_rewatch_history_dialog`, 7 params). Every one of these functions is over the limits.
- The title screen still has its own copy of the episode screen's gap offers: `mark_earlier_gap` and `mark_later_gap`
  in `title_view.py` (~903-1000) repeat `views/title/episode_gaps.py` (`open_earlier_gap`, `open_later_gap`). The split
  makes the title screen call `episode_gaps` through its `ScreenPort`, so a fix to the gap offer lands once.
- After B33. `[R]` commits only, no feature changes.
- Keep the design decisions this code carries: scroll position across episode toggles, latest click wins,
  comment threads load after paint.

## B37. Split `views/profile/` into small modules

**Added:** 2026-11-21 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md`. `profile_view.py` is 913 lines (`profile_view()` 846, `fill`
301), `import_view.py` 696 (`import_view()` 458), `custom_theme_builder_view.py` 648 (554),
`custom_themes_view.py` 640 (578), `appearance_colors_view.py` 462 (413).
**Goal:** no file in `views/profile/` over 500 lines and no function over 40, behaviour unchanged.

### Notes
- Named for the file-size reasons (every function over the limits carries `# noqa: <codes> until BACKLOG B37 splits it` or `# Size reason: over the limits until BACKLOG B37 splits it.` (`grep -rn "BACKLOG B37" src tests` lists them), and a file over 500 lines its `# File-size reason:` until this lands): `about_view.py`
  (`about_view` 266 code lines; `lockup`, 5 params), `blocked_users_view.py` (`blocked_users_view` 61 lines),
  `edit_profile_view.py` (`edit_profile_view` 243 lines, cc 29; `set_status`, bool flag `error`; `open_delete_account` 47 lines),
  `export_data_view.py` (`export_data_view` 231 lines, cc 30; `_set_action`, bool flag `disabled`; `poll_status` 44 lines,
  cc 12, nesting 5), `legal_view.py` (`legal_view` 86 lines), `user_profile_view.py` (`user_profile_view` 130 lines; `load`
  61 lines), `appearance_colors_view.py` (`appearance_colors_view` 359 lines, cc 27; `status_row` 43 lines, 6 params, bool flag
  `locked`; `fill_status` 69 lines; `fill_pill` 91 lines).
- After B33. Profile's pixel-click UI tests depend on row positions: don't move rows.

## B38. Split the Home and Library views into small modules

**Added:** 2026-11-21 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md`. `views/home/home_view.py` is 890 lines (`home_view()` 333),
`upcoming_view.py` 796 (637), `explore_view.py` 542 (476), `views/library/library_view.py` 901 (797) and
`views/lazy_list.py` 581.
**Goal:** none over 500 lines, no function over 40, behaviour and measured speed unchanged.

### Notes
- Named for the file-size reasons (every function over the limits carries `# noqa: <codes> until BACKLOG B38 splits it` or `# Size reason: over the limits until BACKLOG B38 splits it.` (`grep -rn "BACKLOG B38" src tests` lists them), and a file over 500 lines its `# File-size reason:` until this lands): `home/episode_label_style_view.py`
  (`episode_label_style_view` 116 lines, cc 15; `fill` 85 lines, cc 12), `home/home_progress_style_view.py`
  (`home_progress_style_view` 290 lines, cc 25; `fill` 210 lines, cc 20; `style_radio`, bool flags `is_default` and `locked`),
  `library/lists_view.py` (`open_add_to_list_dialog` 64 lines, 6 params; `lists_view` 98 lines; `list_detail_view` 118 lines,
  cc 14; `item_row` 46 lines), `library/page_size.py` (`effective_page_size`, bool flag `premium`).
- After B33. Speed is constraint #1 (renar-common `feedback_blazing_fast_performance.md`): run
  `tests/integration/test_e2e_responsiveness.py` before and after.

## B39. Split the auth views into small modules

**Added:** 2026-11-21 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md`. `views/auth/confirm_email_view.py` is 588 lines
(`confirm_email_view()` 535), `auth_views.py` 521 and `welcome_view.py` 425.
**Goal:** none over 500 lines, no function over 40, behaviour unchanged.

### Notes
- Named for the file-size reasons (every function over the limits carries `# noqa: <codes> until BACKLOG B39 splits it` or `# Size reason: over the limits until BACKLOG B39 splits it.` (`grep -rn "BACKLOG B39" src tests` lists them), and a file over 500 lines its `# File-size reason:` until this lands): `views/auth/consent_field.py`
  (`set_disabled`, bool flag `disabled`); `welcome_view.py` (`welcome_view` 155 lines, cc 18; `_steps` and `_mock_bottom_tabs`
  47 lines each; `render` 44 lines; `item`, bool flag `selected`).
- After B33. The confirm-email state survives restarts (design decision "A sent confirmation code survives
  navigating away and an app restart"): keep its tests green.

## B40. Split `views/ui.py` by component

**Added:** 2026-11-21 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md` and `feedback_source_organization.md` (shared UI in its own
folder, one module per concern). `views/ui.py` is 1690 lines of unrelated shared pieces (401 handling, SnackBar
colours, the colour picker, file pickers, the back button and more).
**Goal:** one module per component in the shared UI folder, every import site updated, none over 500 lines.

### Notes
- After B33. Grep every `from views.ui import` first (`feedback_regression_safety.md`).

## B41. Turn `main.py` into a small composition root

**Added:** 2026-11-21 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md` and `feedback_source_organization.md` (the app package is only
the entry point and composition root). `main.py` is 791 lines; `main()` alone is 549, holding routing, the view
stack, server-event reloads, session restore, theme and language handling.
**Goal:** `main.py` wires the pieces and starts Flet; routing, session restore and event handling live in their
own modules; none over 500 lines, no function over 40.

### Notes
- `main()` is 498 lines (cc 23). The account-settings check is already out of it, as module-level helpers (`_settings_check_due`, `_settings_changed`, `_refresh_settings`, `_apply_account_settings`).
- After B33. The setup order before Flet is imported must stay (design decision "`main.py` does
  env/logging/branding setup before importing Flet or the views"; `tests/test_main_bootstrap.py`).

## B42. Move the build tooling out of `launcher.py`

**Added:** 2026-11-21 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md` and `feedback_source_organization.md` (`tools/` for what isn't
part of the app). `launcher.py` is 1281 lines mixing the dev launcher, process cleanup, Android manifest and
signing patches, splash branding, stamping, Telegram delivery and publishing, and it ships inside the app package.
**Goal:** build, publish and delivery code lives in tools modules outside the shipped app; `uv run app`, `web` and
`build` behave the same.

### Notes
- `build()` (90 lines, cc 25), `_kill_stale_dev_processes` (cc 16) and `_publish_apks` (cc 14) are over the limits and move with the tooling.
- After B33. The `[project.scripts]` entry points move with it; update `docs/development.md`'s Build section and the memories that
  name `launcher.py` functions (`project_apk_build.md`).

## B44. Split `api_client.py` by resource

**Added:** 2026-11-21 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md` (Single Responsibility, Interface Segregation). `api_client.py`
is 1064 lines with over 130 methods and functions: one `ApiClient` holding every endpoint, the result cache, the
version and URL helpers, while each view uses a handful.
**Goal:** endpoint groups in their own modules behind the same `ApiClient` surface (or smaller per-feature
interfaces the views take), none over 500 lines.

### Notes
- After B33. `tests/snapshots/api_client_public_methods.json` pins the public surface and
  `tests/integration/test_contract.py` checks it against the backend's OpenAPI schema;
  `MagicMock(spec=ApiClient)` in every view test depends on the class.

## B45. Split `branding/` and record the translations table exception

**Added:** 2026-11-21 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md`. `branding/__init__.py` is 863 lines and `branding/themes.py`
831; `i18n/translations.py` is 4502 lines of data, which needs a written reason to stay over 500.
**Goal:** branding split by concern (logos and frames, controls, theme data), none over 500 lines; the translations
file carries its reason, or is split one file per locale.

### Notes
- Done for `interactive_mark`: the gesture moved to `branding/mark_gesture.py` (`InteractiveMark`, `MarkLook`,
  `MarkOptions`), and `branding.interactive_mark(look, size, options)` stays a lazy wrapper. Still over the limits in
  `branding/__init__.py` (840 lines): `_badge_image` (5 params), `tappable_avatar` (5 params and a `camera_badge` flag),
  `profile_header_stack` (52 lines), `username_controls` (6 params and an `expand` flag). `pulsing_logo`, `animated_logo`
  and `avatar` are within the limits now. `branding/themes.py` (964 lines) carries its file-size reason under this item.
  `i18n/translations.py` (4314 lines) carries its reason under this item: one flat table, one row per UI string in every
  locale. The latest pass turned the dark/light flag into the `Look` enum (`page_look`, `mark_look`), split the theme
  functions into apply/preview pairs (`apply_theme`/`show_theme`, `apply_custom_theme`/`show_custom_theme`) and made the
  `Session` enum replace the signed-in flag.
- After B33. `branding/__init__.py` loads frame sets lazily through PEP 562 `__getattr__` (design decision): keep it.

## B47. Rename `master` to `main` on every forge

**Added:** 2026-11-21 · Area: Repository
**Why:** `~/.claude/memory/feedback_git_remotes.md`: the default branch is `main`. This repo's branch is `master`
locally and on GitHub and GitLab (`gh repo view` reports `defaultBranchRef: master`), while
`CONTRIBUTING.md` already tells contributors to branch from `main`.
**Goal:** `main` everywhere, `master` gone, and every doc and script that names the branch updated.

### Notes
- Together with renar-backend (memory `feedback_renar_both_repos_always.md`).
- GitHub: rename in settings (keeps redirects); GitLab: create `main`, make it default, move the protection, delete
  `master`.
- Grep docs, memories and scripts (`/dbp`, release commands) for `master` first.

## B52. Windows installer and signed release files

**Added:** 2026-11-24 · Area: Releases
**Why:** the release rules ask for a portable and an installer build for each platform, and a `.minisig` signature
next to each file. Renar's releases carry a Windows zip only, and `.b3` checksums without signatures.
**Goal:** a release has a per-user Windows installer, and each of its files has a signature that can be checked with
a key published in the README.

### Notes
- `~/.claude/memory/feedback_build_matrix.md` and `feedback_in_app_updater.md`. After B25 (file names).
- The open choice is the updater's source (the backend, as now, or the forges); it decides where the app checks the
  signature. B27 names the same choice.
- The admin app's item in the backend (53) plans a minisign key of its own.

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
- Where it lives in the source tree waits for B33.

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

## B60. Split `views/stats/` into small modules

**Added:** 2026-11-30 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md` (functions over 40 code lines, complexity over 10, nesting over 3, more
than 4 parameters, bool flags). Every file in `views/stats/` holds functions over those limits: `diary_view.py`
(`diary_view` 227 code lines, cc 35; `refresh` 57 lines, cc 17; `entry_row` 43 lines; `show_message`, bool flag `error`),
`ranking_view.py` (`ranking_view` 127 lines, cc 13; `render_ranking` 46 lines), `stats_view.py` (`stats_view` 177 lines,
cc 14; `fill` 125 lines; `_ranking_row`, 5 params), `stats_activity_view.py` (`stats_activity_view` 90 lines; `fill` 73 lines,
cc 11), `stats_ratings_view.py` (`stats_ratings_view` 70 lines; `fill` 53 lines), `stats_shows_view.py` (`stats_shows_view`
61 lines; `fill` 44 lines) and `stats_shared.py` (`nav_link_row`, 5 params).
**Goal:** no function in `views/stats/` over those limits, behaviour unchanged, tests green.

### Notes
- After B33. Every function over the limits carries `# noqa: <codes> until BACKLOG B60 splits it` or `# Size reason: over the limits until BACKLOG B60 splits it.` (`grep -rn "BACKLOG B60" src tests` lists them), and a file over 500 lines its `# File-size reason:` until the split lands.

## B61. Split `views/social/` into small modules

**Added:** 2026-11-30 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md` (the same function limits as B60). `social_view.py` (`social_view`
220 code lines, cc 41; `load_following` 43 lines, cc 13), `notifications_view.py` (`notifications_view` 147 lines, cc 16;
`tile` 68 lines), `block_action.py` (`confirm_block`, 5 params) and `report_action.py` (`toggle_report`, 7 params).
**Goal:** no function in `views/social/` over those limits, behaviour unchanged, tests green.

### Notes
- After B33. Every function over the limits carries `# noqa: <codes> until BACKLOG B61 splits it` or `# Size reason: over the limits until BACKLOG B61 splits it.` (`grep -rn "BACKLOG B61" src tests` lists them), and a file over 500 lines its `# File-size reason:` until the split lands.

## B62. Split the premium, update and image-position views into small modules

**Added:** 2026-11-30 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md` (the same function limits as B60). `premium_view.py` (`premium_view`
309 code lines, cc 24; `fill` 213 lines, cc 14; `color_picker`, 5 params and bool flag `enabled`; `swatch`, bool flags
`selected` and `enabled`; `set_bg_status`, bool flag `error`), `image_position_dialog.py` (`_compute_crop`, 7 params;
`open_position_dialog` and `_open_dialog`, 7 params each with bool flags `circular` and `avatar_overlay`; `_open_dialog`
96 lines), `update_actions.py` (`on_download_done`, nesting 4) and `update_banner.py` (`show_update_banner` 43 lines).
**Goal:** no function in those files over the limits, behaviour unchanged, tests green.

### Notes
- After B33. Every function over the limits carries `# noqa: <codes> until BACKLOG B62 splits it` or `# Size reason: over the limits until BACKLOG B62 splits it.` (`grep -rn "BACKLOG B62" src tests` lists them), and a file over 500 lines its `# File-size reason:` until the split lands.

## B63. Split the test modules over 500 lines by behaviour

**Added:** 2026-11-30 · Area: Tests
**Why:** `~/.claude/memory/feedback_clean_code.md`: files over 500 lines are split or carry a written reason. 22 test
modules are over it, most of them the single module for one screen: `test_title_view.py` (about 3400 lines),
`test_episode_view.py`, `test_main_bootstrap.py`, `test_ui_coverage.py`, `test_themes.py`, `test_branding.py`,
`test_comments_widget.py`, `test_lazy_list.py`, `test_custom_themes_view.py`, `test_upcoming_view.py`,
`test_explore_view.py`, `test_library_view.py`, `test_home_view.py`, `test_profile_view.py`, `test_edit_profile_view.py`,
`test_import_view.py`, `test_auth_views.py`, `test_confirm_email_view.py`, `test_api_client_endpoints.py`,
`test_launcher_build_tooling.py`, `test_share_cards.py` and `integration/test_contract.py`.
**Goal:** every test module under 500 lines, grouped by behaviour (one module per concern of the screen or module),
the same tests passing.

### Notes
- Split a screen's tests together with the screen when its own split item (B36–B39, B60–B62) lands; the rest stand
  alone. Shared fixtures go in a `conftest.py` beside them, not copied.
- Every function over the limits carries `# noqa: <codes> until BACKLOG B63 splits it` or `# Size reason: over the limits until BACKLOG B63 splits it.` (`grep -rn "BACKLOG B63" src tests` lists them), and a file over 500 lines its `# File-size reason:` until the split lands. Test functions with
  pytest-injected fixture arguments are dependency injection, not a parameter list. This exception is documented in
  `docs/design-decisions.md` (Testing, "Clean-code limits in tests"): a `test_*` function's fixtures and
  `@pytest.mark.parametrize` arguments do not count toward the four-parameter limit; every other test function and
  helper does. `test_share_image.py` is already renamed to `test_share_cards.py`.

## B64. Move to Flet 1.1.4

**Added:** 2026-12-02 · Area: Dependencies
**Why:** `pyproject.toml` pins `flet==1.1.2` (and `flet-webview`, `flet-secure-storage`, `flet[all]`, `flet-web` follow
it); Flet 1.1.4 is out. The release sweep of 2026-12-02 kept the pin: 1.1.4 changes the Android runtime, and Renar's
boot screen (Flet 1.1's named boot screen, `flutter_packages/flet_apk_installer/.../boot_screen.dart`, shipped in
0.27.3) has to be checked again on it.
**Goal:** the app runs on Flet 1.1.4 on every target, the boot screen included, tests green.

### Notes
- After TODO 60. Read Flet's 1.1.3 and 1.1.4 release notes first; rebuild the APK and check it on the emulator
  `generic_phone_api34` (light/dark switch, update over the previous release), then run `-m ui` for the web build.

## B65. Wait for the screen, not the clock, in the pixel UI tests

**Added:** 2026-12-02 · Area: Tests
**Why:** the `-m ui` tests click by pixel after fixed waits (`page.wait_for_timeout(…)`). On a busy machine a different
few miss each full run (2026-12-02: three runs, 3 to 6 failures each, a different set every time, every one passing
alone): a TMDB search not back yet, a file chooser opened late, a sign-out still running.
**Goal:** a full `-m ui` run passes on a busy machine; no test waits a fixed time for something it can check.

### Notes
- Poll the server state the step changes (as `test_e2e_journey.py`'s library poll and `_poll` in
  `test_e2e_premium_images.py` do), or the screen (pixels, `document.title`), with a deadline.
- Start with `test_e2e_episodes.py`, `test_e2e_journey.py`, `test_e2e_import.py` and `test_e2e_account.py`.

## B67. Bring the updater, signing, tooling and shared view helpers within the clean-code limits

**Added:** 2026-12-07 · Area: Code quality
**Why:** the modules no split item covers had functions over the limits when they were turned on (2026-12-07): `app_update.py`,
`app_update_download.py`, `update_signature.py`, `ed25519.py`, `release_sign.py`, `build_paths.py`,
`serve_web.py`, `license_flutter.py`, `ui_responsiveness.py`, `views/file_intake.py`, `views/offset_pages.py`,
`views/status_chips.py` and `branding-tools/`. Each one is parked with `# noqa: <codes> until BACKLOG B67 splits it` or
`# Size reason: over the limits until BACKLOG B67 splits it.`.
**Goal:** no park naming B67 is left.

### Notes
- `grep -rn "BACKLOG B67" src tests branding-tools flutter_packages` lists what's left. The updater and signature code is security-relevant:
  its tests (`test_app_update*.py`, `test_update_signature.py`, `test_ed25519.py`) must stay green, and a fourth
  positional parameter made keyword-only needs every caller checked, including `page.run_thread`/`Thread(args=…)`.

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

## B69. Decide whether to rewrite the app in Rust with Dioxus

**Added:** 2026-12-24 · Area: Speed
**Why:** the app must feel instant, and the owner is considering a rewrite for speed. Flet drives the screen from
Python, and the freezes measured so far came from that layer (`docs/design-decisions.md`, "The UI loop is kept
responsive, and watched"). A cold start of 0.30.0 takes 3.7 s on the emulator (below).
**Goal:** a decision backed by numbers: rewrite, or stay on Flet.
**State:** the test version was timed on 2026-12-24 and passes the rule by a wide margin (below). The owner approved
the full rewrite the same day, the app first and then the backend.

### Notes
- Decided: Rust with Dioxus, not Flutter/Dart. The web version and new features (TODO 93 to 98) come after the switch;
  until then this app gets fixes only.
- The owner approved the test version on 2026-12-24: sign-in, Library and one title page, on the local branch
  `rust-slice` (folder `rust/`), timed against 0.30.0 signed in on the same data. The rest is ported on the same branch.
  renar-admin stays in Kotlin: it is already native around the server's page, so Rust would not speed it up.
- **The rule, written before any Rust number existed.** Rust passes if, over five starts of each app taken in turns on
  the same quiet emulator, its median cold start to the settled Library is at least 30 % shorter and its slowest start
  beats Flet's fastest, and its median tap to the settled title page is no more than 10 % longer than Flet's. Otherwise
  stop there. If it passes, port the rest and replace Flet in one release before 1.0. The backend is
  ported after the app, answering exactly as today's does.
- **Result, 2026-12-24, on a Redmi Note 8 Pro (Android 11), signed in, five starts of each in turns, none repeated:**

  | Median (range) | Flet 0.30.0 | Rust | Rust is |
  |---|---|---|---|
  | Cold start, window opening to the settled Library | 3.07 s (3.03 to 3.27) | 0.70 s (0.67 to 0.78) | 77 % shorter |
  | Tap to the settled title page | 0.62 s (0.55 to 0.63) | 0.22 s (0.22 to 0.23) | 65 % shorter |

  It ran on the phone and not on the emulator the rule names, because the PC was never quiet. Both apps asked a test
  server on the PC over USB, and every answer came within 150 ms. Flet was a build of 0.30.0 with its own id, allowed to
  use http. `rust/bench/time_apps.py` on the branch does the timing.
  The start leaves out the moment between tapping the icon and the window opening, for both apps, so neither number is
  tap to Library.
- An emulator run earlier that day is void: its clock started at the app's first reaction and not at the tap. It had
  Rust at 3.96 s against 5.58 s for the start, and slower on the title page (0.73 s against 0.51 s). The emulator draws
  without a graphics chip, so it is no guide to a real phone.
- **What flatters Rust:** the test version leaves out every write action, the reviews tab, the adaptations row, the other
  tabs, Galician and other languages, the other themes, Android's back gesture, authenticator sign-in, the unseen badges,
  the update check and the live event stream, and keeps its session in a private file, not in Android's keystore.
- **What Flet could win without a rewrite:** its Library spinner always lasts at least 0.4 s (`_MIN_SPINNER_MS`), it
  makes its start-up requests one after another, and its title page fetches the episodes twice. That does not close a
  gap of 2.4 s.
- Baseline of 0.30.0, measured 2026-12-24 on the emulator `generic_phone_api34` (x86_64 release APK, headless,
  offline, signed out), from the app's window opening to the settled sign-in screen:

  | Start | Time |
  |---|---|
  | Cold, median of five | 3.71 s (3.28 to 3.90) |
  | First launch after install, one run | 5.95 s |

- Time a rewrite the same way, with no build running: beside a `cargo test` the cold median read 4.46 s. The recipe is in
  `docs/design-decisions.md`, "Startup-screen changes are verified by measuring a real cold start".
- Not timed yet: scrolling the Library, the real server over a mobile network, web and Windows.
- For scale, timtapper's same move (Flet to Dioxus) took its Android cold start from 2.95 s to 1.64 s. It is a
  different app, so this is only a guide. Its updater and Android code may be reusable.
