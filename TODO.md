<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/09 11:43:55.422000
+ Revised: 	2026/12/08 19:23:36.402914
-->

# TODO

The planned work: everything here blocks 1.0. Each item is self-contained:
reading it alone is enough to implement it fully, without asking anything.
Work top to bottom unless an item says otherwise.

Every item here blocks 1.0 and carries the tag line `[Blocking for 1.0]`, or
`[Pending manual review]` when its code is done and tested and only a
one-time human action is left (buying an account, safeguarding a
credential). "1.0" means the next major version bump (first stable/public
release), not the next minor/patch. Anything that doesn't block 1.0 lives
in `BACKLOG.md` as a light `B<n>` item and is promoted here when it is
planned. Done or dropped items are
deleted, never marked done: history lives in git, `CHANGELOG.md` and
`docs/design-decisions.md`. Some items are the frontend half of an item in
renar-backend's `TODO.md`. Items moved over from the old `docs/backlog.md`
keep their original free-form text; rewrite one into the template below
before implementing it.

| To do | Backlog |
|:-----:|:-------:|
| **19** | **59** |

Next item number: 73

## Index

- [25. Finish the Play Console setup and start the closed test](#25-finish-the-play-console-setup-and-start-the-closed-test)
- [32. Verify in-app updates end to end on a real phone](#32-verify-in-app-updates-end-to-end-on-a-real-phone)
- [39. Complete Profile's About section: build, author, Breren, licenses and links](#39-complete-profiles-about-section-build-author-breren-licenses-and-links)
- [41. Show the sign-in logo and background of the new look after a light/dark switch](#41-show-the-sign-in-logo-and-background-of-the-new-look-after-a-lightdark-switch)
- [42. Fail a build that carries the build machine's user name](#42-fail-a-build-that-carries-the-build-machines-user-name)
- [43. Raise the Android build number with every release](#43-raise-the-android-build-number-with-every-release)
- [44. Confirm sign-up on a real phone](#44-confirm-sign-up-on-a-real-phone)
- [50. Decide what to do with the old releases that carry the Windows user name](#50-decide-what-to-do-with-the-old-releases-that-carry-the-windows-user-name)
- [51. Send the device's UTC offset and show each watch on its own local day](#51-send-the-devices-utc-offset-and-show-each-watch-on-its-own-local-day)
- [52. Show and edit when something was watched](#52-show-and-edit-when-something-was-watched)
- [53. Choose where something was watched](#53-choose-where-something-was-watched)
- [54. Check a release signature before installing an APK update](#54-check-a-release-signature-before-installing-an-apk-update)
- [56. Brand the boot screen again on Flet 1.1](#56-brand-the-boot-screen-again-on-flet-11)
- [59. Name Breren as the Windows app's company, moving the data folder](#59-name-breren-as-the-windows-apps-company-moving-the-data-folder)
- [68. Authenticator code at login, and anyone can turn one on](#68-authenticator-code-at-login-and-anyone-can-turn-one-on)
- [69. Tell the signup whether the username is free while it is typed](#69-tell-the-signup-whether-the-username-is-free-while-it-is-typed)
- [70. Give every screen a light and a dark rendered baseline](#70-give-every-screen-a-light-and-a-dark-rendered-baseline)
- [71. Move old-package copies to the new app with a bridge release](#71-move-old-package-copies-to-the-new-app-with-a-bridge-release)
- [72. Desktop in-app updater](#72-desktop-in-app-updater)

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
- Keep the Index in file order: one `- [<n>. title](#anchor)` line per item;
  update it whenever an item is added, retitled, moved or deleted.
- Keep the count table above the Index equal to the items here and in
  `BACKLOG.md`, in both files; update it whenever an item is added, deleted,
  promoted or parked.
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
   new items (here if it's planned, in `BACKLOG.md` if not).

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

## 25. Finish the Play Console setup and start the closed test

**[Pending manual review]** · Area: Publishing (app stores, web, going public)

All 11 setup tasks on the app dashboard are done (2026-11-14): privacy
policy (<https://renar.app/privacy/>), reviewer login (`playreview`, premium
for life; credentials in the sealed project memory), ads, content rating,
target audience, data safety, government/financial/health, category and
contact, and the store listing (text from `docs/play-store-listing.md`,
images from `branding-tools/logo_out/`, icon and feature graphic labelled as
AI-made). None of it is under review yet: it waits in "Resumen de
publicación". Still needed, in this order:

1. Developer name changed to `Breren` on 2026-11-14; Google reviews the
   change, and the old name shows until it's approved. Check it went through.
2. Content rating: the blocking and chat-moderation questions were both
   answered Yes. Blocking users is now built (profile, comment and review
   menus, Profile → Blocked users), so "ability to block users or
   user-generated content" stays Yes once that build is the one uploaded.
   Renar has no chat, so re-answer the chat-moderation question No.
   Reporting comments, reviews and profiles is built too, if a question
   asks about reporting.
3. Done 2026-11-23: the legal pages are live (<https://renar.app/privacy/>,
   `/terms/`, `/es/privacy/`, `/es/terms/`, dated that day) and prod runs the
   backend they describe (0.24.0). The home page `landing/index.html` was left
   out because it still says `[CONTACT EMAIL]`: `renar.app/` redirects to
   `/privacy/` until it has a real address. Once it does, deploy it with the
   rest (Cloudflare Pages project `renar-site`).
4. Build with `uv run build aab`, upload it to a **closed test** track, add
   at least 12 testers' Gmail addresses, and send the changes for review
   from "Resumen de publicación".
5. Keep 12 or more opted-in testers for 14 days in a row, then apply for
   production access.
6. Back up `renar/secrets/renar-upload.jks` somewhere durable outside this
   machine (password manager attachment, encrypted cloud drive). Losing it
   blocks every future update of the Play listing.

## 32. Verify in-app updates end to end on a real phone

**[Pending manual review]**

**Why:** the in-app updater shipped with unit, view, startup and live-backend
contract tests (upload → latest → download → delete), and on 2026-11-10 prod
(`api.renar.app`) got backend 0.20.0 with the `app_releases` table, the build
PC keyring got prod's publish credentials, and 0.23.0 (the first `app.renar`
build) was published there for all three ABIs. What still needs a person: a
phone running a published build, the dev backend (`api.dev.renar.app`), and
the `aab` manifest check.

**Goal:** a phone on build N updates itself to build N+1 from Profile, and an
`aab` build is confirmed not to request `REQUEST_INSTALL_PACKAGES`.

### Behaviour
- Same as shipped; this item only checks it on real hardware.

### Out of scope
- Any code change, unless the run below finds a bug (then add an item for it).

### Implementation
1. Dev only (prod is done): `uv run alembic upgrade head` on the dev database,
   and store `api.dev.renar.app:api_token` / `:admin_path` in the keyring
   (see README "Build") once the dev `.env` has an `ADMIN_API_TOKEN`.
2. Uninstall the old `com.breren.renar_frontend` Renar from the phone: from
   0.23.0 on the app is `app.renar`, a separate app to Android.
3. `RENAR_BUILD_API_URL` in `.env` is `https://api.renar.app/`, so publishing
   goes to prod.
4. Install the published 0.23.0 APK (version N) on the phone, e.g. from the
   GitHub release or `build/apk/`.
5. `uv version --bump patch`, then `uv run build apk --split --publish test update`
   (version N+1): three `published android-… N+1` lines; `<ADMIN_PATH>/app-releases`
   shows three rows.
6. On the phone: launch (SnackBar "Renar N+1 is available"), open Profile →
   App version shows "N · N+1 available" + Update; tap it, accept the
   "Install unknown apps" screen once, tap Update again, install.
7. `uv run build aab`, then
   `bundletool dump manifest --bundle build/aab/*.aab | findstr INSTALL_PACKAGES`
   prints nothing.

### Tests
- None new; this is the manual run of the shipped tests' real-world path.

### Docs
- `docs/design-decisions.md`: note any device-specific surprise found.

### Done when
- [ ] Backend migration applied on dev.
- [ ] Publish shows three rows on the admin App Releases page.
- [ ] Phone goes N → N+1 from Profile; screenshots of available, downloading,
      permission prompt and updated states, light and dark.
- [ ] `aab` manifest has no `REQUEST_INSTALL_PACKAGES`.

## 39. Complete Profile's About section: build, author, Breren, licenses and links

**[Pending manual review]** · Area: Profile, legal

**Why:** `~/.claude/memory/feedback_about_section.md` asks every app for an About section with the app's name,
icon and one-line description; its version and which build it is; the author and contact; the publisher, Breren,
with its original logo and a link to `https://breren.com`; the license name with its version and a way to read it,
plus the licenses of bundled third-party code; and links to the source, releases, changelog and where to report a
problem. Profile already has an **About** section (`views/profile/profile_view.py`, the `section(_("About"), ...)`
block near line 824) with four rows: **About Renar** (`/about`, the brand story in
`views/profile/about_view.py`), **Legal** (`/legal`, TMDB/TheTVDB attribution and the privacy and terms links in
`views/profile/legal_view.py`), **App version** (`views/profile/app_update_tile.py`, the version plus the update
button) and **Server version**. Missing: which build this is, the author, Breren, the app's license, every
third-party license, and the links. The third-party notices are what makes this block 1.0: Renar ships Flutter,
Flet, httpx, Pillow and dozens of other packages inside the APK/AAB, and most of their licenses (BSD, MIT, Apache
2.0) require their notice to travel with every copy handed out, which Play's public release will be.

**Goal:** Profile → About shows, under the existing four rows: the build (e.g. "Sideloaded APK", "Google Play",
"Built from source"), "Made by Breren" with the original Breren logo, the author with a contact, **License**
(PayBack License (PBL) v2.0) that opens the license text, **Third-party licenses** that opens a page listing every
bundled package with its version, license and full notice, and a way to report a problem.

### Behaviour
- **App version** keeps its update button; its subtitle gains the build and the channel: `0.24.1 · build 1a2b3c4 ·
  Sideloaded APK` (the template is "{version} · build {build} · {channel}"). The build identifier comes from
  `api_client.build_identifier()` (`"unknown"` for a source checkout). The channel comes from
  `api_client.build_channel()` through `licenses.build_label()`: `apk` → "Sideloaded APK", `aab` → "Google Play",
  `web` → "Web", any other stamped value → that value title-cased, `source` → "Built from source".
- A **Made by Breren** row: the logo at 40 px (the rule's 40–56 px range; never the simplified square mark), title
  "Made by Breren", subtitle `breren.com`; tapping opens `https://breren.com` with `views.ui.open_url`. The logo
  uses the dark-background colours on a dark theme and the light ones on a light theme, whatever theme is active
  (custom themes included: pick by the theme's brightness).
- An **Author** row: "Ran#", subtitle `ran.hash@proton.me`; tapping opens a `mailto:` link.
- A **License** row: "PayBack License (PBL) v2.0" (the version read from the LICENSE file's `Version X.Y` line,
  never typed into code); tapping opens a page `/license` showing the LICENSE text, scrollable, with
  `back_button(page, "/profile")`.
- A **Third-party licenses** row opens `/licenses`: one `ExpansionTile` per package, sorted by name, in two groups,
  "App code (Python)" and "Engine and plugins (Flutter/Dart)"; each shows name, version and license name, and
  expanding shows the full notice. Use `views/lazy_list.py` if a group has over 50 entries.
- **Links:** a row per public link only. Today all three forges are private (`gh repo view Ran-n/renar-frontend
  --json visibility` says `PRIVATE`), so no source, release or changelog row is shown; **Report a problem** opens
  `mailto:ran.hash@proton.me?subject=Renar%20<version>%20problem`. Adding public links once a repo goes public is
  a new item.
- Every new string is in all tables of `i18n/translations.py` (GL, PT, ES, EO; EN is derived from their keys).
  The license name, "Breren", "Ran#" and the e-mail stay untranslated. No em dash in any UI string (renar-common
  memory `feedback_no_emdash_ui_text.md`).
- Offline: everything shows; the logo and both license texts are bundled files, never fetched.

### Out of scope
- The brand-story page (`about_view.py`) and the Legal page stay as they are.
- Public source, release and changelog links (the repos are private).
- The in-app updater's controls and how it checks for updates (whether it moves to the global updater spec is
  still the user's decision).

### Implementation
1. Copy `sw\breren\public\icons\breren-logo.svg` unchanged to
   `src/renar_frontend/assets/breren-logo.svg`. Check whether Flet's `ft.Image` (flutter_svg) applies the file's
   `@media (prefers-color-scheme: dark)` block: render it in a dark theme in `uv run web` and screenshot it (memory
   `renar-frontend-ui-verification-workflow.md`). If it doesn't (expected: flutter_svg ignores media queries), add
   `breren-logo-dark.svg` (same file, only the dark colours in its `<style>`: outer `#b0a696`, middle `#a39d95`,
   inner `#928878`, huts `#c9944f`, plus a comment saying why) and `breren-logo-light.svg` (only the light
   colours: `#33302e`, `#4a4542`, `#635d59`, `#6b4423`), every path and circle unchanged.
2. `src/renar_frontend/licenses.py` (new): collects the license data. `app_license(root) -> AppLicense` reads
   `LICENSE` (name, version from its `Version X.Y` line, text). `python_licenses() -> list[Notice]` uses
   `importlib.metadata.distributions()` for the `[project].dependencies` closure only (not the dev group): name,
   version, `License-Expression` or `License`, and the text of the dist's license files (`dist.files` entries
   under `licenses/` or named `LICENSE*`, `COPYING*`, `NOTICE*`). `flutter_licenses(pubspec_lock, pub_cache) ->
   list[Notice]` reads every package and version in `build/flutter/pubspec.lock` and each package's `LICENSE`
   from the pub cache (`%LOCALAPPDATA%\Pub\Cache\hosted\pub.dev\<name>-<version>\LICENSE`), plus the Flutter SDK's
   own `LICENSE`. `load_licenses()` reads the stamp (step 3) when present; from a source checkout it builds the
   app and Python parts live, returns an empty Flutter list and logs one INFO line. `build_label(channel, _)` maps
   the channel to the strings in Behaviour.
3. `launcher.py`: next to `_stamp_app_version()` (line ~133) add `_stamp_licenses()`, called from `build()`, that
   writes `src/renar_frontend/_licenses.json` with the three parts of step 2. Add it to `.gitignore` next to
   `_version.py` (line 3). `build/flutter/pubspec.lock` exists only after the first `flet build` pass; the launcher
   already runs a second pass for the splash, so stamp the Flutter part before that pass and check with
   `unzip -l` that the APK's bundled app holds a `_licenses.json` with a non-empty Flutter list. Stop the build
   (`SystemExit` naming the package) when any bundled package has no license text.
4. `views/profile/app_update_tile.py`: subtitle `"{version} · build {build} · {channel}"`, with `build` from
   `build_identifier()` and `channel` from `build_label(build_channel(), _)`; the update states stay as they are.
5. `views/profile/profile_view.py`: add the Made by Breren, Author, License, Third-party licenses and Report a
   problem rows to the About section after Server version, through the existing `tile()` helper (line 100);
   extend `tile()` with an optional `leading: ft.Control | None` for the logo rather than writing a second helper.
6. `views/profile/license_view.py` (new, route `/license`) and `views/profile/third_party_licenses_view.py` (new,
   route `/licenses`); register both in `main.py`'s `routes` dict (line ~409) the way `/legal` is, imported lazily
   like the other views.
7. Strings in `i18n/translations.py`, every table.

### Tests
- `tests/test_licenses.py` (new): `build_label` for every channel and an unknown one; `load_licenses` reads a
  stamp; from source it returns the app license with version `2.0` and a Python list that includes `flet` and
  `httpx` with license text; `flutter_licenses` on a fake `pubspec.lock` and pub-cache folder in `tmp_path`; a
  property test (hypothesis) that any channel string maps to a non-empty label.
- `tests/test_launcher_build_tooling.py`: `_stamp_licenses()` writes valid JSON with all three parts; a package
  with no license file stops the build with its name in the message.
- `tests/test_profile_view.py`: the About section has the new rows in order; tapping Made by Breren and Report a
  problem calls `open_url` with `https://breren.com` and the `mailto:` link (fake Page + `MagicMock(spec=ApiClient)`).
- `tests/test_app_update_tile.py`: subtitle shows `version · build <id> · channel` for `apk`, `aab` and `source`.
- `tests/test_license_view.py`, `tests/test_third_party_licenses_view.py` (new): text shown; list sorted and
  grouped; expanding shows the notice.
- `tests/test_breren_logo.py` (new): the bundled `breren-logo.svg` is byte-identical to the original in
  `sw\breren\public\icons\` (skip when that folder is absent), and the dark and light copies differ
  from it only in the `<style>` block.
- `tests/integration/test_visual.py`: a baseline of Profile scrolled to the About section, dark and light.
- `tests/test_translations.py` already fails on a key missing from any table.

### Docs
- `docs/design-decisions.md`, Navigation: "About section rows and the third-party licenses page", with why the
  notices are stamped at build time and why only public links are shown.
- `README.md` Features: the About Renar bullet mentions the license pages.
- Changelog: "Added the build, author, Breren, license and third-party licenses to Profile → About".

### Done when
- [x] Profile → About shows every row in Behaviour, dark and light (screenshots from `uv run web`). Evidence:
      `tests/integration/visual_baselines/profile_about_{dark,light}.png` and the sub-pages' screenshots.
- [ ] An APK from `uv run build apk --split` opens both license pages offline on the emulator, and the Flutter
      group is not empty. Open: the emulator (`renar_test`) booted and the x86_64 APK installed offline, but the app only reaches Profile signed in, and the APK points at `https://api.renar.app/` (production), so the license pages could not be opened. Needs a test session or a build against a reachable test backend, to be decided.
      Checked 2026-11-30 without a device: `build/apk/renar-frontend-x86_64.apk`'s `assets/app.zip` holds
      `_licenses.json` with 17 Python and 154 Flutter notices. Left for the owner: install that APK on a phone or the
      `renar_test` emulator, sign in to a real account, turn on airplane mode, open Profile → About → License and
      → Third-party licenses, and check both pages open and the "Engine and plugins (Flutter/Dart)" group is listed.
- [x] The build stops on a package without license text (test).
- [x] All new strings in every locale; full unit suite green; lint, format and headers done.

Built so far, where the Implementation steps differ: the Breren copies keep their colours as `stroke`/`fill`
attributes on each element, because flutter_svg ignores the `<style>` block altogether (not only its media
queries); the mark follows theme changes through `branding.follow_theme`; the Flutter list is stamped after the
first flet pass, with one more pass when `pubspec.lock` was not there before.

## 41. Show the sign-in logo and background of the new look after a light/dark switch

**[Pending manual review]**

**Why:** since 0.25.2 a signed-out screen follows a device that switches between light and dark while it's open,
but two things stay behind (seen on the emulator, 2026-11-24). The logo keeps the other look's drawing
(`branding.drawing_logo`): the pale mark on cream after a switch to light, the dark mark on grey after a switch to
dark, where little more than the centre dot can be made out. And the background differs from a cold start's:
#282828 after a switch to dark, #17130b on a cold start and on Create account after the switch.
**Goal:** after a switch the sign-in, sign-up and e-mail confirmation screens look exactly as if they had been
opened in that look.

### Behaviour
- The logo shows the new look's mark at once; a reveal in progress stops and the resting mark shows.
- Tap and double-tap after a switch play the new look's frames.
- The background is the theme's surface, the same on every signed-out screen, however the theme came to be on it.
- Nothing typed is lost (the screen is not rebuilt).
- The same holds for a theme picked in Appearance, which uses the same functions.
- The same holds for the mark in every signed-in screen's top app bar (Profile, Library, ...): `branding/__init__.py` `interactive_mark` picks the light or dark image when the bar is built and never registers it for theme sync, so after a switch the light theme shows the dark look's pale ring (seen 2026-11-29 on Profile in `uv run web`).

### Out of scope
- The About page's light and dark previews, which show a fixed ground each on purpose.

### Implementation
1. `src/renar_frontend/branding/mark_gesture.py` (`InteractiveMark`, with `MarkLook` and `MarkOptions`): the mark keeps
   its image, draw and spin frames and the look they belong to. `set_look(b64, draw, spin)` ends a reveal in progress
   (raises `_generation`, clears `_playing`) and then sets `img.src`. `branding/__init__.py` `interactive_mark` is the
   lazy entry point.
2. `InteractiveMark.did_mount` registers the mark in `branding._page_marks` (a weak set per page) and calls
   `look_changed(page_look(page))`. A mark built with no look (`MarkLook.look` None, the About previews, fixed on
   purpose) is not registered and ignores every change. `views/ui.py` `home_button` passes `page_look(page)`, so the
   app bar's mark follows the theme too.
3. `branding/__init__.py` `sync_logo_theme` calls `_refresh_marks(page)`, which gives every registered mark
   `look_changed(page_look(page))`. A look whose frames are not in memory yet is read on a worker thread
   (`page.run_thread(self._load_look, ...)`), never on the UI loop. `mark_look(look)` picks a look's image and frame
   sets.
4. Background: `page.bgcolor` is kept, not cleared. `show_theme` still sets it to the spec's colour, so the signed-in
   screens keep the Gruvbox cream `#fbf1c7` on the light look. The signed-out screens do not use it: `branding/themes.py`
   `signed_out_view(page, **kwargs)` builds each sign-in, sign-up and confirm-email `ft.View` with
   `signed_out_background(page)` (`#17130b` dark, `#fff8f4` light, and None for any theme that is not a Gruvbox look,
   which keeps its own background). `branding.follow_theme` repaints that `bgcolor` on every switch, so nothing typed
   is lost.
5. `ruff format` and `ruff check` by hand, `metadata -m` on each edited file.

### Tests
- `tests/test_branding.py` `TestInteractiveMarkLookChanges`: a registered mark gets the new look's image and frames;
  a reveal in progress ends; a look whose frames aren't loaded is read on a worker thread. `TestFixedLookMark`: a
  fixed-look mark keeps its drawing after mount and after a theme switch.
- `tests/test_ui_helpers_session.py` `TestHomeButton`: the app-bar mark takes the page's look, and a switch to the look
  it already shows leaves it alone.
- `tests/test_signed_out_background.py`: the signed-out background per look, and a theme that is not a signed-out look
  keeps its background.
- `tests/integration/test_e2e_signed_out_themes.py` `test_a_switch_while_signed_out_repaints_the_screen`: the
  background after the switch equals the one of a page opened in that look, and the logo's area has contrast of at
  least 3:1 with it.
- `tests/integration/test_visual.py`: review the baselines the background touches.

### Docs
- `docs/design-decisions.md`, the signed-out themes section: the logo and background follow too. Changelog:
  "After a light/dark switch the sign-in screens show the right logo and background".

### Done when
- [ ] On a device: switch both ways on sign-in and on sign-up; screenshots equal a cold start's in each look.
      Open: no device run yet. `uv run web` evidence: `test_a_switch_while_signed_out_repaints_the_screen` (switched
      sign-in equals a cold start's background, mark at 3:1 or more) and screenshots before and after a live switch.
- [x] The whole suite passes. Evidence: `uv run pytest -q -p no:cacheprovider` 3770 passed, 76 deselected;
      `-m "integration or ui or visual"` 74 passed, 0 failed. The startup frame was the splash taking the default
      dark theme's colour before a theme was loaded; fixed. Timing waits in the journey, premium-image, social and
      visual tests now wait for the state they check.

Built as described, with one deliberate difference from step 4. Step 4 (clearing `page.bgcolor` in `show_theme`) was
not done, and that is the decision: `page.bgcolor` stays set to the spec's colour, so the signed-in screens keep the
Gruvbox cream `#fbf1c7` on the light look. The signed-out screens do not depend on it: each takes `signed_out_view`
(`branding/themes.py`), whose background is the tonal surface a cold start paints for the Gruvbox look (`#17130b`
dark, `#fff8f4` light), and `branding.follow_theme` keeps it in step on a switch. A switch therefore looks the same as
a cold start in either look, and a cold start is unchanged. The step-4 test idea (page.bgcolor unset, splash reads the
spec) does not apply; `tests/test_auth_views.py`, `tests/test_confirm_email_view.py` and `tests/test_themes.py` check
the signed-out view background instead. The marks live in `branding/mark_gesture.py`, and `InteractiveMark.did_mount`
registers each mark when it mounts, so the app bar's home button is covered too. Follow-up: B59 (loading rings keep the other
look's frames). Open: the device line in Done when; the item stays open until it is run on a device.

## 42. Fail a build that carries the build machine's user name

**[Pending manual review]**

**Done on 2026-11-30:** `build_paths.py`, `RENAR_BUILD_TMP`, the check in `build()` before
`--publish`/`--tg`, tests (`test_build_paths.py`, `test_launcher_release_build.py`), README and
`.env.example`. On the APKs built from this checkout it refuses: "carries this machine's user folder
name in 2238 file(s)". Left for the next release build (memory "Release build"): build from a copy
outside the user folder with `RENAR_BUILD_TMP` set there too (and `flutter_packages/` inside that copy:
`flet_apk_installer`'s `direct_url.json` records its path) and see the check pass.

**Why:** every release up to 0.24.1 carried the Windows user folder of the build machine: Python keeps each
module's source path in its compiled code (`C:\Users\<user>\AppData\Local\Temp\serious_python_temp…`, about 700
files per APK) and the Flutter library kept the project's path. 0.25.2 has none because it was built by hand from
a neutral folder with `TMP` and `TEMP` pointing inside it. Nothing makes the next build do the same.
**Goal:** `uv run build` produces files without the user's name, or fails and says which file has it.

### Behaviour
- `uv run build <target>` runs with `TMP` and `TEMP` set to the folder named by `RENAR_BUILD_TMP` in `.env`; unset,
  it stays as today and the check below decides.
- After the build the output is searched, zips inside zips included, for the user's folder name
  (`Path.home().name`) in any case. A hit stops the command before `--publish` and `--tg`, naming up to five files
  and telling to build from a folder outside the user's own with `RENAR_BUILD_TMP` set.
- A name shorter than four characters is searched only between path separators, so short names don't match
  ordinary words.
- The message never prints the name itself.

### Out of scope
- Cleaning releases already published.
- Moving the project folder by itself.

### Implementation
1. New `src/renar_frontend/build_paths.py`: `files_with_name(root, name)` (walks folders and zip members in
   memory, returns the paths) and `neutral_temp()` (reads `RENAR_BUILD_TMP`, creates the folder). No print.
2. `src/renar_frontend/launcher.py` `build()`: set `TMP`/`TEMP` before `_run_flet_build()`, and call the check after
   `_verify_android_dependencies_bundled(...)`, before publishing, on `build/<target>`.
3. `.env.example`: `RENAR_BUILD_TMP=` with one line on why.
4. `ruff format` and `ruff check` by hand, `metadata -c` on the new file, `metadata -m` on the rest.

### Tests
- `tests/test_build_paths.py` (new): a name in a plain file, in a zip, in a zip inside a zip, in another case; no
  hit; a short name; an unreadable zip counts as a plain file; the message doesn't contain the name.
- `tests/test_launcher_build_tooling.py`: a hit stops before publishing; `RENAR_BUILD_TMP` reaches the build's
  environment; unset leaves it alone.

### Docs
- `README.md` "Build": the variable and the check. Changelog: none (nothing a user sees).

### Done when
- [ ] A build from the user's own folder fails with the message; one from a neutral folder passes.
- [ ] The whole suite passes.

## 43. Raise the Android build number with every release

**[Pending manual review]**

**Done on 2026-11-30:** `_android_build_number`/`_with_android_build_number` in `launcher.py`, tests in
`test_launcher_release_build.py`, README, design decision, changelog. `aapt dump badging` on a
`uv run build apk --split` of 0.26.0: armeabi-v7a 3600, arm64-v8a 4600, x86_64 6600 (2600 plus
Flutter's per-ABI offset). Left: on the `renar_test` emulator, `adb install -r` of the next release's
x86_64 APK over 0.25.2 works, and 0.25.2 over it is refused.

**Why:** Android tells versions apart by a whole number (versionCode), not by "0.25.2". Nothing sets it: the build
passes no `--build-number` and `pyproject.toml` has no `tool.flet.build_number`, so every release is build 1 (the
x86_64 APK of 0.25.2 reports 4001, which is 4 × 1000 for its ABI plus 1). Play Console refuses a second upload with a
versionCode it has already seen, so the closed test (item 25) could never get an update. A phone also can't tell an
older APK from a newer one.
**Goal:** each version has its own, higher versionCode, worked out from the version itself.

### Behaviour
- Build number = major × 10000 + minor × 100 + patch: 0.25.2 gives 2502, 1.0.0 gives 10000. Higher versions always
  give higher numbers while minor and patch stay under 100. Every result is above the 1 in use today.
- With `--split` Flutter adds 1000, 2000 or 4000 per ABI. A phone keeps its ABI, so each ABI's own numbers must
  rise: they do.
- Two ABIs of nearby versions can share a number (armeabi-v7a 0.25.2 is 3502, as is arm64-v8a 0.15.2). Only the
  universal files and the AAB go to Play, so this never meets.
- A minor or patch of 100 or more stops the build with a message.
- A `--build-number` given on the command line wins.
- Windows and web builds are unchanged.

### Out of scope
- What the in-app updater compares (the version text).

### Implementation
1. `src/renar_frontend/launcher.py`: `_android_build_number(version: str) -> int` next to `_project_version()`
   (about line 961), raising `SystemExit` for a part of 100 or more.
2. Same file, `build()`: for `apk` and `aab` append `--build-number <n>` to the Flet arguments unless already there.
   flet_cli passes it on (`flet_cli/commands/build.py`, `self.options.build_number`).
3. `ruff format` and `ruff check` by hand, `metadata -m` on each edited file.

### Tests
- `tests/test_launcher_build_tooling.py`: the numbers above; rising across 0.25.2, 0.25.3, 0.26.0 and 1.0.0; a part
  of 100 refused; `apk` and `aab` get the argument, `windows` and `web` don't; a given `--build-number` is kept.

### Docs
- `README.md` "Build": one line on the number. `docs/design-decisions.md`: why it comes from the version.
  Changelog (Fixed): "Android builds carry a build number that rises with every version".

### Done when
- [ ] `aapt dump badging` on a new universal APK shows the expected versionCode, and on each split APK that plus
      1000, 2000 and 4000.
- [ ] On the emulator a new APK installs over 0.25.2 with `adb install -r`, and 0.25.2 over it is refused.
- [ ] The whole suite passes.

## 44. Confirm sign-up on a real phone

**[Pending manual review]**

**Why:** no one could register on prod until 2026-11-24, because a setting gave the app the test key of the human
check (Cloudflare Turnstile). The setting is fixed and the check now loads, but on the emulator it never finishes:
Cloudflare doesn't pass an emulator as a person. So sign-up on 0.25.2 has not been seen working from start to end.
**Goal:** someone creates an account on a real phone, or the step that fails is known and has its own item.

### Behaviour
- As shipped; this item only checks it.

### Out of scope
- Any code change. A bug found here becomes a new item.

### Implementation
1. Install 0.25.2 on a phone and open Create account. Use an e-mail address you can read.
2. Wait for the human check to turn to done, then create the account.
3. Enter the code from the e-mail and reach Home. Note how long the check took.
4. Do it once on Wi-Fi and once on mobile data, with the phone in light and in dark.
5. Delete the account from Profile.

### Tests
- None new.

### Docs
- None, unless the phone behaves differently from what `docs/design-decisions.md` says.

### Done when
- [ ] An account was created on a real phone on 0.25.2 or later, code included.
- [ ] The human check finished on Wi-Fi and on mobile data.

## 50. Decide what to do with the old releases that carry the Windows user name

**[Pending manual review]**

**Why:** the APKs and other files of 0.22.0, 0.23.0, 0.23.1, 0.24.0 and 0.24.1 hold the build machine's user folder
in their compiled code. They are public on GitHub and GitLab, and some are still on Codeberg. 0.25.2 has none. Item 42
stops it from happening again but leaves the old files as they are.
**Goal:** the owner has chosen, and the forges match the choice.

### Behaviour
- Recommended: delete the files of those releases on all three forges, and keep the releases, their tags, notes and
  dates, with one line pointing to the latest version. Rebuilding them would publish new files under old versions.
- The other choice is to leave them, and to write that down.

### Out of scope
- Rewriting git history: the name is in the built files, not in the commits.
- The in-app updater, which has only 0.25.2.

### Implementation
1. Ask the owner which of the two.
2. To delete: list each release's files on each forge first and show the list, then delete them (`gh release
   delete-asset`, the GitLab package and its links, Forgejo's assets API). Never delete the releases.
3. Add to the notes of each: "The files of this version were removed; get the latest version instead." Keep dates as
   they are.
4. Open each download address without signing in: it must be gone.

### Tests
- None: no code.

### Docs
- `docs/design-decisions.md`: the choice and its date. Links to old files in `README.md`, if any, go to the latest.

### Done when
- [ ] The choice is written down.
- [ ] If deleted: no file of those versions can be downloaded from any forge, and the releases keep their dates.

## 51. Send the device's UTC offset and show each watch on its own local day

**[Pending manual review]** · Area: Watch history

**Why:** the app half of renar-backend's item 59. The server can't know the user's clock, so stats count in UTC days,
and the diary groups every watch by the device's clock of today (`entry_day` in `views/stats/diary_view.py`), which is
wrong for a watch made in another time zone.
**Goal:** streaks and weekdays in Stats follow the user's clock, and the diary lists a watch on the day it was watched.

### Behaviour
- Every request carries `X-UTC-Offset`, the device's current offset in minutes; stats asks with `utc_offset` as well.
- In the web app neither is sent: `serve_web.py` runs the app in a server process, whose clock isn't the visitor's.
- The diary groups a row by its own `utc_offset_minutes` when it has one, else by the device's clock, as today.
- An older server ignores the header and gives no offset: nothing changes.
- Daylight saving: the offset is read for each request, never kept.

### Out of scope
- Finding the visitor's clock in the web app.

### Implementation
1. `src/renar_frontend/client_clock.py` (new, with header and named logger): move `local_utc_offset_minutes` here from
   `diary_view.py` and import it there. On a platform error it answers None, logged at WARNING.
2. `src/renar_frontend/api_client.py`: `ApiClient` gets `sends_clock: bool`, set from `not page.web` in `main.py` where
   it is created; `_headers` adds the header, signed out too. `stats()` takes `utc_offset: int | None`.
3. `src/renar_frontend/views/stats/stats_shared.py`, `load_stats`: pass it. The `"stats"` cache key stays.
4. `src/renar_frontend/views/stats/diary_view.py`, `entry_day`: use the row's offset.
5. `uv run ruff format` and `uv run ruff check` (by hand, never `--fix`), `metadata -m` on edited files, `-c` on the
   new one.

### Tests
- `tests/test_client_clock.py` (new): summer and winter, half-hour zones, a platform error.
- `tests/test_api_client.py`: header present, absent on web, read again on each request; `stats` parameter.
- `tests/test_diary_view.py`: +120 and -300 rows, a row without offset, `regression` for a watch at 00:30;
  `tests/test_property.py`: any offset within range gives a day at most one from UTC's.
- `tests/test_stats_activity_view.py`; `tests/snapshots/api_client_public_methods.json` updated.
- `tests/integration/test_contract.py` and `test_api_live.py`: the real server stores it.
  `tests/integration/test_e2e_stats.py`: the web app sends no header.

### Docs
- `docs/design-decisions.md`. Changelog (Fixed): "Stats and the diary follow your local time".

### Done when
- [ ] On an emulator set to +120, an episode marked at 00:30 is listed on that day and counts for it in Stats.
  Steps: start the backend with item 59 (`uv run dev` in renar-backend) and the AVD; `adb shell settings put global
  auto_time_zone 0`, `adb shell setprop persist.sys.timezone Africa/Cairo` (UTC+2 in winter, so +120); set the
  emulator clock to 00:25 local (`adb shell su 0 date MMDD0025YYYY.00` on a userdebug image, else Settings → System
  → Date & time); install `uv run build apk --split` and sign in; at 00:30 mark an episode watched. Check: Stats →
  Diary lists it under today's date (not yesterday's), and Stats → Activity counts it for today's weekday and
  streak. Then restore `auto_time_zone 1` and the time zone, and quit the emulator (`adb emu kill`).
- [x] The app works against a server without item 59: an older server ignores the header and sends no
  `utc_offset_minutes`; rows without it fall back to the device's clock (`test_diary_view.py`
  `test_a_row_without_an_offset_uses_this_device_s_clock`), and `stats` only adds a query parameter.
- [x] Unit (`test_client_clock.py`, `test_api_client.py`, `test_diary_view.py`, `test_property.py`,
  `test_stats_shared.py`, `test_stats_activity_view.py`, `test_main_bootstrap.py`, snapshot), integration
  (`test_contract.py::test_watch_clock_and_dates_contract`, `test_api_live.py::TestWatchClock`) and browser
  (`test_e2e_stats.py::test_the_web_app_sends_no_clock`) tests pass. The whole suite: left to the owner's run.

## 52. Show and edit when something was watched

**[Pending manual review]** · Area: Watch history

**Why:** the app half of renar-backend's item 60. The date of a first watch is only visible in the diary, and no date
can be changed, so what is marked late is dated wrong for good.
**Goal:** an episode's or film's page says when it was watched, and a tap changes it. Done after item 51.

### Behaviour
- Under the watched control of an episode (`views/title/episode_view.py`) and of a completed film
  (`views/title/title_view.py`) a line reads "Watched 05 Jan 2026 21:40" (`format_moment`, in the watch's own offset
  when it has one) with a small pencil. Not shown when not watched or when the server has no such field.
- A completed film without a date (old imports) shows "Add the date you watched it".
- Tapping it opens the system date picker, then the time picker, starting at the stored moment; dismissing either
  changes nothing. These two platform pickers are the only dialogs: there is no inline way to pick a date.
- Dates go from 1900 to today; today's times ahead of now are refused in place.
- The rewatch and rating history lists get the same pencil on each row, first watch included.
- Same moment chosen: no request. While saving, the control is greyed out and doesn't react.
- A refusal or no connection shows the app's own text in the user's language, and the old date comes back.
- Afterwards the page, Home order, diary and stats caches show the new date without a restart.
- Works in light and dark; at 360 px the line wraps instead of being cut.

### Out of scope
- Choosing a date while marking. Editing from the diary.

### Implementation
1. `src/renar_frontend/api_client.py`: `set_watch_date(item_id, moment, season=None, episode=None)` and
   `set_watch_event_date(item_id, event_id, moment)`; `moment` is an aware datetime and gives both fields. Drop the
   caches the other watch writes drop.
2. `src/renar_frontend/views/title/watch_date.py` (new): `watch_date_line(...)` and `pick_moment(page, start,
   on_picked)`, used by the four places. No logic in the views.
3. `src/renar_frontend/media_labels.py`: `format_moment` takes an optional offset.
4. `episode_view.py`, `title_view.py`, `rewatch_widget.py`, `rating_history_dialog.py`: add the line or pencil.
   `WatchEventsDialog.change` runs the save.
5. `src/renar_frontend/i18n/translations.py`: every new string in GL, PT, ES and EO (EN is made from the keys);
   `tests/snapshots/locale_table_sizes.json`.
6. Format and lint by hand, headers.

### Tests
- `tests/test_watch_date.py` (new): shown, hidden, no date, picked, each dismissal, same moment, future, refusal,
  no connection, double tap, offset. `tests/test_media_labels.py`.
- `tests/test_episode_view.py`, `test_title_view.py`, `test_rewatch_widget.py`, `test_rating_history_dialog.py`,
  `test_api_client_endpoints.py`, `test_translations.py`.
- `tests/integration/test_contract.py`; `test_e2e_episodes.py`: change a date in the browser and read it from the API
  and the diary. `test_visual.py`: both pages, light and dark, 360 px, longest language.

### Docs
- `README.md` if it lists the title page's actions, `docs/design-decisions.md`. Changelog (Added): "See and change when
  you watched something".

### Done when
- [ ] On Android and web, a film dated to 2015 shows there in the diary. Web: done by
  `test_e2e_episodes.py::test_a_watch_date_changed_in_the_browser_reaches_the_api_and_the_diary` (types 03/02/2015
  in the browser's date picker, then reads the date back from the API and the diary). Android steps: start the
  backend with item 60 and the AVD, install `uv run build apk --split`, sign in, open a finished film, tap "Watched …"
  under its controls, pick 2 Mar 2015 and any time; check the line shows it, then Stats → Diary → "Films" lists the
  film under 02 Mar 2015. Repeat once with the emulator in light mode (`adb shell cmd uimode night no`) and look at
  the line; restore `night yes` and quit the emulator (`adb emu kill`).
- [x] Screenshots in light and dark: `tests/integration/visual_baselines/film_watch_date_{dark,light,eo_360}.png`
  and `episode_watch_date_{dark,light,eo_360}.png` (Esperanto, the longest labels, at 360 px), reviewed.
- [x] Unit (`test_watch_date.py`, `test_media_labels.py`, `test_episode_view.py`, `test_title_view.py`,
  `test_rewatch_widget.py`, `test_rating_history_dialog.py`, `test_api_client_endpoints.py`, `test_translations.py`,
  snapshots), integration (`test_contract.py`, `test_api_live.py`), browser (`test_e2e_episodes.py`) and rendered
  (`test_visual.py -k watch_date`) tests pass. The whole suite: left to the owner's run.

## 53. Choose where something was watched

**[Pending manual review]** · Area: Watch history

**Why:** the app half of renar-backend's item 66, a user priority since 2026-07-21. There is nowhere to say on which
service or place something was watched.
**Goal:** one tap on an episode's or film's page sets the place, and the next episodes of the show keep it. Done after
item 52.

### Behaviour
- Beside the watch date (item 52) a chip shows the place: the service's logo and name, or an icon and "Cinema", "TV",
  "Disc", "File", "Other"; "Where?" when empty. Not shown when not watched, or with a server without the feature.
- Tapping it opens the choices in the page, under the line (no dialog): the five places and the services, the ones used
  before on this device first, then by the server's order, with a search field. Tapping the chosen one again clears it.
- The list is fetched once per session. Failing to load it says so in place with "Try again"; the five places work.
- Saving greys the choices out; a failure restores the old one and says so in the user's language.
- The diary row shows the service's logo or the icon, with its name as the tooltip.
- The services used before are remembered between runs, per account.
- Light and dark; logos get the app's halo when they would vanish on the background (`needs_halo`).

### Out of scope
- Filters and statistics by place. Real availability (backlog item B22).

### Implementation
1. `src/renar_frontend/api_client.py`: `streaming_providers()`, `set_watch_place(...)`, `set_watch_event_place(...)`.
2. `src/renar_frontend/views/title/watch_place.py` (new): the chip and the list; `watch_place_prefs.py` (new): the
   remembered services in `SharedPreferences` under `renar.watch_places.<user id>`.
3. `episode_view.py`, `title_view.py`, `views/stats/diary_view.py`: show it. Logos through `poster_src` and the disk
   cache, loaded off the UI loop.
4. `src/renar_frontend/i18n/translations.py`: GL, PT, ES, EO; the snapshot of table sizes.
5. Format and lint by hand, headers (`-c` on new files).

### Tests
- `tests/test_watch_place.py`, `tests/test_watch_place_prefs.py` (new): each choice, clear, search, order, load failure
  and retry, save failure, double tap, older server, unreadable preference.
- `tests/test_diary_view.py`, `test_episode_view.py`, `test_title_view.py`, `test_api_client_endpoints.py`,
  `test_translations.py`, the API snapshot.
- `tests/integration/test_contract.py`; `test_e2e_episodes.py`: set a service, mark the next episode, it has it.
  `test_visual.py`: open and closed, light and dark, 360 px, longest language.

### Docs
- `docs/design-decisions.md`. Changelog (Added): "Say where you watched something".

### Done when
- [x] On web, the place set on one episode appears on the next one marked, and can be cleared:
  `test_e2e_episodes.py::test_a_service_set_on_an_episode_carries_to_the_next_one_marked_and_clears` sets TMDB's
  first service in the browser, checks its logo is drawn in the chip, marks the next episode (same service) and
  clears it; `test_contract.py::test_streaming_place_contract` passes.
- [ ] On Android, the same. Steps: start the backend (with TMDB) and the AVD, install `uv run build apk --split`,
  sign in, open a watched episode, tap "Where?" beside its date, pick a service (its logo shows in the chip), mark
  the next episode from the show page and open it: the same service; tap the chip, tap the service again:
  "Where?". Check once in light mode (`adb shell cmd uimode night no`, back to `yes` after), then quit the
  emulator (`adb emu kill`).
- [x] Screenshots in light and dark: `tests/integration/visual_baselines/film_watch_place_{closed,open}_{dark,light,
  eo_360}.png` (Esperanto at 360 px; open offline, so the services row shows its failure with "Try again"), reviewed.
- [x] Unit (`test_watch_place.py`, `test_watch_place_marks.py`, `test_watch_place_prefs.py`, `test_diary_view.py`,
  `test_episode_view.py`, `test_title_view.py`, `test_watch_date.py`, `test_api_client_endpoints.py`,
  `test_translations.py`, snapshots), integration (`test_contract.py::test_watch_place_contract`,
  `test_api_live.py::TestWatchPlace`), browser and rendered tests pass. The whole suite: left to the owner's run.

## 54. Check a release signature before installing an APK update

**[Pending manual review]**

**Copies for the backup (2026-12-02):** every renar key still waiting for KeePass is also in `~/Desktop/claudeshareme/renar-release-keys/` (admin, backend and frontend minisign keys, the admin keystore and its `.pass.gpg`). After saving them in KeePass, delete that folder as well (`shred -u ~/Desktop/claudeshareme/renar-release-keys/*`, then remove the folder).

**Done on 2026-11-30 (frontend):** `ed25519.py`, `update_signature.py`, `release_sign.py`
(`uv run renar-sign`), signing in `--publish`, the app's checks in `app_update.py`, tests
(`test_ed25519.py`, `test_update_signature.py`, `test_app_update_signature.py`,
`test_release_sign.py`), README "Release signing" with both public keys. The key pair is in
`~/.release-keys/` (signing key also as `renar-frontend-release-signing.key.gpg`, checked
byte-identical). Left:
1. Owner: save `~/.release-keys/renar-frontend-release-signing.key` and
   `…-backup.key` in KeePass, then say so; then shred both plain files
   (`shred -u -z -n 3 <file>`), keeping the `.gpg`.
2. Backend (renar-backend): accept the `signature` form field on `POST <ADMIN_PATH>/app-releases`,
   store it, and return it with `blake3` from `GET /app-releases/latest`. Until then the app offers
   no update (none is signed), so this frontend version must not reach users before that backend
   is on prod (release gate).
3. On the test phone: a signed update installs and an unsigned one is not offered.

**Why:** `src/renar_frontend/app_update.py` downloads the APK the backend's
`GET /app-releases/latest` names and checks only its size and SHA-256, both taken from that same
JSON answer. Anyone who can change that answer (a compromised backend or admin token) can hand out
any APK with a matching hash; only Android's own check that the APK is signed with the same
certificate stands in the way. The updater standard (`~/.claude/memory/feedback_in_app_updater.md`,
section 4) requires a minisign-format signature over the BLAKE3 digest, checked with a public key
built into the app, before the update is offered.
**Goal:** the Profile tile and the start-up SnackBar offer only APKs signed with the renar release
key; an unsigned or wrongly signed one is never offered and the log says why.

### Behaviour
- `GET /app-releases/latest` also returns `blake3` (it already does: renar-backend
  `schemas.py` `AppReleaseOut`) and the `.minisig` text (backend half: add a `signature` field,
  filled from the `.minisig` uploaded with the APK by `uv run build apk --split --publish`).
- The app verifies the signature over `blake3` with its built-in key before showing the offer,
  and checks the downloaded file's BLAKE3 against it (SHA-256 is kept as well while older backends
  answer without `blake3`). Android has no blake3 wheel: use a pure-Python BLAKE3 or have the
  backend sign the SHA-256 instead; decide by measuring a 40 MB APK on the test phone (under 3 s
  is acceptable) and record the choice in `docs/design-decisions.md`.
- No signature, a bad one or a digest mismatch: no offer, a WARNING log line naming the reason.

### Out of scope
- The backend's own one-click update (renar-backend item 69), though both use the same key format.

### Implementation
1. renar-backend: store and return the `.minisig` for each uploaded APK (migration, schema field).
2. `src/renar_frontend/launcher.py`: sign each APK at `--publish` time with the key in
   `~/.release-keys` and upload the `.minisig`.
3. `src/renar_frontend/app_update.py`: built-in public key, minisign parsing and Ed25519 check
   before `AVAILABLE`; digest check after download.

### Tests
- `tests/test_app_update.py`: good signature offered; missing, tampered and wrong-key ones not
  offered, each with its log reason; a download whose digest differs is discarded.

### Docs
- `README.md`: the public key and how to verify an APK by hand. Changelog: "App updates are
  installed only when they carry the project's release signature".

### Done when
- [ ] On the test phone, a signed update installs and an unsigned one is not offered.
- [ ] Both suites pass.

## 56. Brand the boot screen again on Flet 1.1

**[Pending manual review]**

**Status 2026-12-01:** the code is done and tested (Flet 1.1 extension route: `flutter_packages/flet_apk_installer` `createBootScreen` + `lib/src/boot_screen.dart`, `launcher._stamp_boot_screen()`, `[tool.flet.boot_screen] name = "renar"`, the build-time patches removed; tests `tests/test_boot_screen_wiring.py`, `TestBootScreenStamp` in `tests/test_launcher_build_tooling.py`). Not verified here: this machine has no Dart/Flutter SDK, no Android SDK and no emulator, so the Dart is not compiled yet. Open steps are below.

**Why:** found while building for items 42 and 43 on 2026-11-30: every `uv run build apk` now logs
"build/flutter/lib/main.dart has no 'final showAppBootScreen = …': Flet's template changed, its startup
screen stays" (four such lines) and "…flet-1.1.2/lib/src/widgets/loading_page.dart is missing: this build
keeps Flet's own loading screen". Flet 1.1.2 replaced both things `launcher.py` patches: the boot and startup
screens are no longer constants in `main.dart` (`_patch_startup_screen`, `_STARTUP_SCREEN_PATCHES`) and
`loading_page.dart` is gone (`_patch_loading_page`, `_branded_loading_page_dart`). So the app shows Flet's
stock boot screen (a spinner on Flet's default colours) instead of Renar's themed one, and both patches do
nothing.
**Goal:** from the tap on the icon to the first screen, the app shows Renar's branded boot screen in the
saved theme, as before Flet 1.1, and the build no longer logs those warnings.

### Behaviour
- The boot screen reads the saved theme (`renar.theme` / `renar.custom_theme` in SharedPreferences) and
  paints its background and accent from it, exactly as `_branded_loading_page_dart()` did; no saved theme:
  the default theme, light or dark following the OS.
- It covers both boot stages Flet 1.1 has (`BootStage.preparing`, the first-run unpack, and `startingUp`)
  and shows Flet's error view on a boot error.
- Web and Windows builds are unchanged (they don't use the boot screen).

### Out of scope
- The OS-level launch splash (`[tool.flet.splash]`), which is a static image and still works.

### Implementation
1. Flet 1.1 (`flet_cli/commands/build_base.py` `_resolve_boot_screen`) reads `[tool.flet.boot_screen]`:
   `name` picks the screen, `[tool.flet.boot_screen.<name>]` its options, and a `FletExtension` provides
   a named screen by overriding `createBootScreen(name, options, status)`
   (`flet-1.1.2/lib/src/flet_extension.dart`). Add that override to the local extension
   `flutter_packages/flet_apk_installer/src/flutter/flet_apk_installer/lib/src/extension.dart`, returning a
   `RenarBootScreen` for the name `renar` (new file `lib/src/boot_screen.dart` there, the Dart that
   `_branded_loading_page_dart()` generates today, adapted to a widget that takes `status`).
2. The theme table that Dart needs is generated from `branding/themes.py` (`_theme_splash_table()`): write it
   into the extension's Dart at build time (a generated `lib/src/boot_themes.dart`, stamped by `launcher.py`
   before `_stage_flutter_extensions()`), or pass it through the boot screen's options in `pyproject.toml`;
   choose the stamp if the table is over 2 KB (the options are base64 JSON in `flet_generated.dart`).
3. `pyproject.toml`: `[tool.flet.boot_screen] name = "renar"`.
4. `launcher.py`: delete `_patch_startup_screen`, `_STARTUP_SCREEN_PATCHES`, `_patch_loading_page`,
   `_resolve_flet_package_dir` if nothing else uses it, and their rebuild triggers in `build()`; grep their
   tests (`tests/test_launcher_build_tooling.py`) and replace them with tests of the stamp.
5. `ruff format` and `ruff check` by hand, `metadata -m` on each edited file, `-c` on new ones.

### Tests
- `tests/test_launcher_build_tooling.py`: the stamp writes every theme from `THEMES` with its colours;
  `build()` no longer calls the removed patches.
- `tests/test_pyproject_flet.py` (or the existing pyproject test): `[tool.flet.boot_screen]` names `renar`.
- Emulator (`renar_test`): cold start of a fresh install and of an update, light and dark OS, a saved custom
  theme: screenshots show the branded boot screen in that theme.

### Docs
- `docs/design-decisions.md`, "Startup-screen changes are verified by measuring a real cold start" and the
  loading-page entry: the Flet 1.1 extension route replaces the patches. Changelog (Fixed): "Android: the
  start-up screen shows Renar's look again".

### Done when
- [x] `uv run build apk --split` logs none of the warnings above (2026-12-02, 0.27.2 + the boot-look fix: none in the build log).
- [ ] Emulator screenshots show the branded boot screen in light, dark and a custom theme. Light and dark checked on 2026-12-02 (`renar_test`, fresh install and a second cold start, signed out: the boot screen has the sign-in screen's look). Open: a saved custom theme and a signed-in cold start with no theme picked (the default look), which need an account on the emulator. Steps: `adb install -r build/apk/renar-frontend-x86_64.apk`, `adb shell am force-stop app.renar`, then `adb shell monkey -p app.renar -c android.intent.category.LAUNCHER 1` (cold start) and screenshot the first frames for light and dark OS, and for a saved custom theme (set it in Appearance, then force-stop and cold-start).
- [x] The whole suite passes (2026-12-02 on the boot-look fix: unit 4286, integration 32, visual 21, security 2, UI 73).

## 59. Name Breren as the Windows app's company, moving the data folder

**[Blocking for 1.0]**

**Why:** found on 2026-12-02 while checking the 0.27.2 Windows build: `pyproject.toml`'s `[tool.flet]` has `product`
and `org` but no `company`, so Flet uses its placeholder. The Windows app keeps its data in
`%APPDATA%\Your Company\Renar\data` (the splash colour cache, `.splash_colors.json`) and logs to
`%LOCALAPPDATA%\Your Company\Renar\console.log`, and the exe's file properties say "Your Company". After 1.0, moving
the folder means migrating real users' data, so it is done now.
**Goal:** the Windows build names Breren as its company everywhere Windows shows it, and an update from a version
that used `Your Company\Renar` keeps everything it had there.

### Behaviour
- Data in `%APPDATA%\Breren\Renar`, logs in `%LOCALAPPDATA%\Breren\Renar`; the exe's Properties → Details show
  Breren as the company and in the copyright line.
- First start after the update: when `%APPDATA%\Your Company\Renar` exists and the Breren folder doesn't, its
  contents move over (a move, not a copy, so no stale twin is left), logged at INFO; a failed move is logged as a
  warning and the app starts with the new, empty folder.
- Android, iOS and web are unchanged (their data paths don't contain the company).

### Implementation
1. `pyproject.toml` `[tool.flet]`: `company = "Breren"` and `copyright = "Copyright (C) <year> Breren"`. Check in
   Flet 1.1.2's `flet_cli/commands/build_base.py` which keys feed the Windows runner's version resource and the app
   data path, and that `org` and `bundle_id` stay as they are (the Android applicationId must never change).
2. A small module (e.g. `src/renar_frontend/platform_data.py`) with the one-time move, called early in `main.py`
   on Windows only (`page.platform == ft.PagePlatform.WINDOWS and not page.web`), before anything reads the data
   folder (`cached_splash_colors()`); the move runs off the UI loop.
3. `ruff format` and `ruff check` by hand, `metadata -m` on each edited file, `-c` on new ones.

### Tests
- Unit: the move with an old folder only, a new folder only, both (nothing moves), and a failing move (logged).
- Build: `uv run build windows`, then the exe's version resource (PowerShell
  `(Get-Item renar-frontend.exe).VersionInfo`) names Breren; start it with an old `Your Company\Renar` folder
  present and check the files arrive under `Breren\Renar`.

### Docs
- `docs/design-decisions.md`: where the Windows app keeps its data and why it moved. Changelog (Changed): "Windows:
  the app keeps its data under Breren; an update moves it there".

### Done when
- [ ] The Windows exe's properties and both folders say Breren.
- [ ] An update from 0.27.x keeps the splash cache (no first-launch look on the next start).
- [ ] The whole suite passes.

## 68. Authenticator code at login, and anyone can turn one on

Area: Auth / Profile

**Goal:** after the password, an account with an authenticator sees a code screen; an admin without one is taken
through setting one up before the app opens; in Profile, anyone can turn an authenticator on or off and manage
recovery codes.

**Why:** the owner asked for it on 2026-12-07: the code is asked of those who set one up, and required for admins.
Today the app signs in on the password alone, which for an admin account opens everything but the panel.

**Today:** `ApiClient.login` (`api_client.py`) posts `/auth/login` and stores the token; the screens are in
`views/auth/auth_views.py`. Needs renar-backend item 77 (`code_required` / `authenticator_required` answers, the
`/auth/login/code` and `/auth/authenticator/*` routes).

### Behaviour
- Login answer `code_required`: a code screen (6 digits or a recovery code, the one-time-code autofill hint, paste
  works), a wrong code shows the error and keeps the screen; "Back" returns to the password.
- `authenticator_required`: a set-up screen with the QR code, the key as text with a copy button, a code field; then
  the ten recovery codes once, with copy and "I saved them".
- Profile › Security: turn on (same set-up screens), new recovery codes, turn off (asks a code; hidden for admins).
- The same on Android, desktop and web, light and dark, in every locale.
- Older backends without item 77: login works as today (no new answer ever arrives).

### Out of scope
- The backend (renar-backend item 77).

### Implementation
1. `api_client.py`: the code step and the authenticator calls; typed results for the two new answers.
2. `views/auth/`: code screen and set-up screen; Profile: a Security section.
3. Every locale file: the new strings.

### Tests
- Unit: each login answer routes to the right screen; wrong code keeps it; recovery codes shown once.
- Rendered tests (web and Android, light and dark): code screen, set-up screen, recovery codes, Profile › Security.

### Docs
- `README.md` (sign-in), user docs. Changelog: "Login asks for your authenticator code when you have one; admins
  must set one up".

### Done when
- [ ] Signing in as an admin on a real phone asks for the code, and the panel's code works there.
- [ ] All locales are complete; the full suite and the rendered tests pass.

## 69. Tell the signup whether the username is free while it is typed

[Blocking for 1.0]

Area: Auth

**Why:** on the signup screen (`views/auth/auth_views.py` `register_view`) nothing is checked while typing. Only
**Create account** sends the form, and a taken name comes back as the red line "Username or email already taken"
under the form, without saying which field, so the person guesses and submits again. The owner chose on 2026-12-08
a check as the name is typed (like GitHub's signup), after weighing the server load: one tiny request per pause in
typing. The server side is renar-backend item 79 (`GET /auth/username-available`, after its item 78); this item
needs that backend release.

**Goal:** while the person types a username, a line right under the field says **Checking…**, then **Available**
(green) or **Taken** (the error colour), or the form's own reason for an invalid name, in the app's language, in
light and dark.

### Behaviour
- The check starts 0.5 s after the last keystroke, only when the trimmed name has 3 or more characters; under 3, the
  line is empty.
- A newer keystroke cancels a pending check, and an answer for a value that is no longer in the field is dropped.
- `available: true` → "Available" with a check icon, green (`ft.Colors.GREEN` tuned for contrast on both themes; the
  rendered tests check it); `reason: "taken"` → "Taken"; `reason: "invalid"` → the server's message, translated
  when the form already has that string.
- A failed check (no network, 429, a backend without the route answering 404) shows nothing and logs a WARNING; the
  submit still checks, so no one is blocked. The **Create account** button is never disabled by this line.
- A draft restored from `_auth_draft` is checked once when the screen opens.
- Typing never waits on the network: the request runs in a thread (`asyncio.to_thread`).

### Out of scope
- The e-mail field (never checked live, so it can't reveal who has an account).
- Suggesting free names.

### Implementation
1. `src/renar_frontend/api_client.py`: `username_available(name: str) -> dict`, `GET /auth/username-available`,
   unauthenticated, next to `registration_status`.
2. `src/renar_frontend/views/auth/username_check.py` (new, within the clean-code limits; `register_view` is parked
   for BACKLOG B39 and must not grow): a small class holding the field, the status `ft.Text`, the pending task and the
   last checked value, with `on_change(value)` doing the debounce and `_show(result)` painting the line.
3. `views/auth/auth_views.py` `register_view`: create the checker, chain its `on_change` after `_save_draft`, put the
   status line right under the username field.
4. `src/renar_frontend/i18n/translations.py`: "Checking…", "Available", "Taken" in GL, PT, ES and EO (EN is built
   from the keys).

### Tests
- `tests/test_username_check.py`: debounce (two quick changes → one call), under-3 → no call, stale answer dropped,
  each answer's text and colour, 404/429/network error → empty line plus a WARNING log, button never disabled.
- `tests/test_api_client.py`: the request path, no token sent.
- `tests/test_i18n*`: the three strings exist in every locale.
- `tests/integration/test_e2e_account.py` (`-m ui`): type a free name → "Available", a taken one in another case →
  "Taken", against the live backend.
- `-m visual`: the signup screen with each line, light and dark (reviewed baselines).

### Docs
- `README.md` (signup), `docs/design-decisions.md` (why live, why only the username, why errors stay silent).
- Changelog: "The signup says whether a username is free while you type it".

### Done when
- [ ] Every Behaviour case has a passing test, the rendered ones in light and dark.
- [ ] Checked by hand on web and on the Android emulator against a backend with item 79.
- [ ] Ruff, the limits test and the full suite pass.

## 70. Give every screen a light and a dark rendered baseline

Today `tests/integration/test_visual.py` checks only a few screens, and most in one look. Library, the title page,
Profile, Stats and the Premium style screen have one baseline each (dark). Only Profile → About and the watch date
and place lines have both. Home, Explore, Upcoming, Social, Notifications, Import, Export, Edit profile, Legal,
Licence, the Themes builder, the Stats sub-views, and the welcome and sign-in/sign-up screens have none. A colour that
breaks in one look on one of those screens ships unnoticed. Every screen needs both looks, checked by its rendered
pixels.

### Behaviour
- Every screen listed above has a `<screen>_dark` and a `<screen>_light` baseline in
  `tests/integration/visual_baselines/`.
- Library, title, Profile, Stats and Premium style gain the missing light one. The old single baselines become the
  `_dark` ones: rename them, never re-shoot them blind.
- The signed-out screens (welcome, sign-in, sign-up) follow the OS scheme, so their two looks come from the browser's
  `color_scheme`. Signed-in screens get light from the "Gruvbox light" theme, the way
  `test_light_theme_library_screen_matches_baseline` picks it.
- Nothing personal on screen: seeded test accounts and titles only.

### Out of scope
- Android rendered checks (the web build is what these tests drive).
- Changing any screen's look; a baseline that shows a real bug gets its own item.

### Implementation
1. `tests/integration/test_visual.py`: add a `scheme` parametrisation (`"dark"`, `"light"`) and a helper
   `_use_light_theme(page)` lifted from the light Library test (the Theme row click, then "Gruvbox light"), so each
   screen is one test that runs in both looks.
2. Signed-out screens: open the context with `color_scheme=scheme`, as
   `tests/integration/test_e2e_signed_out_themes.py` does.
3. One test per screen in the Behaviour list: navigate there (reuse `_login_and_skip_tour`, the `_NAV_*` points),
   wait with `_settled_png`, compare with `_compare_to_baseline(f"<screen>_{scheme}", ...)`. Seed through
   `api_client` and the `_itest/*` endpoints so every screen shows content, not an empty state, except where the empty
   state is the screen.
4. Keep the file within the clean-code limits: split it by area (`test_visual_signed_out.py`,
   `test_visual_library.py`, …) with the shared helpers in a support module once it grows past them.
5. Create the baselines with `UPDATE_SNAPSHOTS=1`, look at every PNG in both looks before committing it, and list
   them in the module docstring as the existing ones are.

### Tests
- The new tests are the work: `uv run pytest -m visual tests/integration` against a live backend.

### Docs
- `docs/design-decisions.md` (where `UPDATE_SNAPSHOTS` is described) and the README's test section: every screen has a
  light and a dark baseline, and how to add one.

### Done when
- [ ] Each screen in the Behaviour list has a reviewed `_dark` and `_light` baseline.
- [ ] `uv run pytest -m visual tests/integration` passes twice in a row with no baseline written.
- [ ] Ruff, the limits test and the full unit suite pass.

## 71. Move old-package copies to the new app with a bridge release

**Why:** v0.23.0 renamed the Android package from `com.breren.renar_frontend`
to `app.renar` (commit `116c9b0`). A copy from v0.22.x still runs the old
updater, which asks the backend's `GET /app-releases/latest?platform=...`
(`app_update.py` `check()` at tag `v0.22.0`), downloads today's APK, and Android
installs it as a second app beside the old one. The old copy never updates
itself, so it offers the same update again on every start. Today the only
help is a CHANGELOG note to uninstall by hand.
**Goal:** a person on a v0.22.x copy is told once, in their language, to
install the new app and uninstall the old one, with a button that opens the
download page. Their old copy stops offering updates.

### Behaviour
- An old-package copy that checks for updates gets one last "bridge" build
  under the old package id: same old app, plus a screen on start that says the
  app moved, with **Get the new app** (opens the release page) and the steps
  to sign in there and uninstall this one.
- After the bridge, the old copy is never offered a newer build.
- Copies under `app.renar` see no change.
- Data: the new app signs in to the same account, so nothing is lost; the
  screen says so.

### Out of scope
- Moving local-only settings between the two packages (Android doesn't allow
  it without a shared signature and user ID).

### Implementation
1. Find how the backend can tell an old copy apart: check the request headers
   v0.22.x sends (`api_client.py` at tag `v0.22.0`: User-Agent, app version
   header) and pick the one that identifies it. If none does, the bridge must
   be the newest build on the old platform names, served only to requests that
   lack the header newer copies send.
2. Build the bridge from tag `v0.22.0` on a branch: the "app moved" screen in
   every locale, its updater switched off, version `0.22.99`, old package id.
3. renar-backend: answer `GET /app-releases/latest` with the bridge for old
   copies (rule from step 1), with a test for each kind of client.
4. Publish the bridge to the updater only (not the forges' latest release).

### Tests
- Backend: an old client gets the bridge; a new client gets today's build;
  the bridge is never offered to the bridge itself.
- Bridge: the screen in every locale, light and dark; the button opens the
  page; no update check runs.

### Docs
- README FAQ: "I have two Renar apps". CHANGELOG of both repos.

### Done when
- [ ] On an emulator with v0.22.0 installed, the next update installs the
  bridge in place and its screen leads to the new app.
- [ ] The tests above pass.

## 72. Desktop in-app updater

**Why:** only the Android sideloaded APK updates itself (`app_update.update_supported` allows
`platform == "android"` and channel `apk`). The Windows, Linux and macOS copies, portable or installed, have no
updater, so a user keeps an old version until they download it by hand. The house rule is that every app has an
updater inside it, in every install mode. BACKLOG B52 covers only the Windows installer and the `.minisig` files, not
the updater. This item settles the open choice that B52 and B27 leave: the updater checks the forges (GitHub and
GitLab), as the spec says, not the backend.
**Goal:** a Windows, Linux or macOS copy of Renar tells its user when a newer release exists, verifies it, and installs
it from the app, whichever way the copy was installed. Android keeps its own install path (the APK installer).

### Behaviour
- Release builds have their target (`<os>-<arch>`) compiled in at build time. A build without one, or with an unknown
  one, is a build from source: it never checks, never replaces itself, and Settings says "This copy was built from
  source. Update it with git pull and a new build."
- Checks ask GitHub (`GET https://api.github.com/repos/<owner>/<repo>/releases/latest`) and GitLab
  (`GET https://gitlab.com/api/v4/projects/<owner>%2F<repo>/releases/permalink/latest`) at the same time over HTTPS
  only, 10 s to connect and 30 s for the whole check. The newest version either reports is considered. A source that
  fails is ignored while the other answers; only when both fail is the check failed, with each reason. Requests carry
  only the URL, `Accept` and `User-Agent: Renar/<version>`.
- A release is offered when it is newer and (not a pre-release, or the running copy is a pre-release). Its assets
  are `renar-<version>-<target>-portable.zip` or `…-setup.exe` (the asset names of B25/B52), each with a `.b3` and a
  `.minisig`. A release missing this target's binary, `.b3` or `.minisig` is shown as "has no build for this system
  yet"; a release nobody signed is never offered.
- The proof is checked before the binary is downloaded: the `.minisig` is in minisign's format (prehashed `ED`, a
  trusted comment `renar-release-v2 version:<version> file:<asset> blake3:<hash>`, a second signature over the first
  and the comment), signed by one of two Ed25519 keys compiled into the app. The `.b3` hash is compared with the
  download's BLAKE3 after it arrives, and the first signature is checked over its BLAKE2b-512 hash.
- The download streams in 64 KiB chunks to `<cache>/updates/renar-update-*`. It stops on cancel, when more than
  200 MiB arrive, after 60 s with no data, or after 30 minutes in total. A bad file or signature deletes it.
- Install: replace the running executable beside itself (Windows: move the old one aside and delete it after exit),
  then start the new one detached with the arguments the user had open. Work in progress is never cut off: if the
  app is busy the restart waits, and the banner says "Renar X is installed. It starts when you close Renar." with
  **Restart now**.
- Every install mode updates. A folder the user can't write to (an all-users install under `C:\Program Files`) is
  swapped by the app's own executable run as administrator with a helper argument (`--replace-installed <exe>
  <download> <blake3>`), handled before any window opens. The helper checks the copy's BLAKE3 again, updates the
  all-users registry record, and reports by exit code. A user who refuses the prompt is told "no permission".
- The banner and the update check run on every screen, the sign-in, lock and setup screens included. When the app
  meets data written by a newer version, it checks at once, whatever the automatic setting, and a failure only
  changes the Settings line.
- Settings › Updates: running version and build, the status line (up to date, available, skipped, failed with each
  reason, checked at 14:02), **Check for updates automatically** (on), **Check now**, **Skip this version**,
  **Stop skipping**, **Update and restart** / **Cancel**. Automatic checks: 60 s after start, then every 24 h after a
  success or 1 h after a failure.
- A copy of an older all-users install left in another folder is found through the all-users registry record and
  offered for removal (**Remove the old copy**, which runs that uninstaller with administrator rights).
- Errors are plain sentences in every locale: a checksum mismatch, a signature by no trusted key, a failed replace
  (with the download page to fall back on), a download that failed (with its reason and the page), and "the server
  didn't use HTTPS".
- Logging goes to one named logger, `renar::update`: info for check finished and download verified; warning for a
  failed check or a slow download; error for a refused signature, a checksum mismatch or a failed replace.

### Out of scope
- The Android APK and Play paths (they stay as they are), the Windows installer itself (B52), and the signing keys:
  the app's existing keys are reused, so no new pair is generated and no key is moved.
- Pre-release channels beyond the pre-release rule above.

### Implementation
1. `src/renar_frontend/update/`, one module per concern: `target`, `release`,
   `source` (one class per forge behind one `ReleaseSource` interface, one HTTP client), `check` (the status and the
   decision), `signature` (minisign form, BLAKE3 + BLAKE2b-512 in one pass), `download`, `install`, `registration`.
   Keep every file within the clean-code limits; the Android module `app_update*.py` stays as it is.
2. Extend `app_update.update_supported` into one rule that accepts every desktop release target, and wire the
   controller into `main.py` for those targets only.
3. Reuse `release_sign.py` (the GPG-encrypted signing key, `signature_text`, the checkout-version rule) and
   `update_signature.py` (the minisign format and the built-in public keys) for the desktop assets. Add no second
   signing tool. If either can't sign or verify a desktop asset as it is, stop and report which part is missing.
4. Read the built-in public keys from `update_signature.py` as they are; generate no new pair.
5. Settings › Updates and the banner, with every string in gl, pt, es and eo (`i18n/translations.py`).
6. Build: stamp the target into `_build_channel.py` (`launcher.py`), beside the existing channel stamp.

### Tests
- `tests/test_update_*.py` (unit, fakes for the sources): two-forge decision, one source failing, both failing with
  each reason, pre-release rule, no build for this target, a release nobody signed.
- Signature: a good `.minisig`, a wrong key, a changed trusted comment (other version, other asset, other hash), an
  unreadable file, and the legacy `Ed` mode refused.
- Download: checksum mismatch deletes the file, a signature failure deletes it, 200 MiB refused before any byte,
  60 s stall and 30 min deadline stop it, cancel stops it, redirects to plain http refused.
- Install (Windows, real files in a temporary folder): swap with the old one moved aside, the old one restored when the
  copy fails, leftovers older than 40 minutes removed, a locked folder goes to the elevated helper (mocked elevation).
- Registry record: written only when the folder matches, `DisplayVersion` last.
- Widget tree (fake page): banner and Settings line for each status, and no controls on a build from source.
- Rendered UI on Windows: the Settings line and the banner in light and dark (`tests/rendered`).
- i18n: every key in gl, pt, es, eo.
- Entry point: `--replace-installed` runs before any window and exits with 0, 1 or 2.

### Docs
- `docs/design-decisions.md`: the desktop updater and why it reads the forges, not the backend.
- `README.md`: the public keys and how to check a download with `minisign -Vm`.
- Changelog: "Windows, Linux and macOS copies check for, verify and install updates from inside the app".

### Done when
- [ ] A portable and an installed Windows copy each update from the banner, the all-users copy through the helper.
- [ ] A build from source shows the source line and no update controls.
- [ ] A tampered download is refused with its own message in every locale.
- [ ] Every test in the list above passes, and the rendered baselines are reviewed.
