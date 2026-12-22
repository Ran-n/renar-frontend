<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/09 11:43:55.422000
+ Revised: 	2026/12/22 11:46:45.340471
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
| **21** | **60** |

Next item number: 91

## Index

- [25. Finish the Play Console setup and start the closed test](#25-finish-the-play-console-setup-and-start-the-closed-test)
- [32. Verify in-app updates end to end on a real phone](#32-verify-in-app-updates-end-to-end-on-a-real-phone)
- [42. Fail a build that carries the build machine's user name](#42-fail-a-build-that-carries-the-build-machines-user-name)
- [43. Raise the Android build number with every release](#43-raise-the-android-build-number-with-every-release)
- [44. Confirm sign-up on a real phone](#44-confirm-sign-up-on-a-real-phone)
- [50. Decide what to do with the old releases that carry the Windows user name](#50-decide-what-to-do-with-the-old-releases-that-carry-the-windows-user-name)
- [54. Check a release signature before installing an APK update](#54-check-a-release-signature-before-installing-an-apk-update)
- [60. Paint signed-in screens with their theme's background, as the boot screen does](#60-paint-signed-in-screens-with-their-themes-background-as-the-boot-screen-does)
- [67. Scan a book's barcode to add the exact edition](#67-scan-a-books-barcode-to-add-the-exact-edition)
- [68. Authenticator code at login, and anyone can turn one on](#68-authenticator-code-at-login-and-anyone-can-turn-one-on)
- [74. Prove the desktop replacement in a real Windows build](#74-prove-the-desktop-replacement-in-a-real-windows-build)
- [75. Publish the desktop portable zips with their checksums and signatures](#75-publish-the-desktop-portable-zips-with-their-checksums-and-signatures)
- [79. Run the desktop updater's helper on Linux and macOS](#79-run-the-desktop-updaters-helper-on-linux-and-macos)
- [81. Decide whether the desktop app gets the hidden mode](#81-decide-whether-the-desktop-app-gets-the-hidden-mode)
- [82. Run the elevated update helper from a folder only administrators can write](#82-run-the-elevated-update-helper-from-a-folder-only-administrators-can-write)
- [83. Put ruff in the dev group and raise the local plugins' Flet floor, in one relock](#83-put-ruff-in-the-dev-group-and-raise-the-local-plugins-flet-floor-in-one-relock)
- [84. Decide whether the theme follows the account to other devices](#84-decide-whether-the-theme-follows-the-account-to-other-devices)
- [86. Move a copy left at `<name>.old-<time>` back to its own folder](#86-move-a-copy-left-at-nameold-time-back-to-its-own-folder)
- [87. Show genre names in the reader's language](#87-show-genre-names-in-the-readers-language)
- [88. Get the APK update past Google Play Protect](#88-get-the-apk-update-past-google-play-protect)
- [89. Switch the launcher icon when the theme changes while Renar is running](#89-switch-the-launcher-icon-when-the-theme-changes-while-renar-is-running)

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

**Tried on 2026-12-22 (Redmi Note 8 Pro, Android 11, arm64):** 0.28.0 (adb) showed "Renar 0.29.0 is available", Update downloaded and checked the APK, and Android's "Install unknown apps" screen opened. Granting it restarted Renar (Android does that), so Update had to be pressed a second time; then Android's update dialog opened, and Play Protect blocked the install as "Harmful app" (item 88). After "Install anyway" (fingerprint) Android's installer put 0.29.0 on (`installerPackageName=com.google.android.packageinstaller`, 10:13) and MIUI's scan said "Passed security tests". Cold starts of 0.29.0 in OS dark and OS light: splash and sign-in in the right look, no other colour. Left: the three non-phone lines below, and the Play Protect block (item 88).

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
- [x] Phone goes N → N+1 from Profile; screenshots of available, downloading,
      permission prompt and updated states, light and dark. (2026-12-22, Redmi Note 8 Pro: 0.28.0 → 0.29.0;
      screenshots looked at and not kept, they show the owner's phone.)
- [ ] `aab` manifest has no `REQUEST_INSTALL_PACKAGES`.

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
Flutter's per-ABI offset). Left: on the `generic_phone_api34` emulator, `adb install -r` of the next release's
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

**Done on 2026-12-22 (Redmi Note 8 Pro, Android 11, 0.29.0, prod):** two accounts created on Wi-Fi, one in OS dark
and one in OS light. Cloudflare's check showed its checkbox; one tap gave "Success! Verified — you're human" within
6 s. The code e-mail arrived about 3 s after Register; entering it reached the welcome tour. Both test accounts were
then removed with `user-delete` on prod. Found on the way: SwiftKey puts a space after a full stop in the e-mail
field ("ana. lopez@…"); the backend's `EmailStr` refuses such an address, so the user would get an error (fixed after 0.29.0).
Left: mobile data, not tried because the phone had no mobile signal.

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
- [x] An account was created on a real phone on 0.25.2 or later, code included.
- [ ] The human check finished on Wi-Fi (done 2026-12-22) and on mobile data.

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

## 60. Paint signed-in screens with their theme's background, as the boot screen does

- [ ] (a) Still open: a start can show a frame or a blank page of the signed-out look. Fixed 2026-12-13: a boot screen
  built a second time paints the look already read in this process (`lastReadBootLook`), and a guess no longer
  repaints the window. Verified on the fixed build: 40 cold starts (default, Gruvbox hard, Midnight, custom light;
  OS dark and light; 5 each), every encoded frame of the page margins off the theme's background: none. Phase 2
  (2026-12-13): the boot screen paints nothing of its own until a saved look is read (transparent, no OS guess); the
  40 starts were re-run on that build, clean, with a clean-install first-launch start also clean. Not closed: the
  light-to-light status-bar switch (Gruvbox light to a light custom theme) was not captured cleanly, the owner's
  OS-dark Midnight case (about 1 s of Gruvbox soft's `#272727` in 1 of 3 starts, on an earlier build) was not
  reproduced (15 pre-fix starts, 10 fixed-build starts) and is undiagnosed. Next: capture the live switch with the app
  in front, and find what painted the Midnight frame.
- [ ] Owner, on a real Android 12 (API 31-32) device (the shared test phone is API 34 only): the fixed splash is
  `#fbf1c7` in OS light and `#282828` in OS dark, and the first screen after it paints the saved theme's background,
  with no other colour in between (a screen recording from the launch to Home).

## 67. Scan a book's barcode to add the exact edition

**Why:** the fastest way to know a reader's exact edition is the ISBN printed as the barcode on the back of every
book (owner's request, 2026-12-06). Backend item 76 resolves an ISBN to the book and its edition
(`GET /catalog/isbn/{isbn}`). Flet has no barcode scanner control, so the camera needs a Flutter plugin, built like the
existing `flutter_packages/flet_apk_installer/` (Python control in `src/flet_apk_installer/`, Dart in
`src/flutter/flet_apk_installer/`, registered in `pyproject.toml` under `[tool.flet.flutter.pubspec.dependencies]`
and `[tool.uv.sources]`). **Needs backend item 76 in prod** (release gate). After item 66.

**Goal:** in Explore's Books tab a barcode button opens the camera. Pointing it at a book's barcode opens that book
with the user's exact edition selected, ready to add. On desktop and web the same button lets the user type the
ISBN. The edition picker (item 66) also gets "Scan barcode" to set the edition of a book already in the library.

### Behaviour
- Android (and iOS when it ships): the camera view fills the screen with a guide frame and a close button; the
  first EAN-13 code starting with 978 or 979 (the ISBN "Bookland" prefixes) is taken, the phone vibrates once, and
  the camera closes. Other barcodes are ignored, with a hint "That's not a book barcode" after 3 seconds of non-ISBN
  codes.
- Camera permission asked on first use, with the reason "to read the ISBN barcode on a book". If refused: a line
  explaining it plus the ISBN text field, never a dead button.
- Desktop and web: the button opens an inline ISBN field (digits and hyphens, ISBN-10 or -13, checksum checked
  before sending).
- Found → the book page opens with that edition shown and "Scanned" in place of "Guessed"; adding uses it
  (`edition_source = "isbn"`). Already in the library → the page opens on the user's entry and offers "Use this
  edition" when it differs.
- 404 → "No book with that ISBN" plus a "Search by title" action that puts the user in Books search. 422 → the
  field's error text. Network/502 → the usual error SnackBar.
- The camera is released the moment scanning ends (close, success, error, app paused) and never kept running in
  the background.

### Out of scope
- Scanning several books in a row into the library (a backlog idea if wanted).

### Implementation
1. New `flutter_packages/flet_barcode_scanner/` mirroring `flet_apk_installer`: Dart side wraps the `mobile_scanner`
   package (check its current version and licence on pub.dev first and record both; add it to the third-party
   licences list), limited to EAN-13; Python side a `BarcodeScanner` service with `scan() -> str | None` and a
   `PermissionDenied` error. Android `CAMERA` permission in the plugin's manifest (see the project note on manifest
   fixes wiped by `flutter` builds: put it in the plugin, not the app's generated manifest).
2. `pyproject.toml`: register the package like `flet-apk-installer`.
3. New `views/home/isbn_entry.py`: the button, the camera/field switch by platform, ISBN checksum (shared with the
   backend's rule but implemented locally to reject typos without a request).
4. `views/home/explore_books.py` (item 62): the button in the Books search bar; `views/title/edition_picker.py`:
   "Scan barcode".
5. `api_client.py`: `book_by_isbn(isbn)`; update the public-methods snapshot.
6. `i18n/translations.py`: "Scan barcode", "Type the ISBN", "That's not a book barcode", "No book with that ISBN",
   "Search by title", "Scanned", "Use this edition", the permission reason and refusal text, in `EN`, `GL`, `PT`,
   `ES`; update the locale snapshot.
7. Third-party licences view and `license_flutter.py`: the new Flutter dependency.
8. Lint, format and file headers as in item 62; `dart format` and `flutter analyze` on the plugin.

### Tests
- `tests/test_isbn_entry.py`: checksum accepts valid 10/13 with hyphens, rejects typos without a request; 978/979
  filter; found / 404 / 502 paths; permission refused falls back to the field; the scanner is closed on every exit
  path (mock asserts `stop` called).
- Plugin: a Dart unit test for the EAN-13 filter.
- Real phone (adb, per `reference_flet_cross_target_testing`): scan a real book, check the edition and pages;
  refuse the permission and check the fallback.
- Rendered UI (Playwright, web): the ISBN field flow, light and dark, reviewed baselines.
- Locale completeness test passes.

### Docs
- `README.md`: scanning books. Developer docs: the new plugin package and how it's built.
- Changelog: "Added: scan a book's barcode (or type its ISBN) to add your exact edition."

### Done when
- [ ] On a real Android phone, scanning a book opens it with the right edition and page count, and the camera light
      goes off right after. (Emulator 2026-12-13 ticked the rest: the camera permission prompt appears, a refusal shows
      "Allow the camera to read the ISBN barcode on a book" with the ISBN field, and allowing opens the camera view with
      its close button. Emulator 2026-12-20, on the redrawn camera screen: a barcode on its virtual wall opened the right
      book and Android logged its vibration; a pen's barcode was refused in words; a refused camera said why; closing
      without scanning left Explore clean; "Type the ISBN" opened the field; both themes looked right. A printed book
      and the light button still need the phone.)
- [ ] Typing the ISBN works on desktop and web.
- [ ] All four locales are complete; the full suite, the plugin test and the rendered tests pass.

## 68. Authenticator code at login, and anyone can turn one on

**[Pending manual review]** · Area: Auth / Profile

**Left (2026-12-13):** code, unit tests and the web rendered tests
(`tests/integration/test_e2e_authenticator.py`, light and dark, with the baselines `login_code_*` and `security_{off,on}_*`)
are done and pass against renar-backend's item 77. The emulator flows are done (2026-12-13). What is left is the first
"Done when" line on a real phone (an admin's sign-in asks for the code; the panel's code works there) and the locale
and suite lines.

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
- [ ] Signing in as an admin on a real phone asks for the code, and the panel's code works there. (Emulator 2026-12-13
      ticked: an admin without an authenticator gets the set-up screen with the key, the code turns it on, ten recovery
      codes show once, then the app opens; with it on, a wrong code is refused and the correct one signs in. Profile →
      Security ticked 2026-12-13 for a user account: turn on, ten recovery codes once, new codes after a current
      code, turn off after a current code.)
- [ ] All locales are complete; the full suite and the rendered tests pass.

## 74. Prove the desktop replacement in a real Windows build

**Why:** the desktop updater replaces its folder by starting a copy of its own exe as
`<exe> --replace-installed <install-dir> <download> <blake3>` (`update/helper.py`). Three things are not yet seen in a
real Flet desktop run: that the runner passes its argv to Python (`main.py` reads it in its `__main__` block), that
`sys.executable` is the runner exe (the exe name and the install folder come from it), and that no window shows before
the helper has decided its exit code. The all-users path (elevation through `ShellExecuteW` with `runas`) is also unrun.

**Goal:** on a real Windows PC, a portable copy and an all-users copy each update from the banner, and the helper
shows no window.

### Behaviour
- A portable copy in a user folder: "Update and restart" closes Renar, its folder is replaced, Renar starts again, and
  Settings › Updates shows the new version.
- An all-users copy under `C:\Program Files`: one UAC prompt, then the same result. Refusing the prompt shows "No
  permission to update Renar, so it wasn't changed." and the old copy starts again.
- The helper opens no window. If Flet opens one before the helper exits, the runner must exit earlier (a patch to its
  `main.dart` in `launcher.py`'s existing patching code).

### Out of scope
- the Windows installer and its registry record (B52).

### Implementation
1. Build a Windows copy (`uv run build windows`) and a second copy with the version bumped, in a throwaway checkout;
   publish both zips only to a local folder.
2. Run the helper from a shell (`--replace-installed`) and record, from `%TEMP%\renar-update-helper.log`, the argv,
   `sys.executable`, the exit code, and whether a window appeared.
3. If a window appeared, make the runner exit first (`launcher.py`), then repeat step 2.
4. Repeat for an all-users copy through the UAC prompt on a second account with administrator rights.
5. Write the observed results into the desktop updater decision in `docs/design-decisions.md`.

### Tests
- `tests/test_desktop_update_helper.py` keeps its unit coverage. Add `tests/integration/test_update_helper.py`: it runs the helper on a fake zip against a temporary folder (no window) and checks exit 0 and the swapped folder.

### Docs
- `docs/design-decisions.md` (the helper bullet, with the observed results); `README.md` (a note about the UAC prompt for all-users copies).

### Done when
- [ ] A portable Windows copy updates from the banner and shows the new version in Settings › Updates.
- [ ] An all-users copy updates through one UAC prompt, and refusing it leaves the old copy running.
- [x] The helper opens no window, as observed and written down. Evidence: `docs/design-decisions.md` (the desktop
      updater's real-build section): on Windows builds 0.27.5 and 0.27.6 the helper (`python.exe` shipped beside the
      app) ran with 0 visible top-level windows in every run (exit 0, 1 and 2).
- [ ] The integration test passes; ruff, the limits test and the full unit suite pass.

Built so far (2026-12-10): the runner route failed on a real build (the Flet host sends any argument into developer
mode, and the runner's window opens first). The helper now runs in the build's own Python (`python.exe` shipped by
`helper_interpreter.py`), with the runner's name passed explicitly. Proved on real builds (see the design doc):
argv reaches Python, the helper copy runs from the temp folder, a successful swap to 0.27.6 with the old copy kept
aside and a restart, a failed swap restoring the old copy and writing `last-install.json`, and no window. Left: the
banner click (`FORGES` are fixed HTTPS addresses; a test seam for them would be a redirect path in release builds),
the all-users UAC prompt (owner), and the last Done-when line (the limits test fails only on the item 77 files in
`tests/rendered`).

## 75. Publish the desktop portable zips with their checksums and signatures

**Why:** the desktop updater downloads `renar-<version>-<target>-portable.zip` with its `.b3` and `.minisig` from GitHub
and GitLab. No build writes them yet: `launcher.py` publishes only APKs, and the Windows installer is B52. Until a
release has them, every desktop copy shows "has no build for this system yet". The zip must hold the install folder's
files at its root, because the helper unpacks it beside the installed folder.

**Goal:** `uv run build windows|linux|macos` writes `build/dist/renar-<version>-<target>-portable.zip`, its `.b3` and a
`.minisig` signed with the release key, and `--publish` uploads them with the other release files to GitHub and GitLab.

### Behaviour
- The zip's entries are the Flet build output folder's files at the root, with no top folder; it contains the runner
  exe named after the app.
- The `.b3` is `<blake3>  <file name>`; the `.minisig` is the output of `renar-sign sign` for that file.
- A build without the signing key stops before the build, as APK publishing does (`signing_key_problem`).
- Each target builds its own zip; a failed target stops the release.

### Out of scope
- the Windows installer and its `.minisig` (B52); CI (B27).

### Implementation
1. In `launcher.py`, after the flet build, add `_portable_zip(target)` that zips the build folder with `zipfile`
   (deflated) into `build/dist/`.
2. Write the `.b3` with `release_sign.file_hashes` (BLAKE3 of the zip).
3. Write the `.minisig` with `release_sign.signature_text` (the function already refuses a name that doesn't start
   with `renar-<version>-`).
4. Add `_publish_desktop` beside `_publish_apks`: upload the three files per target to the GitHub and GitLab releases
   with the existing credentials path.

### Tests
- `tests/test_launcher_release_build.py`: the zip holds the folder's files at its root; the `.b3` matches the zip; the `.minisig` verifies with `release_sign.verify_asset`; a missing key stops before the build. `tests/test_desktop_update_check.py` gets one case that checks a zip written by this step.

### Docs
- `README.md` "Release signing" (the portable zip check is already written; add the file list); `docs/design-decisions.md`; `CHANGELOG.md`.

### Done when
- [ ] A dry run writes the three files per target, and `renar-sign verify` passes for each.
- [ ] `--publish` uploads them to both forges, and nothing is uploaded without it.
- [ ] Ruff, the limits test and the full unit suite pass.

## 79. Run the desktop updater's helper on Linux and macOS

**[Blocking for 1.0]** · Area: Desktop updater

**Why:** the helper that swaps the installed folder runs in a Python interpreter shipped beside the app
(`helper_interpreter.py`), because the Flet runner can't run it. Only Windows builds ship one (`python.exe`,
`launcher._name_outputs`), and `update/helper.py: start_replacement` always starts `<copy>/app/python.exe`. On Linux and
macOS that file doesn't exist, so "Update and restart" ends in `START_FAILED` and the next start's banner says the update
wasn't installed. macOS adds two more gaps: the folder to swap is the `.app` bundle (`update/runtime.py: install_dir_of`
already returns it, found in the 2026-12-13 sweep), but `run_from_argv` takes the runner's exe as a bare file name while a
bundle's exe is at `Contents/MacOS/<name>`, and no one has decided what a macOS portable zip holds at its root. Today
nothing shows the gap because no release carries Linux or macOS zips (item 75); this item must land before 75 publishes
them.

**Goal:** on Linux and macOS, "Update and restart" replaces the installed copy and starts the new one, as on Windows.

### Behaviour
- Linux: the helper runs in an interpreter the build ships for it; the folder is replaced and the app restarts.
- macOS: the whole `<Name>.app` bundle is replaced and reopened; the bundle's signature and quarantine flag are handled
  as Apple documents for a replaced app (check the current Apple docs before choosing).
- A copy that can't run the helper (no interpreter shipped) is not offered "Update and restart": it gets the releases
  page link instead, so no one sees a failure they can't fix.

### Out of scope
- Publishing the zips (item 75); installers (B52).

### Implementation
1. `helper_interpreter.py` / `launcher._name_outputs`: ship the build's Python interpreter for `linux` and `macos` too
   (find where Flet's Linux and macOS builds keep the runtime; record the paths in the design doc), with the name
   per platform (`python3` on Linux and macOS).
2. `update/helper.py: start_replacement`: pick the interpreter path per platform; pass the runner exe's path relative to
   the install folder (`Contents/MacOS/<name>` on macOS) and let `run_from_argv` accept that relative path (still refusing
   `..` and absolute paths).
3. Decide the macOS zip layout (the bundle at the zip's root, `Renar.app/...`) and write it into item 75's Behaviour.
4. `update/check.py` or the view: when the helper's interpreter is missing, offer the releases page instead of the
   install button.

### Tests
- `tests/test_desktop_update_helper.py`: the interpreter path per platform; a relative exe path inside the folder is
  accepted, `..` and absolute ones refused.
- `tests/test_desktop_update_failure_views.py`: a copy without an interpreter gets the releases link, not the button.

### Docs
- `docs/design-decisions.md` (desktop updater: helper per platform, macOS layout); `README.md` Updates line.
  Changelog: "Linux and macOS copies install their updates from inside the app."

### Done when
- [ ] A Linux build and a macOS build each update from the banner and restart on the new version (owner, on those
      systems).
- [ ] A copy without the interpreter shows the releases link.
- [ ] Ruff, the limits test and the full unit suite pass.

## 81. Decide whether the desktop app gets the hidden mode

**[Blocking for 1.0]** · Area: Desktop

**Why:** the owner's app-wide standard (global memory `feedback_hidden_mode.md`) gives every desktop app that works in
the background a tray icon, a hide button, close to tray, start at logon, `--minimized` and a single instance. Renar's
Windows, Linux and macOS copies now do background work while open (the updater checks every 24 hours and downloads,
`update/schedule.py`), but have none of it, and no document says the standard doesn't apply. The 2026-12-13 sweep could
not decide this for the owner: a media tracker that only checks for updates may not need a tray.

**Goal:** either the desktop app has the hidden mode as the standard describes, or `docs/design-decisions.md` records
why Renar is an exception, approved by the owner.

### Behaviour
- If adopted: everything in `feedback_hidden_mode.md` (tray menu "Open Renar", "Check for updates", "Quit"; hide button
  in the header; Settings › System switches for close-to-tray and start at logon; `--minimized`; one instance), in every
  locale, light and dark.
- If not: a design-decisions entry naming the standard, the reason, and the owner's approval date.

### Out of scope
- Android and web (no tray).

### Implementation
1. Ask the owner (AskUserQuestion): adopt the hidden mode, or record the exception.
2. Adopt: follow the standard's spec and its test list; the tray and single-instance pieces go in `src/renar_frontend/
   platform_*` modules per the source-tree rules. Exception: write the decision entry.

### Tests
- Adopt: the standard's own test list (tray menu items, hide, close-to-tray on and off, start-at-logon entry written and
  removed, `--minimized`, a second start focusing the first).

### Docs
- `docs/design-decisions.md`; `README.md` features if adopted. Changelog if adopted: "Windows, Linux and macOS: Renar can
  keep running in the tray and start at logon."

### Done when
- [ ] The owner's choice is recorded, and the code or the decision entry matches it.

## 82. Run the elevated update helper from a folder only administrators can write

**[Blocking for 1.0]** · Area: Desktop updater

**Why:** `update/helper.py` (`_copy_of_install`, `start_replacement`) copies the installed folder into the user's `%TEMP%`
and starts the copy's `python.exe` elevated through UAC (`update/elevation.py`, `start_elevated`). Only the release zip is
checked against its BLAKE3 (`install.replace_installed`), never the helper copy. Code running as the same user can swap
the copy between the copy and the consent, and the elevated run then executes its code with administrator rights.

**Goal:** the elevated step runs only code from a folder the user cannot write, and checks that code there first.

### Behaviour
- An update that needs administrator rights (`needs_elevation`) starts its helper only from a folder that only
  administrators can write.
- The helper's files are compared with the installed folder's hashes before the run; a difference refuses the update,
  and the banner says why.
- An update that needs no elevation keeps its current per-user path.

### Out of scope
- The release zip's BLAKE3 check (done already), the all-users registry record, the Linux and macOS helpers (TODO 79).

### Implementation
Two options; put the choice to the owner (AskUserQuestion):
1. **Stage under `%ProgramData%\Breren\Renar\update-helper`.** The elevated step creates that folder itself with an
   admin-only ACL (inheritance removed; Administrators and SYSTEM only), copies the helper there, re-verifies each file's
   BLAKE3 against the install folder, and only then runs it. The unelevated side only asks.
2. **Run from the install folder's own `python.exe`.** The elevated process copies the helper's code and runs it from
   the install folder's interpreter. The install folder is admin-only whenever `needs_elevation` is true, so nothing is
   written where the user can write.

**How to choose:** option 2 is the smaller change, but it trusts the install folder's ACL at run time, so it is safe only
with a check that refuses elevation when the install folder is not admin-only. Option 1 holds whatever the ACL is, at the
cost of an admin-only folder under ProgramData and its cleanup. No answer: option 1.

### Tests
- A copy changed between the copy and the consent (a fake `ShellExecuteW` swaps a file first) is refused and never runs.
- The copy is checked against the install folder; a mismatch refuses with the reason, and nothing runs.
- The ProgramData folder's ACL is admin-only (Windows only; skipped elsewhere).
- The per-user update path keeps its current tests.

### Docs
- `docs/design-decisions.md`: the option chosen, and why.

### Done when
- [ ] The elevated step runs only code from the admin-only place, shown by the tests above on Windows.
- [ ] Ruff, the limits test and the full unit suite pass.

## 83. Put ruff in the dev group and raise the local plugins' Flet floor, in one relock

Area: Tooling

**Why:** two dependency facts are out of step with the code, and both need `uv lock`, which fetches from the network.
- `ruff` is not in `[dependency-groups] dev` of `pyproject.toml` (lines 63-69) nor in `uv.lock`. `uv run ruff check`
  only works because a ruff is on the developer's PATH (here `Python311\Scripts\ruff.exe`), so each machine may run a
  different ruff version, and a fresh clone has none. `docs/design-decisions.md` (~3804) says so today.
- The three local plugins declare `dependencies = ["flet>=0.85"]`
  (`flutter_packages/flet_apk_installer/pyproject.toml:16`, `flet_barcode_scanner/pyproject.toml:15`,
  `flet_splash_theme/pyproject.toml:16`), while the app pins `flet==1.1.2`; `uv.lock` records the `>=0.85` floors
  (lines ~614, ~625, ~694). The floor claims support for Flet versions nobody tests.

**Goal:** `uv run ruff` runs the version the lock names on every machine, and each plugin asks for the Flet the app uses.

### Behaviour
- A fresh clone, `uv sync`, then `uv run ruff --version` prints the locked version.
- `uv lock --check` passes after the change.

### Out of scope
- Upgrading Flet itself; other dependency bumps.

### Implementation
1. `pyproject.toml`, `[dependency-groups] dev`: add `"ruff==<the version on PATH today, from ruff --version>"`, so the
   formatting of the tree does not change.
2. The three plugin `pyproject.toml` files: `dependencies = ["flet>=1.1.2"]`.
3. `uv lock` (network: dev tooling, allowed directly), then `uv sync`.
4. `uv run ruff format --check .` and `uv run ruff check .`: no change in output.
5. `docs/design-decisions.md` (~3804): say ruff comes from the dev group.

### Tests
- `uv lock --check` passes; the full unit suite passes; `uv run ruff format --check .` reports no change.

### Docs
- `docs/design-decisions.md` as in step 5; CONTRIBUTING if it lists dev tools.
- Changelog: "Changed: ruff is part of the dev tools, so every machine formats with the same version."

### Done when
- [ ] `uv run ruff --version` shows the locked version in a fresh clone.
- [ ] `uv lock --check`, ruff and the full unit suite pass.

## 84. Decide whether the theme follows the account to other devices

Area: Themes

**Why:** the server keeps each account's theme (`theme` in renar-backend's `models.py` ~306, answered by `/auth/me`),
and the theme picker saves every pick there (`views/profile/profile_view.py` ~381, `update_profile(theme=...)`). But the
app never applies the account's theme: each device starts with its own saved `renar.theme` (`branding/themes.py`,
`THEME_KEY`), as `docs/design-decisions.md` ("The theme is not taken from the account", ~1588) records. A theme picked
on the phone therefore never reaches the desktop, unlike the language, the title names and Home's styles, which do follow
the account (`main.py` `_apply_account_settings`, `_RENDERING_FIELDS`).

**Goal:** the owner decides, and the app then does one thing consistently.

### Behaviour
- Option A (follow the account): at sign-in and at each `/auth/me` answer whose `theme` differs from the device's, the
  device applies the account's theme (falling back to the free theme when the account's is premium and premium has
  lapsed, as the server already does), and saves it as `renar.theme` so the next cold start paints it at once.
- Option B (stay per device): the picker stops sending `theme` to the server, and the design note stays as it is.

### Out of scope
- Custom themes, which live only on the device (`docs/design-decisions.md` ~2432).

### Implementation
Put the choice to the owner (AskUserQuestion). How to choose: A matches every other account setting and what a user
expects after picking a theme on one device; B keeps a phone and a desktop free to differ. No answer: A.
For A:
1. `main.py` `_apply_account_settings`: when `user["theme"]` names a built-in theme other than the device's, call
   `branding.themes.apply_theme(page, name)` (it already saves `renar.theme` and repaints).
2. The same comparison in the online refresh path that uses `_RENDERING_FIELDS`, so a change made on another device
   applies on the next answer.
3. A custom theme chosen on this device is kept: only a built-in name from the server replaces a built-in choice.
For B: drop `theme=` from the picker's `update_profile` call and its tests.

### Tests
- A: an `/auth/me` answer with another built-in theme repaints and saves it; the same theme does nothing; a custom
  theme on the device is kept; an unknown name is ignored with a warning.
- B: picking a theme sends no profile update.

### Docs
- `docs/design-decisions.md` (~1588): the decision and why.
- Changelog: A "Your theme follows your account to your other devices"; B nothing user-visible.

### Done when
- [ ] The option is chosen and implemented with its tests; ruff, the limits test and the full unit suite pass.

## 86. Move a copy left at `<name>.old-<time>` back to its own folder

Area: Desktop updater

**Why:** when a desktop update's second rename fails and the old folder cannot be moved back either (each retried for
60 s, `update/install.py` `swap` / `_move_back`), the install folder `<name>` is gone and the intact old copy stays at
`<name>.old-<time>`, unmarked. The helper then starts that copy (`update/helper.py` `_launch_target`), so the app keeps
working. But nothing ever moves it back: the next update uses `sys.executable`'s folder (`update/runtime.py`
`install_dir_of`), so it lands under the `.old-` name, and every Start-menu or desktop shortcut to `<name>` stays broken.

**Goal:** after such a failure the app ends up back in `<name>` without the user doing anything, or tells the user what
to do.

### Behaviour
- At start, an app running from an unmarked `<name>.old-<digits>` folder whose `<name>` sibling is missing renames its
  own folder back to `<name>` when it can (not possible while it runs from it on Windows, so: through the same helper
  copy the updater uses, then restart from `<name>`), and logs both paths.
- If that fails, a banner says the app is running from a temporary folder and names it, with the Releases link.

### Out of scope
- The swap itself (already retried), Linux and macOS (TODO 79).

### Implementation
Put the choice to the owner (AskUserQuestion): (A) move back automatically through the helper at the next start, or
(B) only show the banner. How to choose: A fixes shortcuts with no user step but adds a second elevated path for
all-users installs; B is small and honest. No answer: A for per-user installs, B when `needs_elevation`.
1. `update/runtime.py` `init_desktop`: detect the state (own folder matches `re.fullmatch(name + r"\.old-\d+")`,
   unmarked, `<name>` missing).
2. A: start `update/helper.py` with a "move back" job (rename `<aside>` to `<name>` once the app has exited, then start
   `<name>/<exe>`). B: a banner line in `views/update_desktop_banner.py` with a new key in all four locales.

### Tests
- Detection: the state is found only for an unmarked, digit-stamped aside with no `<name>` sibling.
- A: the helper moves the folder back and restarts from `<name>`; a failed move leaves it and logs ERROR.
- B: the banner shows the folder and the Releases link, in all four locales.

### Docs
- `docs/design-decisions.md`, desktop updater section: the recovery and why.
- Changelog: "Fixed: after an update that could not finish, Renar moves itself back to its own folder."

### Done when
- [ ] The chosen option works in the tests above; ruff, the limits test and the full unit suite pass.

## 87. Show genre names in the reader's language

Area: i18n, with the backend

**Why:** genre names come from the server exactly as TMDB and Open Library wrote them, in English: the backend stores
TMDB's `genres[].name` as fetched in English (`renar-backend/src/renar_backend/tmdb/tmdb_store.py` `resolve_genres`,
the TMDB cache is fixed to `language="en"` in `tmdb/tmdb_episodes.py`) and a book's first Open Library subjects
(`openlibrary/mapping.py` `genres`). The app shows them raw: the Genres row on Stats
(`views/stats/stats_view.py`, `top_genres[0]["genre"]`), every pill on Stats > Genres (`views/stats/stats_genres_view.py`,
`tag_pill(f"{g['genre']} · {g['count']}")`), the genre chips on a film or show page (`views/title/title_view.py`,
`ft.Text(g, size=12)`) and a book's subject pills (`views/title/book_section.py`, `tag_pill(genre)`). A Galician,
Portuguese, Spanish or Esperanto reader sees "Science Fiction" and "Drama" in English on screens that are otherwise
translated. No genre name is in `src/renar_frontend/i18n/translations.py`.

**Goal:** film and show genres read in the reader's language everywhere they are shown; book subjects either do too or
are knowingly left as they come.

### Behaviour
- A Galician reader sees "Ciencia ficción" for TMDB's "Science Fiction" on a title page, on Stats and on Stats > Genres.
- A genre the app does not know (TMDB adds one, or a book subject) is shown as it came, never blank.
- English readers see no change.

### Out of scope
- Grouping or merging genres; the Stats counts stay per server genre.

### Implementation
Put the choice to the owner (AskUserQuestion), because it decides which repo owns the words:
(A) a client table: TMDB's genre list is fixed and short (19 film and 16 show genres, about 27 distinct names), so each
name becomes a translation key in all four locales and the app says it through `_()`; book subjects stay as they come
(free-form, thousands of them).
(B) the backend stores TMDB's genre ids and asks TMDB for the names in the reader's language (`language=gl-ES`,
`pt-PT`, `es-ES`; TMDB has no Esperanto, so EO would still need a table).
How to choose: A is client-only and covers EO; B keeps the words with TMDB but needs a backend change and still leaves
EO. No answer: A.
1. (A) A new module `src/renar_frontend/media_genres.py` with `genre_text(name, translate)`, which returns
   `translate(name)` for a known TMDB name and the name unchanged otherwise.
2. (A) Add the TMDB film and TV genre names (TMDB `/genre/movie/list` and `/genre/tv/list`, English) as keys in the GL,
   PT, ES and EO dicts of `i18n/translations.py`, then re-record the locale-size snapshot
   (`UPDATE_SNAPSHOTS=1 uv run --extra desktop pytest -q -p no:cacheprovider tests/test_snapshot.py -k locale_table_sizes`).
3. (A) Use `genre_text` at the four places named in Why; book subjects go through it too, so a subject that matches a
   TMDB name ("Fantasy") is translated and the rest pass through.

### Tests
- `genre_text` translates every TMDB name in all four locales and passes an unknown name through unchanged.
- Title page, Stats and Stats > Genres show the translated name for a Galician reader (view tests on the built
  controls).
- The translations parity test passes (every new key in every locale).

### Docs
- `docs/design-decisions.md`, i18n section: where genre words come from and why.
- Changelog: "Genres read in your language on title pages and Stats."

### Done when
- [ ] The chosen option is written down and built; ruff, the limits test and the full unit suite pass.
- [ ] A Galician screenshot of a title page and of Stats > Genres shows translated genres in light and dark.

## 88. Get the APK update past Google Play Protect

**Done on 2026-12-22:** steps 1, 2 and 4: the cause as far as Google's pages go, the permission check and the advance warning (`ready_text` in `views/update_actions.py`, every locale, tests in `test_update_banner.py` and `test_app_update_tile.py`) are written up in `docs/design-decisions.md` § "Google Play Protect can block a verified update". Left: step 3 (**owner** sends the appeal, the text is in that section) and step 5.

Area: Android release

**Why:** on 2026-12-22, on a real Redmi Note 8 Pro (Android 11, MIUI, Play Protect on), the in-app update from
0.28.0 to 0.29.0 was blocked. The download and the signature check worked, Android's own "install an update"
dialog opened, and after **Install** Play Protect showed **"Harmful app blocked · Renar · This app may be
harmful"** with **Got it** and **Install anyway** (which asks for the phone's fingerprint or screen lock). 0.28.0
installed with `adb install` passed, because adb installs skip that scan. 0.28.0 and 0.29.0 ask for the same
permissions (`aapt2 dump permissions`: INTERNET, ACCESS_NETWORK_STATE, CAMERA, REQUEST_INSTALL_PACKAGES), so the
block isn't caused by something new in 0.29.0. Every user who updates or installs from a downloaded APK can hit
it. The emulator never shows it, because it has no Play Protect.

"Harmful app blocked" is the dialog for an app that Play Protect classed as a Potentially Harmful Application or
mobile unwanted software. It is a different dialog from "App blocked to protect your device", which is the
automatic block on sideloaded apps that ask for RECEIVE_SMS, READ_SMS, the notification listener or accessibility
(none of which Renar asks for). Sources: https://developers.google.com/android/play-protect/warning-dev-guidance,
https://developers.google.com/android/play-protect/client-protections.

**Goal:** a downloaded Renar APK, and the in-app update, install without a Play Protect block. Where a warning
can't be avoided, the app says ahead of time what the user will see.

### Behaviour
- After the appeal is accepted: the update goes from N to N+1 on a phone with Play Protect on, with only Android's
  own "install an update" dialog.
- While a warning can still appear: before Android's installer opens, the update line in Profile says, in every
  locale, that Android may warn about apps not installed from the Play Store, and which button to press.

### Out of scope
- The Play Store build (`aab`, item 25): Play-installed apps aren't scanned this way.
- Turning Play Protect off on any phone.

### Implementation
1. Find what Play Protect objects to: read https://developers.google.com/android/play-protect/potentially-harmful-applications
   and https://developers.google.com/android/play-protect/mobile-unwanted-software, then check the APK against them:
   the bundled Python interpreter loading native code from the app's zip (`flet build` packaging),
   REQUEST_INSTALL_PACKAGES with self-update, CAMERA. Write down what is found in `docs/design-decisions.md`.
2. Permissions, checked 2026-12-22: each one is used. CAMERA is the book barcode scanner (`barcode_scanner.py`,
   Explore's ISBN entry), REQUEST_INSTALL_PACKAGES is the updater (stripped from the Play `aab`), INTERNET and
   ACCESS_NETWORK_STATE are the API. Re-check with `aapt2 dump permissions` when a plugin is added.
3. Prepare the appeal for the owner: the app's name, package `app.renar`, the signing certificate's SHA-256
   (`apksigner verify --print-certs`; 0.29.0: `38e49582e033bfc8f78c18dd7681f249985997651540af8874fbe802a5cb5b15`),
   the release URLs, what the app does and why it installs its own updates.
   **Owner:** send it from https://support.google.com/googleplay/android-developer/contact/protectappeals (it
   asks for the developer's contact details, which are the owner's to give).
4. `src/renar_frontend/views/` update line (where `InstallOutcome.STARTED` is shown) plus every locale in
   `i18n/translations.py`: the advance warning from Behaviour, until the appeal is accepted.
5. Check whether Android's developer verification for apps outside Play applies (Google's 2025 announcement:
   certified devices need registered developers, rolling out by country from 2026). Write down the dates and
   what registration needs, for the owner to decide.

### Tests
- `tests/test_app_update*.py`: the warning text is shown on the update line before the installer opens, in
  every locale (i18n completeness test).
- Real phone with Play Protect on: N → N+1 from Profile with no "Harmful app blocked" (screenshots).

### Docs
- `docs/design-decisions.md`: the cause, the appeal and its answer. README: the install section mentions the
  warning while it exists. Changelog: "Updates on Android explain the Play Protect warning before it appears."

### Done when
- [ ] The cause is written down, with the rule from Google's pages it matches.
- [ ] The appeal text is ready and the owner has sent it (date written down).
- [ ] On a real phone with Play Protect on, N → N+1 installs without the block, or the advance warning shows first.

## 89. Switch the launcher icon when the theme changes while Renar is running

**Done on 2026-12-22:** steps 1 to 3 (`IconThemeSwitcherPlugin.kt` reads the new `Configuration` and re-checks on every resume, tests in `test_icon_theme_switcher.py`, design decision updated). Left: the device check in Done when.

Area: Android

**Why:** on 2026-12-22, on a Redmi Note 8 Pro (Android 11, MIUI 12.5): Renar was cold-started in OS light (light
icon enabled, correct), then the OS was switched to dark with `cmd uimode night yes` while Renar was open, and Renar
was brought back with a warm start. `dumpsys package app.renar` still showed `IconAliasLight` enabled and the drawer
showed the white light icon on a dark phone. Only a cold start (`am force-stop` + launch) switched to `IconAliasDark`.
`IconThemeSwitcherPlugin.kt` says it handles a live switch through `ComponentCallbacks.onConfigurationChanged`, so that
path doesn't fire, or fires with the old `uiMode`, on this device.

**Goal:** the launcher icon matches the phone's light or dark mode within a few seconds of a switch, with Renar open
or in the background.

### Behaviour
- Switch with Renar in front: the icon changes; Renar stays open (the `AppEntry` alias is never disabled).
- Switch with Renar in the background: the icon changes when Renar next comes to the front, at the latest.
- Switch with Renar not running: the next start sets it (works today).

### Out of scope
- The icon artwork.

### Implementation
1. `flutter_packages/icon_theme_switcher/android/src/main/kotlin/com/breren/icon_theme_switcher/IconThemeSwitcherPlugin.kt`:
   log (`Log.i`) each sync with the `uiMode` it read, reproduce on the emulator (`generic_phone_api34`, same steps as
   Why), and find which callback is missing.
2. Sync also in `Application.ActivityLifecycleCallbacks.onActivityResumed` (registered once from `onAttachedToActivity`)
   so a warm start always re-checks, and read `uiMode` from the new `Configuration` passed in, not from
   `activity.resources`, which can still hold the old one.
3. Keep the no-op guard (write only when the state differs).

### Tests
- `tests/test_icon_theme_switcher.py`: the plugin source registers the resume hook (static check, as the file does
  for the manifest).
- Emulator, by hand with adb: the Why steps end with `IconAliasDark` enabled without a force-stop; and back to light.

### Docs
- `docs/design-decisions.md` § "The Android launcher icons open the app through a separate entry": the resume hook
  and why. Changelog (Fixed): "The launcher icon follows a light/dark switch without restarting Renar."

### Done when
- [ ] On the emulator, both directions switch the icon without a force-stop, and Renar stays open.
- [ ] The test file passes; ruff and the full unit suite pass.
