<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/09/09
+ Revised: 	2026/12/23 18:37:14.735220
-->

# Play Store listing draft

[README](../README.md) · [User guide](user-guide.md) · [Development guide](development.md) · [Design decisions](design-decisions.md) · [The name and the mark](name-and-mark.md) · **Play Store listing**

Copy and asset pointers for the Play Console store listing (`TODO.md`'s
"No store listing assets exist" and "Play Console listing not built out yet"
entries). Paste directly into Play Console; nothing here needs further
engineering work.

## Short description (max 80 characters)

```
Track films, TV shows and books: episodes, pages, your ratings and lists.
```

(73 characters.)

## Full description (max 4000 characters)

```
Every film and show you've watched or binged, and every book you've read,
tracked in one place.

Renar follows you episode by episode. Log a film or mark an episode watched,
and Renar keeps the full picture: what you're on, what's next, and what
you've finished.

WHAT YOU CAN TRACK
• Movies and TV shows, down to the individual episode
• Books, page by page, in the exact edition you hold (scan its barcode)
• A diary of everything you've watched, day by day
• Your own rating for anything you've finished, sitting right next to the
  community's average
• Custom lists — build your own shelves beyond "watching" and "watched"

FOLLOW THE PEOPLE WHO WATCH LIKE YOU
See what friends and other trackers are logging, comment and review without
leaving the app, and keep an activity feed of the community around your
taste.

KNOW YOUR OWN STATS
Renar turns your history into real numbers — hours watched,
genres you actually gravitate to, and how your ratings compare to the
crowd's — not just a list of titles.

STAY ON TOP OF WHAT'S COMING
An upcoming screen tracks release dates for the shows and films you're
following, so nothing airs without you noticing.

MAKE IT YOURS
Custom themes, accent colors, and profile styling (Renar Premium) let your
profile and your stats look like yours, not a template.

Renar is in active development — new features ship regularly. Feedback and
bug reports are always welcome.
```

(Fill in with a real support email/contact before publishing — currently
uses the app's public identity only, no contact details.)

## Icon

Use `branding-tools/logo_out/icon-512.png` (512×512, RGBA, transparent
corners) as-is — it's the same spiral mark already built into the Android
app icon pipeline (`pyproject.toml`'s `flutter_launcher_icons` config,
sourced from `src/renar_frontend/assets/icon.png`), so the Play listing
icon matches what's actually installed on-device.

## Feature graphic (1024×500)

Generated at `branding-tools/logo_out/feature_graphic.png` by
`branding-tools/gen_feature_graphic.py` (added 2026-09-09), which composites
the spiral mark and wordmark using the same brand palette `about_view.py`
documents (`_STONE`/`_PATINA`/`_BRONZE` on `_DARK_GROUND`). Re-run the
script any time the mark or palette changes rather than hand-editing the
PNG.

## Screenshots

Captured 2026-09-16 at `branding-tools/logo_out/play_screenshots/`
(1080×1920 PNG, well within Play's 320-3840px / 2-8 image limits), via the
project's Playwright/Flet-web UI verification workflow against a throwaway
account (deleted after capture) populated with real TMDB titles:

- `01-home.png` — Home hero card
- `02-library.png` — Library grid (6 titles)
- `03-title-detail.png` — Title detail (The Dark Knight)
- `04-stats.png` — Stats overview
- `05-explore.png` — Explore/trending grid
- `06-profile.png` — Profile/settings

## Content rating questionnaire — draft answers

Google's questionnaire (via IARC) is filled out interactively in Play
Console and differs slightly by region, but based on what Renar actually
does, the answers should be:

- **Violence**: None.
- **Sexuality**: None (app doesn't generate or curate explicit content;
  user-entered reviews/comments could theoretically contain anything —
  see "User-generated content" below).
- **Language**: None built into the app itself; user-generated text (see
  below) isn't moderated/filtered today.
- **Controlled substances**: None.
- **Gambling**: None — no real-money or simulated gambling mechanics.
- **User-generated content**: **Yes** — comments and reviews
  (`comments_widget.py`, `reviews_widget.py`) are free-text and visible to
  other users; declare this. There's no profanity/content filter today, so
  don't under-declare this to get a lower age rating.
- **Shares location**: No.
- **Digital purchases**: **Yes**, once Paddle billing ships (see backlog's
  Payment processor entry) — premium subscription. If submitting before
  that ships, answer No and revisit the questionnaire when payments land
  (Play requires accurate answers at submission time, not preemptively).
- **Ads**: No (see backlog's "Ads for non-premium users" entry — parked,
  not implemented).

Given the unmoderated user-generated text, expect this to land around a
**Teen** rating in most regions rather than "Everyone" — that's a Play/IARC
outcome of the UGC answer, not something to work around by mis-declaring.

**As submitted (2026-12-22):** category "Social o comunicación" → Social.
Blocking users and reporting users or their content: Yes. Chat moderation:
No (Renar has no chat). Dating, public nudity, public graphic violence,
location sharing, digital purchases, friends-only interactions: No.
Result: ClassInd 12, ESRB Teen, PEGI parental guidance, USK 12, IARC 12+.
A new questionnaire starts blank in Play Console: copy the answers from the
previous one (Cuestionarios anteriores → arrow) before changing any.
The Advertising ID declaration is No: the app asks for no `AD_ID`
permission and ships no ad SDK; change it if ads ever land.

## Permissions

The `aab` upload never requests `REQUEST_INSTALL_PACKAGES`: the in-app
updater's extension asks for it, and `uv run build aab` strips it from the
merged manifest (`launcher._patch_install_permission`). Play installs update
through Play only, so there is nothing to declare for it in Play Console.

`CAMERA` comes from the barcode extension (`flutter_packages/flet_barcode_scanner/`): it is asked only when the user
taps "Scan barcode", to read a book's ISBN on the phone. No picture is stored or sent; only the ISBN goes to Renar's
server. Declare it in the Data safety form as used on the device only.

## Closed test and testers

A personal developer account reaches production only after a closed test
with at least 12 testers opted in for 14 days in a row. Renar's closed test
is the track "Prueba cerrada - Alpha" (all countries), testers come from the
e-mail list "Renar testers", and tester feedback goes to `ran.hash@proton.me`.
Adding addresses to that list later needs no new review; changing the
track's tester setup does.

Google's rules say "at least 12 testers" and never say whether the developer's
own account counts (checked 2026-12-23,
<https://support.google.com/googleplay/android-developer/answer/14151465>), so
aim for 12 other people. When production access is requested it asks how easy
testers were to find, how much they used the app, what they said and what
changed, and it can ask for more testing if they barely used it.

What a tester does:

1. Uses an Android phone signed in to the Play Store with the Gmail address
   that is on the list.
2. Opens the opt-in link (Testers tab → "Copiar enlace", shown once the
   test is approved) while signed in to that account and taps "Become a
   tester".
3. Uninstalls any Renar from GitHub or the in-app updater first: Play signs
   its copy with Google's key, so the two can't update each other, and
   uninstalling erases that copy's local data.
4. Installs Renar from Play, signs up in the app **with that same address**,
   confirms the code it e-mails, and stays opted in for 14 days. The confirmed
   address is what gives them premium for life and the "First crew" sailboat,
   once it is on the server's list (`uv run tester-add`, renar-backend user guide). Leaving early restarts that tester's count.
5. Uses the app and sends feedback: Google asks about tester engagement and
   feedback when production access is requested.

Sending new changes from "Resumen de publicación" while a review is running
cancels and restarts that review, so small changes wait until it ends.
