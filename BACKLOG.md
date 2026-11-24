[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/11/14 16:40:50.486066 )
[//]: # (+ Revised: 	2026/11/24 10:11:55.710886 )
[//]: # ( ---------------------------------------------------------------------- )

# Backlog

Ideas worth keeping that don't block 1.0 and aren't planned yet. Planned
work (everything that blocks 1.0) lives in `TODO.md`; nothing here is picked
up by "do next". Items are light on purpose: the full spec is written when
an item is promoted to `TODO.md`, against the code as it is then. Items
parked from `TODO.md` on 2026-11-14 keep their original text under Notes.

| To do | Backlog |
|:-----:|:-------:|
| **3** | **51** |

Next backlog number: 52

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
- [B23. Stop every thread and client cleanly on every quit path](#b23-stop-every-thread-and-client-cleanly-on-every-quit-path)
- [B24. Surface the errors that are still swallowed](#b24-surface-the-errors-that-are-still-swallowed)
- [B25. Make `uv run build` write versioned file names and `.b3` files](#b25-make-uv-run-build-write-versioned-file-names-and-b3-files)
- [B26. Title releases `Renar X.Y.Z` and attach the web build](#b26-title-releases-renar-xyz-and-attach-the-web-build)
- [B27. Build and draft releases from the tag in CI](#b27-build-and-draft-releases-from-the-tag-in-ci)
- [B28. Add a coverage gate](#b28-add-a-coverage-gate)
- [B29. Run lint and the unit suite in CI on GitHub and GitLab](#b29-run-lint-and-the-unit-suite-in-ci-on-github-and-gitlab)
- [B30. Replace the 32 xfailed view tests with real ones](#b30-replace-the-32-xfailed-view-tests-with-real-ones)
- [B31. Give every screen a web baseline, at narrow width and in the longest locale](#b31-give-every-screen-a-web-baseline-at-narrow-width-and-in-the-longest-locale)
- [B32. Run the rendered UI suite on Android too](#b32-run-the-rendered-ui-suite-on-android-too)
- [B33. Propose a source skeleton for Flet apps and get it approved](#b33-propose-a-source-skeleton-for-flet-apps-and-get-it-approved)
- [B34. Configure the clean-code lint limits](#b34-configure-the-clean-code-lint-limits)
- [B35. Set logging up to the standard](#b35-set-logging-up-to-the-standard)
- [B36. Split `views/title/` into small modules](#b36-split-viewstitle-into-small-modules)
- [B37. Split `views/profile/` into small modules](#b37-split-viewsprofile-into-small-modules)
- [B38. Split the Home and Library views into small modules](#b38-split-the-home-and-library-views-into-small-modules)
- [B39. Split the auth views into small modules](#b39-split-the-auth-views-into-small-modules)
- [B40. Split `views/ui.py` by component](#b40-split-viewsuipy-by-component)
- [B41. Turn `main.py` into a small composition root](#b41-turn-mainpy-into-a-small-composition-root)
- [B42. Move the build tooling out of `launcher.py`](#b42-move-the-build-tooling-out-of-launcherpy)
- [B43. Split `share_image.py`](#b43-split-share_imagepy)
- [B44. Split `api_client.py` by resource](#b44-split-api_clientpy-by-resource)
- [B45. Split `branding/` and record the translations table exception](#b45-split-branding-and-record-the-translations-table-exception)
- [B46. Grey out the welcome screen's Next button while it is disabled](#b46-grey-out-the-welcome-screens-next-button-while-it-is-disabled)
- [B47. Rename `master` to `main` on every forge](#b47-rename-master-to-main-on-every-forge)
- [B48. Name the license version everywhere and give CONTRIBUTING.md its header](#b48-name-the-license-version-everywhere-and-give-contributingmd-its-header)
- [B49. Rewrite the README in the landing-page layout](#b49-rewrite-the-readme-in-the-landing-page-layout)
- [B50. Add the user guide and the development guide](#b50-add-the-user-guide-and-the-development-guide)
- [B51. Paint the same background after a light/dark switch as after a cold start](#b51-paint-the-same-background-after-a-lightdark-switch-as-after-a-cold-start)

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

## B23. Stop every thread and client cleanly on every quit path

**Added:** 2026-11-21 · Area: App lifecycle
**Why:** `~/.claude/memory/feedback_universal_behaviours.md` (Shutdown) wants every thread, worker and child
process stopped before the process exits, on every quit path. `main.py` sets no `page.on_close` or
`page.on_disconnect` handler at all. Background work runs on daemon threads that are simply killed at exit: the
update download (`app_update.py:238`, `renar-update-download`), Explore's key and rating loads
(`views/home/explore_view.py:406`, `:450`), Stats' ranking fetch (`views/stats/stats_view.py:165`) and the UI
watchdog (`ui_responsiveness.py:199`). The module pools `api_client._fetch_pool` (10 workers) and
`image_disk_cache._executor` (4) are never shut down, and each `ApiClient`'s `httpx.Client` is never closed. On
the web build every closed browser tab leaves its session's threads and client behind in the server process. Only
`async_logging` registers an `atexit` flush.
**Goal:** closing the app (Android exit, desktop window close, a closed browser tab on web) cancels a running
download and deletes its temp file, stops or joins the workers with a short timeout, closes the HTTP clients, and
logs one INFO line.

### Notes
- Flet 1.1 hooks: `page.on_close` (desktop window), `page.on_disconnect` (web session),
  `page.on_app_lifecycle_state_change` (already used for the language refresh, `main.py:710`; Android `detach`).
- `app_update.UpdateController` needs a cancel flag checked between chunks so a quit mid-download deletes the file.
- Tests (`feedback_tests.md`, "Shutdown/lifecycle"): parametrize over each handler and assert the threads ended,
  the pools shut down and the clients closed.

## B24. Surface the errors that are still swallowed

**Added:** 2026-11-21 · Area: Error handling
**Why:** `~/.claude/memory/feedback_no_silent_failure.md`: no error path may do nothing. An AST scan of `src/` on
2026-11-21 found that almost every handler logs (`log_api_failure`) or shows a message, but four don't:
`views/home/upcoming_view.py:464` and `:681` catch `ApiError`, call `handle_401` and drop every other status (no
log, no message: a 500 on Upcoming's history just shows nothing); `views/auth/confirm_email_view.py:251` and
`:300` wrap `page.update()` in `contextlib.suppress(Exception)`.
**Goal:** a non-401 error on Upcoming's history is logged and shown as the usual plain sentence; the two
`page.update()` calls catch only the exception a closed page raises, and log it at DEBUG.

### Notes
- Pattern to copy: the `except ApiError` / `except Exception: log_api_failure(...)` pair in
  `views/social/social_view.py:114-121`.
- Check which exception `page.update()` raises on a closed session in Flet 1.1 before narrowing (probably
  `RuntimeError`, as `views/lazy_list.py:109` catches).
- Each fix gets a `regression` test with `caplog`.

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
total, and `uv run pytest --cov` documented in the README. `pyproject.toml`'s `[tool.coverage.report]` has no
`fail_under` (its comment says "no threshold enforced yet"), and the README's Tests section never mentions
`--cov`. On 2026-11-21 the unit run (`uv run pytest --cov`) gave 97 % with branch coverage (10958 statements, 259
missed, 82 partial branches; 2942 passed, 32 xfailed, 62 deselected).
**Goal:** `uv run pytest --cov` fails below 97 %, the README says so, and the uncovered lines are covered or
deleted.

### Notes
- Uncovered spots in that run include `serve_web.py:62-91`, `views/profile/app_update_tile.py:52-56`,
  `views/nav.py:31` and `views/title/rating_dialog.py:24`.
- Don't put `--cov` in `addopts`.

## B29. Run lint and the unit suite in CI on GitHub and GitLab

**Added:** 2026-11-21 · Area: Tests, tooling
**Why:** `~/.claude/memory/feedback_clean_code.md` ("Enforcement") and `feedback_tests.md` want linters and tests
to fail CI on a violation. There is no `.github/workflows/` and no `.gitlab-ci.yml`: lint and tests run only when
someone remembers. (Codeberg stays without CI, `feedback_push_all_remotes.md`.)
**Goal:** every push runs `ruff format --check`, `ruff check` and `uv run pytest --cov` on GitHub Actions and
GitLab CI, and a failure shows on the commit.

### Notes
- Python 3.14, `uv sync --locked`; the unit suite takes about 3 minutes.
- The `integration`, `ui` and `visual` markers need a live renar-backend and Postgres: leave them out of CI at
  first and say so in the workflow.
- `ruff` isn't in the dev dependency group; add it so CI and local runs use one version.

## B30. Replace the 32 xfailed view tests with real ones

**Added:** 2026-11-21 · Area: Tests
**Why:** `~/.claude/memory/feedback_tests.md` and `feedback_tests_audit.md`: tests check behaviour, and bugs a test
finds get fixed. The unit run has 32 `xfail` tests across the view tests (`test_about_view.py`,
`test_appearance_colors_view.py`, `test_confirm_email_view.py`, `test_episode_view.py`, `test_explore_view.py`,
`test_home_view.py`, `test_library_view.py`, `test_premium_view.py`, `test_profile_view.py`,
`test_ranking_view.py` and others). Most say an async path "requires a live Flet runtime"; three in
`test_ranking_view.py:112-129` say the multi-metric path is broken: `views/stats/ranking_view.py:76` passes
`tabs=` to `ft.Tabs`, which Flet 1.1 no longer accepts, so the ranking page would crash as soon as the backend
sends a second metric (today it sends one, see B9).
**Goal:** no `xfail` left: async paths are driven with an event loop in the test, untestable ones move to the
`ui` suite, and the ranking tabs work in Flet 1.1 with a `regression` test.

### Notes
- List them with `uv run pytest -rx`.
- Check `ft.Tabs` / `ft.TabBar` in the installed Flet before changing `ranking_view.py`.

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

## B33. Propose a source skeleton for Flet apps and get it approved

**Added:** 2026-11-21 · Area: Code structure
**Why:** `~/.claude/memory/feedback_source_organization.md` has no approved skeleton for Python + Flet: it asks to
research one (Flet's and Python packaging's official docs first), propose it as an instance of the base skeleton
(app, model, ui, platform, tools; one-way dependencies; build-enforced packages) and get the user's choice. Today
`src/renar_frontend/` mixes layers in one package: API and model code (`api_client.py`, `media_labels.py`,
`app_update.py`), platform code (`image_disk_cache.py`, `share.py`), tools (`launcher.py`) and UI (`views/`,
`branding/`), imported as top-level modules (`from api_client import ...`), with nothing enforcing direction.
**Goal:** an approved Flet skeleton saved in the global memory and in `docs/design-decisions.md`, and a move plan
for this repo split into items.

### Notes
- Comes before B36-B45, so the big files are split into the approved layout once, not twice.
- `flet build` takes one app path (`[tool.flet.app] path`) and bundles every runtime dependency; test whether uv
  workspace packages survive `flet build` before proposing them.

## B34. Configure the clean-code lint limits

**Added:** 2026-11-21 · Area: Code quality
**Why:** `~/.claude/memory/feedback_clean_code.md` and `reference_lint_configs.md` give Python's limits as ruff
settings (`C901`, `PLR0911`-`PLR0917`, `PLR1702`, `max-complexity = 10`, `max-args = 4`, `max-statements = 25`,
`max-nested-blocks = 3`, and the rest) plus `pylint C0302` at 500 lines, with a reason on every suppression.
`pyproject.toml` selects only `E, F, I, B, UP, SIM`. With the limits on, ruff 0.17 reports 682 violations in
`src/` and `tests/` (188 PLR0917, 137 PLR0915, 103 PLR0913, 65 C901, 152 boolean positional arguments, 20
PLR1702); 22 source files are over 500 lines and 189 functions over 40 lines.
**Goal:** the limits are in `pyproject.toml`, each remaining violation carries a `# noqa: <CODE> <reason>` or is
fixed, and CI (B29) fails on a new one.

### Notes
- Either after the refactors that remove most violations (B36-B45), or now with a shrinking
  `[tool.ruff.lint.per-file-ignores]` list whose entries each name their item.
- `i18n/translations.py` (4502 lines) is a data table: a written exception, not a split (B45).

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
- After B33. Profile's pixel-click UI tests depend on row positions: don't move rows.

## B38. Split the Home and Library views into small modules

**Added:** 2026-11-21 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md`. `views/home/home_view.py` is 890 lines (`home_view()` 333),
`upcoming_view.py` 796 (637), `explore_view.py` 542 (476), `views/library/library_view.py` 901 (797) and
`views/lazy_list.py` 581.
**Goal:** none over 500 lines, no function over 40, behaviour and measured speed unchanged.

### Notes
- After B33. Speed is constraint #1 (renar-common `feedback_blazing_fast_performance.md`): run
  `tests/integration/test_e2e_responsiveness.py` before and after.

## B39. Split the auth views into small modules

**Added:** 2026-11-21 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md`. `views/auth/confirm_email_view.py` is 588 lines
(`confirm_email_view()` 535), `auth_views.py` 521 and `welcome_view.py` 425.
**Goal:** none over 500 lines, no function over 40, behaviour unchanged.

### Notes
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
- After B33. The `[project.scripts]` entry points move with it; update README's Build section and the memories that
  name `launcher.py` functions (`project_apk_build.md`).

## B43. Split `share_image.py`

**Added:** 2026-11-21 · Area: Code structure
**Why:** `~/.claude/memory/feedback_clean_code.md`. `share_image.py` is 1574 lines: card layout, drawing, fonts and
image I/O in one module.
**Goal:** one module per concern, none over 500 lines, share cards pixel-identical to images rendered before the
split.

### Notes
- After B33. `tests/test_share_image.py` covers it.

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
- After B33. `branding/__init__.py` loads frame sets lazily through PEP 562 `__getattr__` (design decision): keep it.

## B46. Grey out the welcome screen's Next button while it is disabled

**Added:** 2026-11-21 · Area: UI
**Why:** `~/.claude/memory/feedback_ui_disabled_buttons.md`: a disabled button looks dimmed.
`views/auth/welcome_view.py:261` styles **Next** with a flat `ButtonStyle(bgcolor=_GB_YELLOW, color=_GB_BG0)` and
`:378` disables it while busy; a flat colour applies to every state, so the disabled button looks unchanged.
**Goal:** while busy, Next shows a dimmed background and label.

### Notes
- Use `{ft.ControlState.DEFAULT: ..., ft.ControlState.DISABLED: ...}` maps, like the 4 existing
  `ControlState.DISABLED` uses. Check the other 18 `ButtonStyle(` uses for the same issue (e.g.
  `views/title/comments_widget.py:351`, if its send button is ever disabled).

## B47. Rename `master` to `main` on every forge

**Added:** 2026-11-21 · Area: Repository
**Why:** `~/.claude/memory/feedback_git_remotes.md`: the default branch is `main`. This repo's branch is `master`
locally and on GitHub, GitLab and Codeberg (`gh repo view` reports `defaultBranchRef: master`), while
`CONTRIBUTING.md` already tells contributors to branch from `main`.
**Goal:** `main` everywhere, `master` gone, and every doc and script that names the branch updated.

### Notes
- Together with renar-backend (memory `feedback_renar_both_repos_always.md`).
- GitHub: rename in settings (keeps redirects); GitLab: create `main`, make it default, move the protection, delete
  `master`; Codeberg: `PATCH /repos/ran-n/renar-frontend` with `default_branch`.
- Grep docs, memories and scripts (`/dbp`, release commands) for `master` first.

## B48. Name the license version everywhere and give CONTRIBUTING.md its header

**Added:** 2026-11-21 · Area: Docs
**Why:** `~/.claude/memory/reference_license.md`: every license mention names its version, as
`[PayBack License (PBL) v2.0](LICENSE)`. `README.md:223` and `CONTRIBUTING.md:99` say
`[PayBack License (PBL)](LICENSE)`. `feedback_file_headers.md` and `reference_contributing_layout.md`:
`CONTRIBUTING.md` is the only tracked `.md` without the metadata header.
**Goal:** both mentions read "PayBack License (PBL) v2.0", and `CONTRIBUTING.md` has its header (`metadata -c`).

### Notes
- `landing/` and `docs/` had no license mention on 2026-11-21; grep again.

## B49. Rewrite the README in the landing-page layout

**Added:** 2026-11-21 · Area: Docs
**Why:** `~/.claude/memory/reference_readme_layout.md` sets the README layout for every project: centred header
with logo and tagline, a primary download CTA, a few badges, a hero screenshot, "Why Renar?", a closer look, a
walk-through, a download table, privacy, FAQ, then run from source, contributing, technical details, license and
the Breren footer. `README.md` is a developer page today (Features, Setup, Run, Mobile, Tests, Docs, License).
**Goal:** the README reads as Renar's landing page first, with the developer material lower down, every statement
true of the current version.

### Notes
- Screenshots from the reviewed visual baselines (B31), checked for private data.
- The repos are private: the CTA points at the Play listing once it is public (item 25); until then a
  `> [!NOTE]` says what's coming.
- Footer logo: `sw\breren\public\icons\breren-logo.svg`, copied unchanged.
- The layout is "on trial in Orin": re-read the rule when doing this.

## B50. Add the user guide and the development guide

**Added:** 2026-11-21 · Area: Docs
**Why:** `~/.claude/memory/reference_readme_layout.md` ("The documents it links to"): the manual goes in
`docs/user-guide.md` (ending with Troubleshooting and Help) and the developer docs in `docs/development.md` (clone
URLs for every forge, repository layout, release steps), each opening with a links line. `docs/` has only
`design-decisions.md` and `play-store-listing.md`; setup, build and test instructions live in the README.
**Goal:** both guides exist, the README links them, and each doc in `docs/` starts with the links line.

### Notes
- Troubleshooting rows from real failure cases: images not loading (WebGL, CORS; project memory), Android
  cleartext, stale `uv run app` processes.
- With B49 or right after it.

## B51. Paint the same background after a light/dark switch as after a cold start

**Added:** 2026-11-24 · Area: Themes
**Why:** on a dark device a cold start paints the sign-in screen with the theme's seeded surface (#17130b), but
switching the device to dark with the app open paints it #282828 (`GRUVBOX_MEDIUM["bg0"]`); going on to Create
account is #17130b again. `show_theme()` sets `page.bgcolor`, which Flet applies to the view on screen at that
moment, while every other view paints the theme's surface.
**Goal:** a screen has the same background however the theme came to be on it.

### Notes
- `branding/themes.py` `show_theme`; the same happens when a theme is picked in Appearance.
- Either give every View `bgcolor=page.bgcolor` (one helper) or stop setting it and let the surface colour rule;
  `tests/integration/test_e2e_signup_consent.py` pins the surface colours.
