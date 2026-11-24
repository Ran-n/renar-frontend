[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/11/09 11:43:55.422000 )
[//]: # (+ Revised: 	2026/11/24 10:57:01.158482 )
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
| **5** | **50** |

Next item number: 43

## Index

- [25. Finish the Play Console setup and start the closed test](#25-finish-the-play-console-setup-and-start-the-closed-test)
- [32. Verify in-app updates end to end on a real phone](#32-verify-in-app-updates-end-to-end-on-a-real-phone)
- [39. Complete Profile's About section: build, author, Breren, licenses and links](#39-complete-profiles-about-section-build-author-breren-licenses-and-links)
- [41. Show the sign-in logo and background of the new look after a light/dark switch](#41-show-the-sign-in-logo-and-background-of-the-new-look-after-a-lightdark-switch)
- [42. Fail a build that carries the build machine's user name](#42-fail-a-build-that-carries-the-build-machines-user-name)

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
