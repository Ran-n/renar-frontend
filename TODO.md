[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/11/09 11:43:55.422000 )
[//]: # (+ Revised: 	2026/11/25 09:45:21.479274 )
[//]: # ( ---------------------------------------------------------------------- )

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
| **16** | **56** |

Next item number: 54

## Index

- [25. Finish the Play Console setup and start the closed test](#25-finish-the-play-console-setup-and-start-the-closed-test)
- [32. Verify in-app updates end to end on a real phone](#32-verify-in-app-updates-end-to-end-on-a-real-phone)
- [39. Complete Profile's About section: build, author, Breren, licenses and links](#39-complete-profiles-about-section-build-author-breren-licenses-and-links)
- [41. Show the sign-in logo and background of the new look after a light/dark switch](#41-show-the-sign-in-logo-and-background-of-the-new-look-after-a-lightdark-switch)
- [42. Fail a build that carries the build machine's user name](#42-fail-a-build-that-carries-the-build-machines-user-name)
- [43. Raise the Android build number with every release](#43-raise-the-android-build-number-with-every-release)
- [44. Confirm sign-up on a real phone](#44-confirm-sign-up-on-a-real-phone)
- [45. Keep uvicorn's log writing off the UI loop](#45-keep-uvicorns-log-writing-off-the-ui-loop)
- [46. Load the HTTPS certificates once, off the UI loop](#46-load-the-https-certificates-once-off-the-ui-loop)
- [47. Leave nothing behind when a test server fails to start](#47-leave-nothing-behind-when-a-test-server-fails-to-start)
- [48. Measure and bound the web server's memory per visitor](#48-measure-and-bound-the-web-servers-memory-per-visitor)
- [49. Give the welcome tour a light look](#49-give-the-welcome-tour-a-light-look)
- [50. Decide what to do with the old releases that carry the Windows user name](#50-decide-what-to-do-with-the-old-releases-that-carry-the-windows-user-name)
- [51. Send the device's UTC offset and show each watch on its own local day](#51-send-the-devices-utc-offset-and-show-each-watch-on-its-own-local-day)
- [52. Show and edit when something was watched](#52-show-and-edit-when-something-was-watched)
- [53. Choose where something was watched](#53-choose-where-something-was-watched)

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

**[Blocking for 1.0]** · Area: Publishing (app stores, web, going public)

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

**[Blocking for 1.0]** · Area: Profile, legal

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
- **App version** keeps its update button; its subtitle gains the build: `0.24.1 · Sideloaded APK`. The build comes
  from `api_client.build_channel()`: `apk` → "Sideloaded APK", `aab` → "Google Play", `web` → "Web", any other
  stamped value → that value title-cased, `source` → "Built from source".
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
4. `views/profile/app_update_tile.py`: subtitle `"{version} · {build}"` using `build_label`; the update states stay
   as they are.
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
- `tests/test_app_update_tile.py`: subtitle shows `version · build` for `apk`, `aab` and `source`.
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
- [ ] Profile → About shows every row in Behaviour, dark and light (screenshots from `uv run web`).
- [ ] An APK from `uv run build apk --split` opens both license pages offline on the emulator, and the Flutter
      group is not empty.
- [ ] The build stops on a package without license text (test).
- [ ] All new strings in every locale; full unit suite green; lint, format and headers done.

## 41. Show the sign-in logo and background of the new look after a light/dark switch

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

### Out of scope
- The About page's light and dark previews, which show a fixed ground each on purpose.

### Implementation
1. `src/renar_frontend/branding/__init__.py` `interactive_mark`: keep the mark's image and its draw and spin
   frames on `_InteractiveMark` (`set_look(b64, draw_frames, spin_frames)`: raises `_generation` so a reveal in
   progress ends, clears `_playing`, sets `img.src`), and read the frames from `self` instead of the closure.
2. Same file, `drawing_logo`: when `page` is given, register the mark in a weak set next to `_page_logos`.
3. Same file, `sync_logo_theme`: call `set_look` on every registered mark with the frames for the page's mode (the
   choice now in `drawing_logo`, moved to one helper both use). Load the frames off the UI loop if they aren't
   loaded yet: a device only pre-loads its own look's sets (`prewarm.py`, `branding.load_frame_sets`).
4. `src/renar_frontend/branding/themes.py` `show_theme`: stop the background difference at its source.
   `page.bgcolor` only reaches the view on screen, while every other view paints the theme's surface colour. Set
   `page.bgcolor = None` in `show_theme` and `apply_theme`, give each spec's `bgcolor` to the theme's
   `color_scheme.surface` instead, and have `cache_splash_colors` and the banner colours (`themes.py`, the two
   readers of `page.bgcolor` / `spec["bgcolor"]`) read the spec. Check every theme on Home, Library and a title in
   screenshots before and after: where the surface changes, take the spec's colour.
5. `ruff format` and `ruff check` by hand, `metadata -m` on each edited file.

### Tests
- `tests/test_branding.py`: a registered mark gets the new look's image and frames; a reveal in progress ends; a
  mark whose frames aren't loaded yet gets them without blocking.
- `tests/test_themes.py`: `show_theme` leaves `page.bgcolor` unset; the splash colours are unchanged.
- `tests/integration/test_e2e_signed_out_themes.py` `test_a_switch_while_signed_out_repaints_the_screen`: the
  background after the switch equals the one of a page opened in that look, and the logo's area has contrast of at
  least 3:1 with it.
- `tests/integration/test_visual.py`: review the baselines the background touches.

### Docs
- `docs/design-decisions.md`, the signed-out themes section: the logo and background follow too. Changelog:
  "After a light/dark switch the sign-in screens show the right logo and background".

### Done when
- [ ] On a device: switch both ways on sign-in and on sign-up; screenshots equal a cold start's in each look.
- [ ] The whole suite passes.

## 42. Fail a build that carries the build machine's user name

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

## 45. Keep uvicorn's log writing off the UI loop

**Why:** `async_logging.py` writes the app's log on its own thread so a slow disk can't freeze the screen, but
uvicorn has handlers of its own and doesn't use it. When a browser tab closes with an error, uvicorn
(`websockets_sansio_impl.run_asgi`) writes the whole traceback on the event loop that also serves every visitor. In
the rendered tests of 2026-11-23 that held the loop for 6.2 s and 4.5 s.
**Goal:** an error logged by uvicorn never holds the web app's event loop.

### Behaviour
- Uvicorn's and the app's lines come out in one stream, in order and in the app's format.
- The access log stays as it is now (shown or not), in the same format as the rest.
- On Ctrl+C the last lines are still written.
- If `async_logging` isn't running (`configure()` returned False), uvicorn keeps its own logging.

### Out of scope
- Why the tab's error happens (B24).
- Android and Windows builds, which don't run uvicorn.

### Implementation
1. `src/renar_frontend/serve_web.py` `run()`: pass `log_config=None` to `uvicorn.run(...)` so uvicorn adds no
   handlers. Its loggers then pass their records to the root logger, whose only handler puts them on the queue.
   Importing `main` (already done above that line) is what configured it.
2. Same place: when the root logger has no `async_logging` handler, leave `log_config` at uvicorn's default. Add
   `async_logging.is_running() -> bool` for that.
3. `ruff format` and `ruff check` by hand, `metadata -m` on each edited file.

### Tests
- `tests/test_async_logging.py`: `is_running()` before, during and after; a record with a traceback logged through
  `uvicorn.error` returns at once while the output handler is blocked, and comes out formatted once it's let go.
- `tests/test_serve_web.py` (new): `run()` with `uvicorn.run` replaced gets `log_config=None` when logging runs and
  the default when it doesn't.
- `tests/integration/`: existing runs show uvicorn's "Started server process" line in the server log.

### Docs
- `docs/design-decisions.md` "Logging runs on its own thread": add uvicorn. Changelog (Fixed): "Web: an error in one
  visitor's connection no longer pauses the app for the others".

### Done when
- [ ] The rendered suite shows no UI-loop hold whose stack is in `logging`.
- [ ] The whole suite passes.

## 46. Load the HTTPS certificates once, off the UI loop

**Why:** each session builds its own `httpx.Client` (`api_client.py`, `ApiClient.__init__` calling `_new_client()`),
and each one reads and parses the whole list of trusted certificates. It happens in `main.py` (`api = ApiClient(...)`,
about line 375) on the UI loop: 924 ms measured on a cold disk, repeated for each visitor on the web and added to the
start on a phone.
**Goal:** the certificates are read once per process, and never on the UI loop.

### Behaviour
- Start-up and a new web session don't wait for certificates before the first frame.
- The first request waits for them if they aren't ready.
- Certificate checking is exactly as strict as now; the same list (certifi, httpx's default) is used.
- `set_base_url()` (the phone app pointed at a PC) reuses them.
- If loading fails, the first request raises it, as today, and it is logged.

### Out of scope
- Closing clients on quit (B23).
- Clients made outside `ApiClient`: grep `httpx.` and leave any that aren't on the UI loop.

### Implementation
1. `src/renar_frontend/api_client.py`: a module function `_tls_context() -> ssl.SSLContext`, cached once per process
   behind a lock (`httpx.create_ssl_context()`, not cached when it raises).
2. Same file: `_client` becomes a property that builds the client on first use under an instance lock, with
   `verify=_tls_context()`. Grep every use of `_client`, in tests too: several replace it directly, so keep a setter.
   `set_base_url` drops the built client instead of building a new one.
3. `src/renar_frontend/main.py`: start `_tls_context` on a worker thread next to the prewarm thread, so it's ready by
   the first request.
4. `ruff format` and `ruff check` by hand, `metadata -m` on each edited file.

### Tests
- `tests/test_api_client.py`: making an `ApiClient` doesn't load certificates; two clients share one context; two
  threads asking at once load it once; a failure is raised and the next try loads again; `set_base_url` closes the
  old client and the next call uses the new address; certificate checking is on (`verify_mode`, `check_hostname`).
- `tests/integration/`: `no_ui_freeze` reports no hold in `create_default_context` or `load_verify_locations`.

### Docs
- `docs/design-decisions.md`: one paragraph by the logging one. Changelog (Changed): "The app starts without waiting
  for the HTTPS certificates to load".

### Done when
- [ ] A cold web start shows no UI-loop hold in `ssl`.
- [ ] The whole suite passes.

## 47. Leave nothing behind when a test server fails to start

**Why:** `tests/integration/conftest.py` deletes a server's log, schema and process only when the test session ends
normally. If `_wait_ready` or `_wait_prewarmed` fails, the log file stays open and stays on disk, and after a failed
`_wait_prewarmed` the web server itself keeps running. Temp holds 180 `renar-itest-*.log`, 11
`renar-itest-stalls-*.jsonl` and about 500 `renar-itest-*` folders from such runs and from runs that were killed.
**Goal:** a failed start, or an interrupted run, leaves no process, file or schema.

### Behaviour
- A start that fails shows the same message as now, log included, then removes the process, the log, the stall log
  and the schema.
- Starting the suite removes what killed runs left: `renar-itest-*` entries in Temp older than a day and not in use.
- A removal that fails is logged, and never fails a test.
- Only names starting `renar-itest-` are touched.

### Out of scope
- The backend's own suite (backend item 55).

### Implementation
1. `tests/integration/conftest.py`: make one context manager `_server(...)` that starts a process, yields, and in
   `finally` stops it, closes and deletes its log. `_start_backend`, `_start_web` and their stop functions use it, so
   the failing paths and the normal one are the same code. Keep the drop-schema call before the stop.
2. Same file: `_remove_old_leftovers()`, called once from a session fixture, `shutil.rmtree` or `unlink` by age.
3. `ruff format` and `ruff check` by hand, `metadata -m` on the file.

### Tests
- `tests/test_integration_servers.py` (new, no browser): a process that exits at once and one that never answers
  (short timeout) leave no process and no file; a failed prewarm wait does the same; old leftovers go, while new
  ones, ones in use and other names stay.

### Docs
- None. Changelog: none (tests only).

### Done when
- [ ] Temp has the same `renar-itest-*` entries before and after a run that fails to start and one that passes.
- [ ] The whole suite passes.

## 48. Measure and bound the web server's memory per visitor

**Why:** in the rendered run of 2026-11-23 that hung for seven hours, the web server process was seen at 2.7 GB.
Nothing shows whether that was the hang or what each visitor normally leaves behind. Each session keeps its own
`ApiClient` with an unlimited `_result_cache`, and nothing is closed when the tab goes (B23).
**Goal:** how much memory one visitor takes and gives back is known, written down and held by a test.

### Behaviour
- After a warm-up of 10 sessions, 100 more sessions opened and closed grow the process by less than 50 MB in all.
- If it grows more, what keeps growing is found and fixed here, unless it is B23's clients and threads: then B23 is
  promoted and this item waits for it.

### Out of scope
- Memory of the Android and Windows apps.

### Implementation
1. New `tests/integration/test_web_memory.py`: against its own web server, 10 warm-up sessions then 100 in a row,
   each signing in, opening Home, Library and a title, and closing its page. Read the process's private bytes with
   `psutil` (add it to the dev group) after the warm-up and at the end. Mark it so it runs with the slow group.
2. If over the limit, run the server under `tracemalloc`, compare snapshots, and fix the top growing entry. Repeat.
3. Give `ApiClient._result_cache` a limit (least recently used, 200 entries) whatever the result, since nothing
   bounds it today.
4. `ruff format` and `ruff check` by hand, `metadata -c` on the new file, `metadata -m` on the rest.

### Tests
- The test above.
- `tests/test_api_client.py`: the 201st entry drops the least recently used one; reading an entry keeps it.

### Docs
- `docs/design-decisions.md`: the measured numbers with their date. Changelog (Fixed), only if something grew: "Web:
  the server no longer keeps memory of visitors who left".

### Done when
- [ ] The memory test passes twice in a row.
- [ ] The numbers are in `docs/design-decisions.md`.

## 49. Give the welcome tour a light look

**Why:** every screen must have a light and a dark look, and since 0.25.2 the signed-out screens follow the device.
The tour shown right after the first sign-in doesn't: `views/auth/welcome_view.py` uses Gruvbox dark colours
(`_GB_*`) whatever the device or the account's theme. On a light phone, sign-up is cream, the tour is dark grey.
**Goal:** the tour has a light and a dark look, and changes when the device does.

### Behaviour
- No theme chosen: light on a light device, dark on a dark one, as the signed-out screens do (`match_signed_out_theme`).
- A theme chosen on this device or for the account: the tour uses its light or dark look to match that theme.
- The device switches while the tour is open: colours change in place, on the same page of the tour.
- Text has a contrast of at least 4.5 to 1 on its ground, icons and dots 3 to 1, in both.
- The theme the app has after the tour doesn't change because of this item.

### Out of scope
- The Next button while disabled (B46): keep its colours coming from one place so that item stays small.
- The tour's text.

### Implementation
1. `src/renar_frontend/views/auth/welcome_view.py`: replace the `_GB_*` constants with a `_TourColors` dataclass and
   two instances, made from `GRUVBOX` and from the Gruvbox light palette in `branding/themes.py`.
2. Same file: `_tour_colors(page)` picks one, and a `recolor()` on the view sets every control's colours. Call it on
   build and from the page's brightness handler (grep `platform_brightness_change`; its event is plain data, read it
   as `ft.Brightness(e.data)`).
3. The logo: the mark and frames for the look shown (`branding.drawing_logo`; see item 41).
4. Reword the comment at the top of the file's constants, which explains why it was always dark.
5. `ruff format` and `ruff check` by hand, `metadata -m` on each edited file.

### Tests
- `tests/test_welcome_view.py`: the look picked for each device and theme; `recolor()` keeps the page of the tour;
  contrast of every pair in both looks.
- `tests/integration/test_e2e_signed_out_themes.py`: the tour in light, dark and after a switch, with screenshots.

### Docs
- `docs/design-decisions.md` "Signed-out screens follow the OS light/dark…": its last sentence says the tour stays
  dark. Changelog (Added): "The welcome tour has a light look".

### Done when
- [ ] Screenshots of every page of the tour, light and dark, web and Android.
- [ ] The whole suite passes.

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

**[Blocking for 1.0]** · Area: Watch history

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
- [ ] The app works against a server without item 59.
- [ ] The whole suite passes, and the integration and rendered groups.

## 52. Show and edit when something was watched

**[Blocking for 1.0]** · Area: Watch history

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
- [ ] On Android and web, a film dated to 2015 shows there in the diary.
- [ ] Screenshots in light and dark.
- [ ] The whole suite passes, and the integration and rendered groups.

## 53. Choose where something was watched

**[Blocking for 1.0]** · Area: Watch history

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
- [ ] On Android and web, the place set on one episode appears on the next one marked, and can be cleared.
- [ ] Screenshots in light and dark.
- [ ] The whole suite passes, and the integration and rendered groups.
