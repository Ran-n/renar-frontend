<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/09 11:43:55.422000
+ Revised: 	2026/12/23 12:18:36.005150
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
| **27** | **60** |

Next item number: 98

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
- [91. Show a badge shelf on profiles, with a badge detail view](#91-show-a-badge-shelf-on-profiles-with-a-badge-detail-view)
- [92. Celebrate earned badges with a full-screen card, or a notification for bronze](#92-celebrate-earned-badges-with-a-full-screen-card-or-a-notification-for-bronze)
- [93. Add the premium badge showcase and tier progress, with a premium prompt](#93-add-the-premium-badge-showcase-and-tier-progress-with-a-premium-prompt)
- [94. Save another user's list, with a saved-lists section](#94-save-another-users-list-with-a-saved-lists-section)
- [95. Record where a title was added from, a list or a review](#95-record-where-a-title-was-added-from-a-list-or-a-review)
- [96. Show Wrapped as swipeable story cards, each shareable as an image](#96-show-wrapped-as-swipeable-story-cards-each-shareable-as-an-image)
- [97. Add premium Wrapped extras: card themes and past years](#97-add-premium-wrapped-extras-card-themes-and-past-years)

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

1. Done 2026-12-22: the developer name `Breren` is approved (shown on the
   account home).
2. Done 2026-12-22: content rating re-answered (Social; blocking and
   reporting Yes, chat moderation No, everything else No); the ratings
   stayed the same (PEGI parental guidance, 12+/13+ elsewhere). The
   Advertising ID declaration Play asked for was answered No: the AAB
   requests no `AD_ID` permission and ships no ad SDK.
3. Done 2026-11-23: the legal pages are live (<https://renar.app/privacy/>,
   `/terms/`, `/es/privacy/`, `/es/terms/`, dated that day) and prod runs the
   backend they describe (0.24.0). The home page `landing/index.html` was left
   out because it still says `[CONTACT EMAIL]`: `renar.app/` redirects to
   `/privacy/` until it has a real address. Once it does, deploy it with the
   rest (Cloudflare Pages project `renar-site`).
4. Ready since 2026-12-22: the 0.29.1 AAB from the release (b3 matches, signed
   with `renar-upload.jks`); download it from the v0.29.1 release rather than
   rebuilding. The owner picked a personal developer account and the plan
   that Claude drives Play Console through Claude in Chrome (owner signs in,
   Claude checks steps 1–2, uploads, and stops before "Send for review").
   Done 2026-12-22: uploaded to the closed test track "Prueba cerrada -
   Alpha" as draft release `2901 (0.29.1)` with en-US notes, available in
   all countries. Its signing certificate (SHA-256 `38E49582…5B15`) is now
   the Play upload key. The browser upload tool takes at most 10 MB and
   Chrome opens no file dialog for an automated click, so a person clicks
   "Subir" (a helper can type the path into the Windows dialog). Sent for
   review 2026-12-22 with the owner's OK (13 changes: the release, countries,
   store listing and app-content declarations; Google says up to 7 days),
   without testers: a missing tester list is only a warning. The e-mail
   list "Renar testers" (the owner's own Gmail so far) and the feedback
   address `ran.hash@proton.me` are saved but not sent: sending during a
   review restarts it, so the owner chose to send them once the first
   review is approved (Resumen de publicación → "Enviar 2 cambios a
   revisión"). Then add the other testers to that list and share the
   opt-in link from the Testers tab. Play re-signs
   with its own key, so a Play install and a sideloaded GitHub/updater
   install can't update each other: a tester uninstalls the sideloaded copy
   first.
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
   prints nothing. Done 2026-12-22 on the 0.29.1 release AAB: its manifest
   asks only for INTERNET, ACCESS_NETWORK_STATE, CAMERA, BIND_JOB_SERVICE
   and DUMP (the last two belong to WorkManager's job service and
   diagnostics receiver), so no `REQUEST_INSTALL_PACKAGES`.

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

**[Blocking for 1.0]** · Area: Desktop · **Owner decision (2026-12-23): no hidden mode;** record the exception.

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

Area: Themes · **Owner decision (2026-12-23): option A,** the theme follows the account.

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
- [x] The cause is written down, with the rule from Google's pages it matches (design decisions, 2026-12-22).
- [ ] The appeal text is ready and the owner has sent it (date written down).
- [ ] On a real phone with Play Protect on, N → N+1 installs without the block, or the advance warning shows first.

## 91. Show a badge shelf on profiles, with a badge detail view

**[Blocking for 1.0]** · Area: Badges (frontend half of renar-backend TODO 95, 96, 97, 100)

**Why:** Renar has no badges. `views/profile/profile_view.py` (`profile_view()`) and `views/profile/user_profile_view.py` (`user_profile_view()`) show a header, stats and rows, nothing earned. `branding/__init__.py` has only the verified and premium marks (`badge_icon()`, `premium_icon()`), which are status marks, not achievements. The backend computes the badges and the daily streak; this item shows them. Backlog B9 asked for this shelf.

**Goal:** the signed-in user's own profile and every profile the viewer may see show a badge shelf, the daily streak, and a detail view per earned badge that says when and why it was earned.

### Behaviour
- Shelf: a section "Badges" below the profile header. One tile per earned badge: artwork, name, and a tier ring (bronze, silver, gold); badges without tiers have no ring. Per-title badges (On air, Binge, Faithful, Finale, Premiere night) show the title's name under the tile. Tiles wrap with `ft.Row(wrap=True)` and no `expand` child (memory: Flet wrap + expand grey box).
- Book-and-adaptation badges, three of them, each a count of such pairs: **The Book Was Better** (the book finished before its adaptation was watched, and graded higher), its twin **Actually, the Movie Was Better** (the same order, adaptation graded higher), and **Why Not Both?** (same order, equal grades). A pair with a missing grade earns none of the three; the server decides, the shelf shows what it returns.
- Artwork of the three is an original drawing that refers to the meme, never a copied meme image. The Book Was Better: a smug open book wearing a small crown, side-eyeing a film clapperboard. Actually, the Movie Was Better: the same drawing flipped, the clapperboard wears the crown and the book side-eyes. Why Not Both?: the book and the clapperboard share one crown. Each is drawn as an SVG and checked at the 20 px tile size and at the 64 px detail size before it is embedded.
- Names are translated in every locale and keep the joke, not a literal rendering: GL, PT, ES and EO each get their own wording (the Galician name is written by a Galician speaker, the meme's pun is kept, and the English text is the key). The reason sentence for each names the book, the adaptation and the two grades.
- Empty shelf: the section stays and reads "No badges yet".
- Daily streak line above the tiles: "Daily streak: {current} days · longest {longest}". Current 0 reads "Daily streak: 0 days · longest {longest}". Plurals use the keys "{n} day" and "{n} days" in every locale.
- The streak is a forever count. Milestones at 7, 30, 100, 365 days, then every full year (730, 1095, …) each show as their own tile, "Daily streak: {days} days". The shelf lists every earned milestone; there is no cap, because a new milestone comes at most once a year.
- One missed day resets the current count to 0; the longest count stays. An earned milestone stays on the shelf after the streak breaks.
- Tapping a tile opens `/badge` (new view `views/profile/badge_detail_view.py`) with `page.session.store.set("badge_ctx", {"badge": key, "user_id": uid, "back": <the profile route>})`, the same pattern as `title_ctx` (`views/home/home_view.py` line 643).
- Detail view: artwork large, name, tier name, "Earned {date}" (`format_moment_day` in `media_labels.py`, as `premium_view.py` uses it), and the reason sentence. The app builds the sentence from structured facts the server sends (`kind`, `count`, `title`), in the reader's language: "17 episodes within a day of airing", "{count} days in a row", "Finished a {count}-episode show: {title}", "Finished {book} before {adaptation}, and graded the book {book_grade} to {film_grade}". Server English text is never shown as the reason.
- Visibility is the server's. Each profile's shelf is what the server returns to this viewer. A blocked or suspended profile shows no shelf (`_suspended_notice` in `user_profile_view.py` covers the suspended case). The app does not decide who sees what (design decisions: "Premium flair renders from server-derived fields, never client logic").
- The shelf loads off the UI thread (`page.run_thread`, with `loading_row(page)` while it loads). A failed load shows `failure_with_retry` (`views/load_failure.py`) inside the shelf only; the rest of the profile still paints.
- Badge artwork is the same on light and dark (design decisions: "Badges are custom SVG artwork… same on every theme").

### Out of scope
- Earning cards and notifications (item 92); the showcase order, the progress view and the premium prompt (item 93).
- Computing badges and streaks (renar-backend).

### Implementation
1. `src/renar_frontend/api_client.py`: `my_badges()` (GET `/badges/mine`, the viewer's own badges and streak) and `user_badges(user_id)` (GET `/users/{user_id}/badges`, the public shelf of another user). Add both to `tests/snapshots/api_client_public_methods.json`.
2. `src/renar_frontend/badges.py` (new): `BADGE_KINDS` (kind → artwork key and name translation key), `reason_text(badge, translate)` building the sentence from facts, `tier_label(tier, translate)`, `streak_line(current, longest, translate)`. Every function under 40 lines.
3. `src/renar_frontend/branding/badge_art.py` (new): embeds one SVG per badge kind as base64 at import, the way `premium_icon()` in `branding/__init__.py` embeds the premium crown. Three of the SVGs are the book-and-adaptation drawings from the Behaviour section (The Book Was Better, Actually the Movie Was Better, Why Not Both?); the mirrored twin is one drawing flipped in the SVG, not a second file drawn by hand. A missing file falls back to a Material icon and logs a warning, as the premium badge does.
4. `src/renar_frontend/views/profile/badge_shelf.py` (new): `badge_shelf(page, api, badges, streak)` returns the section; both profile screens use it.
5. `src/renar_frontend/views/profile/profile_view.py` `profile_view()` (its `fill()` and `load()`): place the shelf under the header, filled from the same `load()` call.
6. `src/renar_frontend/views/profile/user_profile_view.py` `user_profile_view()`: the same shelf in its `load()`, after the suspended check.
7. `src/renar_frontend/views/profile/badge_detail_view.py` (new): `badge_detail_view(page, api)`, reads `badge_ctx`.
8. `src/renar_frontend/main.py` `_settings_routes()`: add `/badge` as a lazy import, beside `/profile/blocked`.
9. `src/renar_frontend/i18n/translations.py`: the keys "Badges", "No badges yet", "Earned {date}", "Daily streak: {current} days · longest {longest}", "Daily streak: 0 days · longest {longest}", "{n} day", "{n} days", each badge name and each reason sentence, and the tier names. Write the Galician (GL) row first, then PT, ES and EO; EN is the key itself.
10. Regenerate the locale size snapshot: `UPDATE_SNAPSHOTS=1 uv run --extra desktop pytest -q -p no:cacheprovider tests/test_snapshot.py -k locale_table_sizes`.
11. `ruff format` and `ruff check` by hand on every edited Python file; `metadata -c` on the new files, `metadata -m` on the edited ones.

### Tests
- `tests/test_badges.py` (new): the reason sentence for every kind in GL and EN; an unknown kind shows the server's name, never a blank; the streak line for 0, 1, 7 and 730 days; a streak of 0 with a longest of 730 keeps the longest.
- `tests/test_badge_shelf.py` (new): no badges shows "No badges yet"; a hidden profile shows no shelf; a failed load shows the retry inside the shelf and the header still paints; a tile tap sets `badge_ctx` with the right back route; the load runs through `run_thread`, not on the UI thread (mock `run_thread`).
- `tests/test_profile_view.py` and `tests/test_user_profile_view.py` (existing): the shelf appears on the own and on another profile; existing rows keep their positions (the UI tests click by pixel).
- `tests/test_api_client_endpoints.py` (existing): the two new calls use the expected paths.
- `tests/test_i18n.py` (existing locale-completeness test) and `tests/test_snapshot.py -k locale_table_sizes`: every new key in GL, PT, ES and EO.
- `tests/integration/test_visual_account.py` (web, Playwright): own profile with one badge per tier and one milestone, light and dark; baselines `profile_badges_light` and `profile_badges_dark` through `visual_baseline.compare_to_baseline`, reviewed for private data.
- `tests/integration/test_e2e_profile.py` (live backend): a seeded account's badge appears on its own profile; another user's profile shows that user's shelf.
- `tests/test_code_limits.py` (existing): every new file and function is within the limits.

### Docs
- `docs/design-decisions.md`, Rendering section next to "Badges are custom SVG artwork": the shelf is server-filtered, and reason sentences are built from facts, not server text. Changelog: "Added: a badge shelf on your profile and on the profiles you can see, with each badge's date, reason and your daily streak."
- `README.md` Features: one line on badges and the daily streak.

### Done when
- [ ] Own and another user's profile show the shelf in light and dark; the baselines are reviewed for private data.
- [ ] Streak line is right for 0, 1, 7 and 730 days, and an earned milestone stays after a reset.
- [ ] Every badge kind has a reason sentence in GL, PT, ES, EO and EN; the locale tests pass.
- [ ] The three book-and-adaptation badges draw as original artwork (no copied meme image), readable at 20 px and 64 px, and the twin is the flipped drawing; names keep the joke in every locale.
- [ ] Ruff, the limits test and the full suite pass.

## 92. Celebrate earned badges with a full-screen card, or a notification for bronze

**[Blocking for 1.0]** · Area: Badges (frontend half of renar-backend TODO 95)

**Why:** a badge earned on the server only appears on the profile (item 91), and the user may never notice it. The owner wants one moment for each earned badge that matters: silver and gold tiers, every once-only badge, and every daily-streak milestone (7, 30, 100, 365, then each full year: 730, 1095, …). Bronze tiers only get a line in the notifications list. Server notification text is English in a fixed shape, and the app translates it by shape (`views/social/notification_text.py`: `NEW_EPISODE`, `notification_title()`, `notification_body()`).

**Goal:** a short full-screen card opens for each qualifying badge, on the next signed-in screen the user sees. Bronze shows as a notification line.

### Behaviour
- Qualifying for a card: a silver or gold tier, a badge with no tiers (once-only), and a daily-streak milestone at any tier. Bronze tiers never open a card.
- Card: a full-screen view at `/badge-earned` (new `views/profile/badge_card_view.py`). Artwork large, name, tier, the reason sentence from item 91. Two full-width buttons at the bottom: "View badge" (opens `/badge`) and "Close" (the primary action; returns to where the user was). Both are greyed out while the mark request runs.
- Queue: cards show in the order earned, one after another; closing one shows the next. No cap, so a backlog of earned badges is shown one by one.
- Delivery: the app listens for the SSE event `badge_earned` (`events_stream.py`). On that event, and once at sign-in and at each cold start, it reads `GET /badges/unseen`, queues the qualifying ones, and shows them when the user is on a signed-in screen. A badge earned while the app was closed still shows on the next start.
- Backfill: badges the backend awards at launch (design: "Backfill at launch") arrive already marked seen. The first start after this update shows no cards for them; they appear on the shelf only.
- Once: each card is marked seen by `POST /badges/seen` with its badge id when it closes. A failed mark is logged, and the card is not shown again in this session; it is offered again on the next start until the mark succeeds.
- Cards never open over the sign-in or confirmation screens: the queue waits until the route is a signed-in screen.
- Notification: the server sends kind `badge_earned` for bronze tiers, with an English title "Badge earned: {name}". `notification_text.py` gets `BADGE_EARNED = "badge_earned"` and a `_BADGE` pattern that translates that shape; an unknown shape is shown as it came. Tapping the notification opens `/badge` (item 91).
- Light and dark: the card uses the theme background of the current look (`branding/themes.py`); the badge artwork is the same on both.

### Out of scope
- Computing badges (renar-backend TODO 95); the shelf (item 91); the premium showcase (item 93).

### Implementation
1. `src/renar_frontend/events_stream.py`: handle the SSE event `badge_earned` and hand it to the UI loop through `flet_thread_safety` (the existing routing for session writes).
2. `src/renar_frontend/main.py` `_EVENT_ROUTES` (the map at lines 169–188): add `badge_earned` with the profile route, so an open profile reloads its shelf.
3. `src/renar_frontend/badge_queue.py` (new): `BadgeQueue` with `offer(badges)` (keeps only the qualifying ones), `next()` and `mark_seen(ids)`. No Flet import, so it is unit-tested alone. Every function under 40 lines.
4. `src/renar_frontend/api_client.py`: `unseen_badges()` (GET `/badges/unseen`) and `mark_badges_seen(badge_ids)` (POST `/badges/seen`); add both to the public-methods snapshot.
5. `src/renar_frontend/views/profile/badge_card_view.py` (new): `badge_card_view(page, api)` for `/badge-earned`, using `badges.py` from item 91.
6. `src/renar_frontend/main.py` `_settings_routes()`: `/badge-earned`, lazy import.
7. `src/renar_frontend/views/social/notification_text.py`: `BADGE_EARNED`, `_BADGE`, translated in `notification_title()` and `notification_body()`.
8. `src/renar_frontend/views/social/notifications_view.py` `notifications_view()`: a tap on a `badge_earned` line opens `/badge` with `badge_ctx`.
9. `src/renar_frontend/i18n/translations.py`: "You earned a badge", "View badge", "Close", "Badge earned: {name}", "Bronze", "Silver", "Gold" (only those not already present; check first), in GL, PT, ES and EO.
10. `ruff format`, `ruff check`, `metadata -c` on new files, `metadata -m` on edits.

### Tests
- `tests/test_badge_queue.py` (new): silver, gold, once-only and milestone badges are queued in the order earned; bronze is never queued; badges already marked seen (backfill) are never queued; a failed mark is logged and the badge is offered again on the next start.
- `tests/test_badge_card_view.py` (new): name, tier and reason on the card; "View badge" opens `/badge`; "Close" marks the badge seen and shows the next card; both buttons are disabled while the mark runs; no card is shown on a sign-in route.
- `tests/test_notification_text.py` (existing): the bronze shape translates in every locale; an unknown shape passes through unchanged.
- `tests/test_events_stream.py` (existing): a `badge_earned` event causes exactly one `unseen_badges()` call.
- `tests/integration/test_e2e_notifications.py` (live backend): a bronze badge appears as a translated notification line.
- `tests/integration/test_visual_account.py` (web): the card in light and dark, baselines `badge_card_light` and `badge_card_dark`.
- Android, by hand on the shared emulator with `ANDROID_SERIAL` pinned: a silver badge earned on the dev backend opens the card at the next foreground; Close, then a restart, shows no repeat.

### Docs
- `docs/design-decisions.md`: which tiers open a card, why backfill arrives seen, and the queue order. Changelog: "Added: a full-screen card when you earn a silver or gold badge, and a notification for bronze."

### Done when
- [ ] Silver, gold, once-only and streak milestones each open one card; bronze opens none and shows a notification. Checked on the dev backend.
- [ ] No card on the first start after the update for badges already earned.
- [ ] The card and notification text is complete in GL, PT, ES, EO and EN; both looks are checked.
- [ ] Ruff, the limits test and the full suite pass.

## 93. Add the premium badge showcase and tier progress, with a premium prompt

**[Blocking for 1.0]** · Area: Badges (frontend half of renar-backend TODO 96)

**Why:** the owner's premium extras for badges: choose which badges come first on the profile, and see how close every next tier is. Free users see the badges (item 91) but not how to get the next one.

**Goal:** premium users reorder their badges and see progress toward every next tier, including the next daily-streak milestone. Free users see the same screens dimmed, with a clear premium line.

### Behaviour
- Showcase at `/profile/showcase` (new `views/profile/badge_showcase_view.py`), reached from the Badges row of Profile. It lists every earned badge in its saved order. "Move up" and "Move down" (existing keys, as the list screen uses them in `views/library/lists_view.py`) reorder; each move saves at once, with no Save button. The first row's "Move up" and the last row's "Move down" are greyed out.
- A failed save puts the order back and shows the error through `make_notifier` (`views/ui.py`). A second move while a save runs is ignored (latest click wins).
- The profile shelf (item 91) shows badges in the saved order. The server returns the order it wants shown, including the default order once premium has lapsed; the app renders what it gets.
- Progress at `/badges` (new `views/profile/badges_view.py`), opened from the Badges row. Every badge kind is listed, earned or not. Each row: name, current tier, a `ft.ProgressBar` fraction, and the text "{n} more to {tier}" (for example "13 more to silver"). Streak milestones read "{n} days to the {days}-day badge", and after a reset the count returns from 0 toward the next milestone.
- Free users: the showcase and the progress numbers are shown dimmed (opacity 0.4) and do not respond to taps. A line, "Premium shows your badge order and how close you are to the next one.", with `locked_premium_icon()` (`branding/__init__.py`), opens `/premium` when tapped. No dialog (inline-first rule). The server answers 403 on the write and on the progress call; the app mirrors that.
- A premium account whose premium lapses sees the locked state; its saved order stays stored.
- Both screens load off the UI thread with `loading_row(page)`. A failed load shows `failure_with_retry`.
- Light and dark: dimmed controls keep their contrast rule (design: "Text colours reach 4.5:1 in every theme").

### Out of scope
- The card and notification (item 92); the Wrapped extras (item 97).

### Implementation
1. `src/renar_frontend/api_params.py`: a `BadgeShowcase` dataclass with `badge_ids: tuple[str, ...]` and `to_payload()`, beside `PremiumStyle`.
2. `src/renar_frontend/api_client.py`: `badge_catalog()` (GET `/badges/catalog`, every kind with its tiers), `badge_progress()` (GET `/badges/progress`, premium only: how close every next tier is; 403 for a free account) and `set_badge_showcase(showcase: BadgeShowcase)` (PUT `/badges/showcase`, premium only). Add all three to the snapshot.
3. `src/renar_frontend/views/profile/badge_progress.py` (new): `progress_fraction(badge)` (0 to 1, 1 at the top tier) and `progress_text(badge, translate)`.
4. `src/renar_frontend/views/profile/badges_view.py` (new): `badges_view(page, api)`, route `/badges`.
5. `src/renar_frontend/views/profile/badge_showcase_view.py` (new): `badge_showcase_view(page, api)`, route `/profile/showcase`; each move makes one request through `views/single_action.py` (`SingleAction`).
6. `src/renar_frontend/views/profile/profile_view.py`: a "Badges" row in the Profile list, icon `ft.Icons.MILITARY_TECH_OUTLINED` (not used by another Profile row, checked).
7. `src/renar_frontend/main.py` `_settings_routes()`: `/badges` and `/profile/showcase`, lazy imports.
8. `src/renar_frontend/i18n/translations.py`: "Badges", "All badges", "Your badge showcase", "{n} more to {tier}", "{n} days to the {days}-day badge", "Premium shows your badge order and how close you are to the next one.", in GL, PT, ES and EO.
9. Regenerate the locale size snapshot as in item 91; `ruff format`, `ruff check`, `metadata` as in item 91.

### Tests
- `tests/test_badge_progress.py` (new): fraction 0 at the start and 1 at the top tier; "13 more to silver"; "1 more to the 7-day badge" at 6 days; the reset case returns to 0.
- `tests/test_badge_showcase_view.py` (new): first row's "Move up" is disabled and last row's "Move down" is disabled; one move sends one `set_badge_showcase`; a failed save restores the order and shows the error; a free user's taps send no request; a 403 is handled, not raised.
- `tests/test_badges_view.py` (new): earned and unearned rows; a free account sees the lock line and no progress numbers.
- `tests/test_api_client_endpoints.py` (existing): the two new calls use the expected methods and paths.
- `tests/integration/test_e2e_premium.py` (live): a premium account reorders and the profile shelf follows; a free account gets the lock line and the server's 403 is shown as the premium line, not an error.
- `tests/integration/test_visual_account.py` (web): `/badges` and `/profile/showcase` for a premium and a free account, light and dark; baselines reviewed.

### Docs
- `docs/design-decisions.md`, "Premium gates in the UI are visible but locked": the badge screens follow it. Changelog: "Added (Premium): choose the order of your badges, and see how close you are to each next badge."

### Done when
- [ ] A premium account's new order shows on its profile after one move; a free account sees the dimmed screens and the premium line.
- [ ] Progress is right for a tier, a milestone and after a streak reset.
- [ ] Locale completeness and the suite pass; both looks are checked.
- [ ] Ruff, the limits test and the full suite pass.

## 94. Save another user's list, with a saved-lists section

**[Blocking for 1.0]** · Area: Social lists (frontend half of renar-backend TODO 98)

**Why:** `views/library/lists_view.py` shows only the signed-in user's lists (`api.all_lists()`, `api.get_list(list_id)`). A user cannot see another user's list or keep one, which the list badge in the owner's social set depends on.

**Goal:** a user opens another user's public list from that user's profile, saves it with one button, and finds the saved lists under "Saved lists" on their own Lists screen.

**Decision made here:** "save" and "follow" are one action. One button "Save list" follows the list: the saved copy stays in step with the owner's list. A second follow button would duplicate the user follow button (`make_follow_button` in `views/ui.py`).

### Behaviour
- The other user's profile (`views/profile/user_profile_view.py`) gets a "Lists" section after the library entry, listing their public lists (name, number of titles). Tapping a list opens `list_detail_view` read-only.
- Read-only: no remove, no reorder, no rename. Title rows open the title page as they do today.
- "Save list" is in the list screen's AppBar actions. When saved, the button reads "Saved" and shows the filled bookmark icon. Each tap makes one request (`views/single_action.py`); the button is greyed out while the request runs.
- Own lists have no "Save list" button.
- "Saved lists" section on `lists_view()`, below the own lists: each row shows the list name, the owner's name and the number of titles. Tapping opens the read-only detail. An "Unsave" icon removes it at once, with no dialog.
- If the owner made the list private or deleted it, its row reads "No longer available" (greyed) and its "Unsave" still works. The detail shows the existing notice.
- Blocked users' lists do not appear; the server decides (the profile is hidden for blocked users).
- The saved list loads in the same `load()` as the own lists, on `page.run_thread`; a failure shows `failure_with_retry`, and the own lists still show.

### Out of scope
- Following users (already exists) and the list badge (renar-backend).

### Implementation
1. `src/renar_frontend/api_client.py`: `public_lists(user_id)` (GET `/users/{user_id}/lists`), `save_list(list_id)` and `unsave_list(list_id)` (PUT and DELETE `/lists/{list_id}/save`), `saved_lists()` (GET `/lists/saved`). Add them to the snapshot.
2. `src/renar_frontend/views/library/saved_lists.py` (new): `saved_rows(page, api, saved, on_change)` builds the section rows, so `lists_view.py` stays under 500 lines.
3. `src/renar_frontend/views/library/lists_view.py` `lists_view()` and `list_detail_view()`: the saved section; read-only mode when the payload's `is_mine` is false; the "Save list" button.
4. `src/renar_frontend/views/profile/user_lists_section.py` (new): the "Lists" section for `user_profile_view()`.
5. `src/renar_frontend/views/profile/user_profile_view.py` `user_profile_view()`: place the section in its `load()`.
6. `src/renar_frontend/i18n/translations.py`: "Lists", "Saved lists", "Save list", "Saved", "Unsave", "No longer available", "{n} titles", in GL, PT, ES and EO.
7. Locale size snapshot, `ruff`, `metadata` as in item 91.

### Tests
- `tests/test_lists_view.py` (existing, extended): the saved section shows saved lists; "Unsave" removes the row at once; an unavailable list is greyed and can be unsaved.
- `tests/test_saved_lists.py` (new): one tap sends one save; the button is disabled in flight; a failed save restores the button and logs the error; an own list has no "Save list" button; a read-only detail has no remove, rename or reorder control.
- `tests/test_user_profile_view.py` (existing): the Lists section shows only public lists and is absent for a blocked user.
- `tests/test_api_client_endpoints.py` (existing): the four calls.
- `tests/integration/test_e2e_social.py` (live): user A saves user B's list, it shows under A's Saved lists; B deletes it and A sees "No longer available".
- `tests/integration/test_visual_account.py` (web): the Saved lists section and a read-only list, light and dark.

### Docs
- `docs/design-decisions.md`: save equals follow for lists, and why. Changelog: "Added: save another user's public list and find it under Saved lists."

### Done when
- [ ] A saved list stays in step with its owner's changes; a deleted one reads "No longer available" and can be removed.
- [ ] The button is greyed out in flight; no tap sends a second request.
- [ ] Locale completeness and the suite pass; both looks are checked.
- [ ] Ruff, the limits test and the full suite pass.

## 95. Record where a title was added from, a list or a review

**[Blocking for 1.0]** · Area: Social (frontend half of renar-backend TODO 99)

**Why:** Renar doesn't know whether a title was added because of a list or a review. The Tastemaker social badge (in the owner's badge set) needs that: people who add titles after seeing them in someone's review or list. Every add path calls `api.create_media(payload)` with no source: `views/home/explore_view.py` (`add_item`), `views/title/title_view.py` (the add handler that builds `payload`), `views/title/book_section.py` (`book_add_payload`) and `views/home/isbn_entry.py`. A title page learns its context from `page.session.store` `title_ctx` (set in `views/home/explore_view.py` line 270, for example), which says nothing about where the user came from.

**Goal:** an add made on a title page that was opened from a list row, or from a review, sends where it came from. Every other add sends no source.

### Behaviour
- Opened from a list: a tap on a title row in `list_detail_view` (`views/library/lists_view.py`) stores `title_ctx` with `"source": {"kind": "list", "id": <list id>}`.
- Opened from a review: a review shown outside its own title page sets `title_ctx` with `"source": {"kind": "review", "id": <review id>}`. The review surfaces outside a title page are the activity feed (`views/social/social_view.py`). Step 1 of Implementation checks whether the feed shows reviews of other titles; if it does not, no review source exists yet and only the list source ships, and the design-decisions entry says so.
- The title page reads the source once when it is built, and sends it with the add. Another visit to the same title page with a fresh context has no source unless that context carries one.
- Adds from Explore, Books search, ISBN entry, Home and the library send no source (the field is absent; the server stores none).
- The source is recorded at the add. Once a title is in the library, the source is not changed, and a second add of the same title keeps the first one (server rule).
- The app works against a backend without item 99: the server ignores the field.

### Out of scope
- The Tastemaker badge itself (renar-backend); a source for adds from the library's own lists.

### Implementation
1. `src/renar_frontend/views/social/social_view.py`: check the feed's review tiles; record the answer in `docs/design-decisions.md`.
2. `src/renar_frontend/views/library/lists_view.py` `list_detail_view()`: the title row tap stores `title_ctx` with the list source.
3. `src/renar_frontend/api_params.py`: `AddSource` dataclass (`kind: str`, `id: int`) with `to_payload()` returning `{"kind", "id"}`.
4. `src/renar_frontend/views/title/title_view.py` (the `add` handler's `payload` dict, near line 1880): read `source` from `title_ctx` when the page is built; add it to the payload as `"added_from"` (the field `POST /media` takes, renar-backend TODO 99) when present.
5. `src/renar_frontend/views/title/title_route.py` only if the context read needs a helper; keep it under 500 lines.
6. `src/renar_frontend/views/social/social_view.py` feed row, only if step 1 finds reviews: the review tile stores `title_ctx` with the review source.
7. No change to `explore_view.py`, `book_section.py` or `isbn_entry.py`: they send no source, and the test below proves it.

### Tests
- `tests/test_title_view.py` (existing): an add from a list-opened title sends `added_from` = `{"kind": "list", "id": <id>}`; the same title opened from Explore sends no `added_from` key; a later visit with no context sends none.
- `tests/test_lists_view.py` (existing): a title row tap stores `title_ctx` with the list source.
- `tests/test_add_source.py` (new): `AddSource.to_payload()`; the field is absent when there is no source; a source with an unknown kind is refused before the request.
- `tests/integration/test_api_live.py` (live backend): `create_media` with a source stores it; a second add keeps the first source.

### Docs
- `docs/design-decisions.md`: the source rules and the feed answer. Changelog: "Added: titles you add from a list remember that list."

### Done when
- [ ] An add from a list-opened title sends its source; adds from other places send none; checked against the dev backend.
- [ ] The feed answer is written down, and the review source ships or is recorded as not yet possible.
- [ ] Ruff, the limits test and the full suite pass.

## 96. Show Wrapped as swipeable story cards, each shareable as an image

**[Blocking for 1.0]** · Area: Wrapped (frontend half of renar-backend TODO 101)

**Why:** Renar has no yearly recap. The owner wants TV Time's Wrapped: the year in numbers, shown as cards. The backend builds a stored result per user per year; the app shows it and lets each card be shared as an image.

**Goal:** a Wrapped entry on Stats, with the December preview (January to November) and the full year from 1 January. The cards swipe full-screen, and each card can be shared as an image that carries no other user's name.

**Dates (decided):** the first Wrapped is for 2027. Its preview opens on 1 December 2027 and covers January to November 2027; the full year opens on 1 January 2028. The entry on Stats shows from 1 December until the next preview.

### Behaviour
- Stats overview (`views/stats/stats_view.py`, `stats_view()`): a card above the first `nav_link_row` titled "Your {year} Wrapped". Its subtitle is "Preview: January to November" in December and "Full year" from 1 January. Hidden before the first Wrapped exists.
- The year is the viewer's local year (the device clock, `api.client_utc_offset()`). On web the clock is the server's until backlog B68 (browser offset) is done, so a web visitor may see the year on the server's clock; this is stated in the release notes.
- Data: `GET /wrapped/{year}` (renar-backend TODO 101), on `page.run_thread`, with `loading_row(page)` while it loads and `failure_with_retry` on failure.
- Cards, in order: (1) year and total minutes watched; (2) episodes, films and books; (3) busiest month; (4) busiest weekday and hour; (5) top five shows and films by minutes; (6) top genres (names as the server sends them; translation is TODO 87); (7) top actors by minutes of their titles; (8) longest binge and longest streak of days; (9) first and last watch of the year; (10) platforms as percentages and screens (phone, TV, cinema); (11) ratings: the average, the highest-rated new show, and against the community's; (12) new, finished and dropped shows; (13) badges earned in the year; (14) rank as "Top {p}%" only, no names.
- A year with nothing watched shows one card: "Nothing watched in {year} yet".
- Swipe: a horizontal drag (`ft.GestureDetector` `on_horizontal_drag_end`) moves forward or back, using the same velocity threshold as `on_swipe_end` in `views/title/episode_nav.py`. A tap in the right or left third moves forward or back (mouse and web). The first card has no back, the last no forward. A dot row shows position, "{n} of {total}".
- Full screen: route `/wrapped`, a back button (`back_button` in `views/ui.py`), and the safe area kept clear of the system bars.
- Share: each card has a "Share" button. It renders a PNG (`share_wrapped.py`, new, with the PIL helpers in `share_canvas.py`) and hands it to the share sheet through a new `share_wrapped_card(page, card)` in `share.py`, beside `share_title_card`. The file is written with `share_files._new_card_path("wrapped")`.
- No other user's name on any image: the builder takes only the card's data, which the server sends without user fields for other people, and it never receives a username. Rank is the number only.
- Light and dark: the full-screen view follows the app's look; the share image uses its own colours (item 97 adds the choice; this item ships the default).

### Out of scope
- Card themes and past years (item 97); translated genre names (TODO 87).

### Implementation
1. `src/renar_frontend/api_client.py`: `wrapped(year)` (GET `/wrapped/{year}`). Add it to the snapshot.
2. `src/renar_frontend/views/stats/wrapped_entry.py` (new): `wrapped_entry(page, api, today)` returns the Stats card, hidden before 1 December of the first Wrapped year.
3. `src/renar_frontend/views/stats/stats_view.py` `stats_view()`: insert the card above the first `nav_link_row`.
4. `src/renar_frontend/views/stats/wrapped_cards.py` (new): one function per card that returns its title and rows from the payload; each under 40 lines.
5. `src/renar_frontend/views/stats/wrapped_swipe.py` (new): the swipe and tap handling, with the velocity threshold from `episode_nav.py`.
6. `src/renar_frontend/views/stats/wrapped_view.py` (new): `wrapped_view(page, api)`, route `/wrapped`, reads `wrapped_ctx` for the year.
7. `src/renar_frontend/main.py` `_account_routes()`: `/wrapped`, lazy import, beside the Stats routes.
8. `src/renar_frontend/share_wrapped.py` (new): `build_wrapped_card(card) -> Path` with the PIL helpers from `share_canvas.py`, text from `share_text.py`, colours from `share_palette.py`.
9. `src/renar_frontend/share.py`: `share_wrapped_card(page, card)` through `_do_share`.
10. `src/renar_frontend/i18n/translations.py`: "Your {year} Wrapped", "Preview: January to November", "Full year", "Share", "Top {p}%", "Nothing watched in {year} yet", "{n} of {total}", the card titles, in GL, PT, ES and EO.
11. Locale size snapshot, `ruff`, `metadata` as in item 91.

### Tests
- `tests/test_wrapped_entry.py` (new): hidden on 30 November; "Preview: January to November" on 1 December; "Full year" on 1 January; the year comes from the local clock.
- `tests/test_wrapped_swipe.py` (new): a fast left drag moves forward, a fast right drag moves back; a slow drag does nothing; the first card has no back and the last no forward; a tap in the right third moves forward.
- `tests/test_wrapped_cards.py` (new): each card's text from a fixture payload; the empty-year card; the rank card shows a number and no name.
- `tests/test_share_wrapped.py` (new): the image size; the builder's list of drawn strings never contains the seeded invented username; the pixel check follows `tests/test_share_card_pixels.py`.
- `tests/integration/test_e2e_stats.py` (live backend): a seeded year, Stats shows the card, a swipe reaches card 5, and Share writes a PNG.
- `tests/integration/test_visual_stats.py` (web): the first card and one share image, light and dark; baselines reviewed for private data.
- Android, by hand on the shared emulator with `ANDROID_SERIAL` pinned: swipe through all cards and share one image.

### Docs
- `docs/design-decisions.md`, Stats section: the preview and full dates, and that share images carry no user names. README Features: one line. Changelog: "Added: Wrapped, your year in cards, from 1 December (preview) and 1 January (full year)."

### Done when
- [ ] The entry shows and changes on the right dates; each card swipes and shares; no share image holds a user's name.
- [ ] The web and Android checks pass in both looks.
- [ ] Locale completeness and the suite pass.
- [ ] Ruff, the limits test and the full suite pass.

## 97. Add premium Wrapped extras: card themes and past years

**[Blocking for 1.0]** · Area: Wrapped (frontend half of renar-backend TODO 101)

**Why:** the owner's premium extras for Wrapped: card themes for the share images, and past years' Wrapped. Free users see the latest year only, with the default theme.

**Goal:** premium users pick a card theme for their share images and open any past year's Wrapped. Free users keep the default theme and the latest year; the rest are visible and locked.

### Behaviour
- Four themes, defined in `share_wrapped.py` as `WRAPPED_THEMES` (a `WrappedTheme` dataclass with `key`, `background`, `text`, `accent`):
  - Night (free, the default): background `#15171c`, text `#f2efe6`, accent `#d8b25c`.
  - Paper: background `#f4efe3`, text `#1d1b16`, accent `#8a3b12`.
  - Tyrian: background from `_TYRIAN_PURPLE` in `share_palette.py`, text `#f2efe6`, accent `#e7c9ff`.
  - Amber: background `#1a1206`, text `#fff4dc`, accent `#ffb000`.
- Every theme's text reaches 4.5:1 against its background (design decisions: "Text colours reach 4.5:1 in every theme"); a test computes the ratio.
- Theme picker: the last card of the Wrapped swipe, "Card style", shows four swatch buttons in a row. The selected swatch has a check. Free users see Night selected and the other three dimmed (opacity 0.4) with a lock; a line, "Premium unlocks the other card styles and past Wrapped years.", with `locked_premium_icon()` opens `/premium` when tapped.
- Premium: a tap on a swatch applies it at once and saves it to the account (`set_wrapped_theme`). A failed save puts the old swatch back and shows the error through `make_notifier`. Taps while a save runs are ignored.
- A premium account whose premium lapses gets Night back from the server; the stored choice stays.
- The theme changes the share images only. The in-app cards follow the app's light or dark look, as in item 96.
- Past years: the Stats overview gets a "Past Wrapped" card (below "Your {year} Wrapped") that lists every year with a Wrapped, from `GET /wrapped/years` (renar-backend TODO 101). Free: the latest year opens; older years show dimmed with the lock and the premium line. Premium: every year opens `/wrapped` with `wrapped_ctx` `{"year": Y}`.
- Light and dark for every in-app part of this.

### Out of scope
- The base Wrapped (item 96); a theme chooser outside Wrapped.

### Implementation
1. `src/renar_frontend/share_wrapped.py`: `WRAPPED_THEMES` and `WrappedTheme`; `build_wrapped_card(card, theme)` takes the theme from item 96's builder.
2. `src/renar_frontend/api_client.py`: `wrapped_years()` (GET `/wrapped/years`) and `set_wrapped_theme(theme_key)` (PUT `/wrapped/theme`, premium only). Add them to the snapshot.
3. `src/renar_frontend/views/stats/wrapped_themes.py` (new): `theme_row(page, api, current, on_pick)`, the four swatches and the locked state.
4. `src/renar_frontend/views/stats/wrapped_view.py`: the theme row as the last card; reads the year from `wrapped_ctx`.
5. `src/renar_frontend/views/stats/wrapped_entry.py`: the "Past Wrapped" card with the year rows; locked rows for free users.
6. `src/renar_frontend/views/stats/stats_view.py` `stats_view()`: insert the "Past Wrapped" card.
7. `src/renar_frontend/i18n/translations.py`: "Night", "Paper", "Tyrian", "Amber", "Card style", "Past Wrapped", "Premium unlocks the other card styles and past Wrapped years.", in GL, PT, ES and EO.
8. Locale size snapshot, `ruff`, `metadata` as in item 91.

### Tests
- `tests/test_wrapped_themes.py` (new): every theme's text contrast is at least 4.5:1; a free account can select only Night; a premium tap saves once; a failed save restores the old swatch and shows the error.
- `tests/test_wrapped_past_years.py` (new): a free account opens the latest year and the others are locked; a premium account opens every year; `wrapped_ctx` carries the chosen year.
- `tests/test_share_wrapped.py` (extended): each theme gives a different image and no image holds a username.
- `tests/integration/test_e2e_premium.py` (live backend): a premium account picks Paper and the next share image uses it; a free account gets the locked line.
- `tests/integration/test_visual_stats.py` (web): the theme row and the Past Wrapped card, light and dark; one share image per theme, baselines reviewed.

### Docs
- `docs/design-decisions.md`: the four themes, their contrast values, and which parts are premium. Changelog: "Added (Premium): Wrapped card styles and past years."

### Done when
- [ ] A premium account's chosen style shows on the next share image; a free account sees Night and the locked themes.
- [ ] Every theme passes the 4.5:1 check; the past-years rules hold for free and premium.
- [ ] Locale completeness and the suite pass; both looks are checked.
- [ ] Ruff, the limits test and the full suite pass.
