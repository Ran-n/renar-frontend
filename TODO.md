<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/09 11:43:55.422000
+ Revised: 	2026/12/27 15:59:11.248896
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
| **17** | **57** |

Next item number: 102

## Index

- [25. Finish the Play Console setup and start the closed test](#25-finish-the-play-console-setup-and-start-the-closed-test)
- [32. Verify in-app updates end to end on a real phone](#32-verify-in-app-updates-end-to-end-on-a-real-phone)
- [44. Confirm sign-up on a real phone](#44-confirm-sign-up-on-a-real-phone)
- [54. Check a release signature before installing an APK update](#54-check-a-release-signature-before-installing-an-apk-update)
- [60. Paint signed-in screens with their theme's background, as the boot screen does](#60-paint-signed-in-screens-with-their-themes-background-as-the-boot-screen-does)
- [67. Scan a book's barcode to add the exact edition](#67-scan-a-books-barcode-to-add-the-exact-edition)
- [68. Authenticator code at login, and anyone can turn one on](#68-authenticator-code-at-login-and-anyone-can-turn-one-on)
- [74. See an all-users Windows copy update through the administrator prompt](#74-see-an-all-users-windows-copy-update-through-the-administrator-prompt)
- [88. Get the APK update past Google Play Protect](#88-get-the-apk-update-past-google-play-protect)
- [93. Add the premium badge showcase and tier progress, with a premium prompt](#93-add-the-premium-badge-showcase-and-tier-progress-with-a-premium-prompt)
- [94. Save another user's list, with a saved-lists section](#94-save-another-users-list-with-a-saved-lists-section)
- [95. Record where a title was added from, a list or a review](#95-record-where-a-title-was-added-from-a-list-or-a-review)
- [96. Show Wrapped as swipeable story cards, each shareable as an image](#96-show-wrapped-as-swipeable-story-cards-each-shareable-as-an-image)
- [97. Add premium Wrapped extras: card themes and past years](#97-add-premium-wrapped-extras-card-themes-and-past-years)
- [98. Draw and name the history badges, the book-against-film ones among them](#98-draw-and-name-the-history-badges-the-book-against-film-ones-among-them)
- [100. Show a series' grades as a grid of seasons and episodes](#100-show-a-series-grades-as-a-grid-of-seasons-and-episodes)
- [101. Share a title through one sheet, with a link that opens it](#101-share-a-title-through-one-sheet-with-a-link-that-opens-it)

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
policy (<https://renar.app/privacy/>), reviewer login (premium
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
   `/terms/`, `/es/privacy/`, `/es/terms/`) and prod runs the backend they
   describe. Published again on 2026-12-23 with backend 0.32.0 (badges, the
   tester mark, imports, deleted accounts' replies), all four dated that day. The home page `landing/index.html` was left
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
   The track still holds 0.29.1. Upload the 0.30.0 AAB from the v0.30.0
   release once this review is over, not during it: a new upload restarts it.
   0.30.0 is the first version that shows testers their sailboat.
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
   (see `docs/development.md` "Build") once the dev `.env` has an `ADMIN_API_TOKEN`.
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

## 54. Check a release signature before installing an APK update

**[Pending manual review]**

**Copies for the backup (2026-12-02):** every renar key still waiting for KeePass is also in `~/Desktop/claudeshareme/renar-release-keys/` (admin, backend and frontend minisign keys, the admin keystore and its `.pass.gpg`). After saving them in KeePass, delete that folder as well (`shred -u ~/Desktop/claudeshareme/renar-release-keys/*`, then remove the folder).

**Done:** the app offers only releases signed with the project's key, on Android and Windows, and checks the downloaded
file against that signature (`rust/crates/platform/update/src/signature/`, with tests for a missing, a changed and a
stranger's signature). The server stores the signature and hands it out. On 2026-12-27 the signed 0.31.1 was offered to
0.31.0 on the emulator and installed.

**Left, for the owner:** save `~/.release-keys/renar-frontend-release-signing.key` and `…-backup.key` in KeePass, then say
so; then both plain files are shredded (`shred -u -z -n 3 <file>`), keeping the `.gpg`.

### Done when
- [ ] The keys are in KeePass and the plain copies are gone.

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
- `docs/user-guide.md`: scanning books. Developer docs: the new plugin package and how it's built.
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
- `docs/user-guide.md` (sign-in). Changelog: "Login asks for your authenticator code when you have one; admins
  must set one up".

### Done when
- [ ] Signing in as an admin on a real phone asks for the code, and the panel's code works there. (Emulator 2026-12-13
      ticked: an admin without an authenticator gets the set-up screen with the key, the code turns it on, ten recovery
      codes show once, then the app opens; with it on, a wrong code is refused and the correct one signs in. Profile →
      Security ticked 2026-12-13 for a user account: turn on, ten recovery codes once, new codes after a current
      code, turn off after a current code.)
- [ ] All locales are complete; the full suite and the rendered tests pass.

## 74. See an all-users Windows copy update through the administrator prompt

**[Pending manual review]** · Area: Windows updater (`rust/crates/platform/update/src/install/windows/`)

**Why:** a copy installed for all users asks Windows for administrator rights before it updates. The code and its tests
are there, but nobody has answered that prompt on a real update yet; only a person can.
**Goal:** the prompt accepted installs the new version, and refused leaves the old one running.

### Behaviour
- Accepted: Renar closes, the installer runs without a window and the new version opens.
- Refused: Renar stays open and says that the update needs administrator rights.

### Out of scope
- The portable zip, which never updates itself.

### Implementation
1. Install a published version with `renar-<version>-windows-x86_64-setup.exe` for all users.
2. When a newer one is out, press the update in Profile and refuse the prompt; press again and accept it.
3. Fix what doesn't match.

### Tests
- `rust/crates/platform/update/src/install/windows/` has them; add one for anything fixed.

### Docs
- None, unless something is fixed.

### Done when
- [ ] Both answers were given on a real Windows and did what is written above.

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

## 93. Add the premium badge showcase and tier progress, with a premium prompt

**[Blocking for 1.0]** · Area: Badges (frontend half of renar-backend TODO 96)

**Why:** the owner's premium extras for badges: choose which badges come first on the profile, and see how close every next tier is. Free users see the badges (item 91) but not how to get the next one.

**Goal:** premium users reorder their badges and see progress toward every next tier, including the next daily-streak milestone. Free users see the same screens dimmed, with a clear premium line.

### Behaviour
- Showcase at `/profile/showcase` (new `views/profile/badge_showcase_view.py`), reached from the Badges row of Profile. It lists every earned badge in its saved order. "Move up" and "Move down" (existing keys, as the list screen uses them in `views/library/lists_view.py`) reorder; each move saves at once, with no Save button. The first row's "Move up" and the last row's "Move down" are greyed out.
- A failed save puts the order back and shows the error through `make_notifier` (`views/ui.py`). A second move while a save runs is ignored (latest click wins).
- The profile shows its best five (`few` in `rust/crates/ui/stats/src/badges/kinds.rs`); with a saved order it shows the first five of that instead. The server returns the order it wants shown, including the default order once premium has lapsed; the app renders what it gets.
- Progress on the Badges screen (`rust/crates/ui/stats/src/badges/screen.rs`), which today lists the earned ones. Every badge kind is listed, earned or not. Each row: name, current tier, a `ft.ProgressBar` fraction, and the text "{n} more to {tier}" (for example "13 more to silver"). Streak milestones read "{n} days to the {days}-day badge", and after a reset the count returns from 0 toward the next milestone.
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
- Who gets it: a reader with a watch in at least 10 of the 12 months (the owner, 2026-12-27). It opens from Stats, and also from the badge All year round: that one needs all 12 months, so whoever has it has that year's Wrapped. The badge up close gets a "See your {year} Wrapped" button, on the reader's own badge only (Wrapped is private), and only for a year that has a Wrapped they may open.
- Stats overview (`views/stats/stats_view.py`, `stats_view()`): a card above the first `nav_link_row` titled "Your {year} Wrapped". Its subtitle is "Preview: January to November" in December and "Full year" from 1 January. Hidden before the first Wrapped exists.
- The year is the viewer's local year (the device clock, `api.client_utc_offset()`). On web the clock is the server's until backlog B68 (browser offset) is done, so a web visitor may see the year on the server's clock; this is stated in the release notes.
- Data: `GET /wrapped/{year}` (renar-backend TODO 101), on `page.run_thread`, with `loading_row(page)` while it loads and `failure_with_retry` on failure.
- Cards, in order: (1) year and total minutes watched; (2) episodes, films and books; (3) busiest month; (4) busiest weekday and hour; (5) top five shows and films by minutes; (6) top genres (in the reader's language, `Words::genre`); (7) top actors by minutes of their titles; (8) longest binge and longest streak of days; (9) first and last watch of the year; (10) platforms as percentages and screens (phone, TV, cinema); (11) ratings: the average, the highest-rated new show, and against the community's; (12) new, finished and dropped shows; (13) badges earned in the year; (14) rank as "Top {p}%" only, no names.
- A year with nothing watched shows one card: "Nothing watched in {year} yet".
- Swipe: a horizontal drag (`ft.GestureDetector` `on_horizontal_drag_end`) moves forward or back, using the same velocity threshold as `on_swipe_end` in `views/title/episode_nav.py`. A tap in the right or left third moves forward or back (mouse and web). The first card has no back, the last no forward. A dot row shows position, "{n} of {total}".
- Full screen: route `/wrapped`, a back button (`back_button` in `views/ui.py`), and the safe area kept clear of the system bars.
- Share: each card has a "Share" button. It renders a PNG (`share_wrapped.py`, new, with the PIL helpers in `share_canvas.py`) and hands it to the share sheet through a new `share_wrapped_card(page, card)` in `share.py`, beside `share_title_card`. The file is written with `share_files._new_card_path("wrapped")`.
- No other user's name on any image: the builder takes only the card's data, which the server sends without user fields for other people, and it never receives a username. Rank is the number only.
- Light and dark: the full-screen view follows the app's look; the share image uses its own colours (item 97 adds the choice; this item ships the default).

### Out of scope
- Card themes and past years (item 97).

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
- `docs/design-decisions.md`, Stats section: the preview and full dates, and that share images carry no user names. `docs/user-guide.md`: one line. Changelog: "Added: Wrapped, your year in cards, from 1 December (preview) and 1 January (full year)."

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

## 98. Draw and name the history badges, the book-against-film ones among them

**[Blocking for 1.0]** · Area: Badges (frontend half of renar-backend TODO 96)

**Why:** the shelf, the badge screen and the card exist (`badges.py`, `branding/badge_art.py`, `views/profile/badge_shelf.py`), but the badges renar-backend item 96 adds (Long haul, Faithful, The Book Was Better, Actually the Movie Was Better, Why Not Both?, Big screen, Opening week, World tour) have no name, reason or drawing in the app: they would show their code in words and a plain medal.
**Goal:** each of them reads and looks as finished as the live badges.

### Behaviour
- The Book Was Better, Actually the Movie Was Better and Why Not Both? are original drawings that refer to the meme, never a copied meme image. The Book Was Better: a smug open book wearing a small crown, side-eyeing a film clapperboard. Actually the Movie Was Better: the same drawing flipped, the clapperboard wears the crown. Why Not Both?: they share one crown.
- Their names keep the joke in every language, not a literal rendering. The reason names the book, the adaptation and the two grades, from the server's facts.
- The other five look like the live ones (`rust/crates/ui/stats/src/badges/art.rs`): the poster of their title in the hexagon, or a drawing when they aren't about one, and a sign of their own.

### Implementation
1. `src/renar_frontend/assets/award_<code>.svg`, one per badge not about one title (100 x 100, filled to the edges, nothing that matters in the corners the hexagon cuts nor in the lowest quarter, where the sign is; no text), and the code in `DRAWN` (`branding/badge_art.py`).
2. `src/renar_frontend/badges.py`: `NAMES` and `_REASONS`; the grades of the book badges need the fields item 96 adds to the answer.
3. `src/renar_frontend/i18n/translations.py`: every new name and sentence in GL, PT, ES and EO, then the locale size snapshot.

### Tests
- `tests/test_badges.py`: each name and reason, translated in every table. `tests/test_badge_shelf.py` already checks that every drawing exists.
- The drawings looked at by eye at 20, 48 and 128 px, on a light and a dark background.

### Docs
- Changelog: one line naming the new badges.

### Done when
- [ ] No badge of the backend's catalog falls back to the medal or to its code.
- [ ] The flipped twin is the same drawing, and the names keep the joke in every language.
- [ ] Ruff, the limits test and the full suite pass.

## 100. Show a series' grades as a grid of seasons and episodes

**[Blocking for 1.0]** · Area: Title page (Rust app only, `rust/`, branch `rust-slice`)

**Why:** the owner wants the whole of a series at a glance, as Series Graph (seriesgraph.com) draws it, with Renar's own colours. Renar has part of it, but hidden: the season header's grid button only shares an image, with a row per season ("Episode grade grid" in `docs/design-decisions.md`).
**Done on 2026-12-27** (branch `combined-1-0`): the view, the sources and the image. Renar has no rule that hides
episodes the reader hasn't seen, so nothing is hidden. Left: the owner sees the pictures; then this item goes.

**Goal:** a view in the app, easy to find from the series' page, with a column per season and a row per episode, each cell coloured by its grade; and the same grid as one image to share.

### Behaviour
- The view opens from the series' page, from a button people see without opening a season.
- Seasons are columns and episodes are rows, in the view and in the image. The season numbers and the episode numbers stay in sight while it scrolls. It works on a phone with many seasons (30) and with very long ones (100 episodes).
- The reader picks whose grades it shows: Mine (only for a series of their library), Renar's (at first) or Metagrades: the mean of the sources that grade the episode, one vote per source, without the reader's own.
- The sources are one list in one place. A new one is one entry there, and the metagrades take it in by themselves.
- A cell without a grade stays empty. When most are empty, the view offers to change to the metagrades; it never changes by itself.
- A cell opens its episode.
- Grades and names of episodes the reader hasn't seen are hidden wherever Renar hides them elsewhere, by the same rule.
- The grade is written in the cell, so colour is never the only sign. It is readable in every theme, light and dark.
- "Share" opens the share sheet on the same grid as one image, with the source it shows.

### Out of scope
- IMDb's grades. Its free data is for personal, non-commercial use only (https://developer.imdb.com/non-commercial-datasets), which has to be checked against Renar's premium plan first. Neither IMDb nor Series Graph is scraped.
- The Flet app, which only gets fixes.

### Implementation
1. `rust/crates/ui/title/src/share.rs`: `GradeSource` becomes the list of sources with the metagrades, used by the view and the image.
2. A new screen in `rust/crates/ui/title/src/`, opened from the series' page. Seasons load four at a time, as today.
3. `rust/crates/platform/share/src/grid_card.rs` and `grid.rs`: seasons as columns; the cell's size comes from the longest season and the number of seasons.
4. The texts in every language (`rust/scripts/texts.py`).

### Tests
- The metagrades with none, one and several sources, and with a new source added to the list.
- The offer to change to the metagrades: at most half empty, more than half empty, and the metagrades just as empty.
- The image with 1 and 30 seasons, and with 1 and 100 episodes; an unseen episode where spoilers are hidden.

### Docs
- `docs/design-decisions.md`, "Episode grade grid": the new layout, the sources and how to add one. `docs/user-guide.md`: one line. Changelog: one line.

### Done when
- [ ] The view is found from the series' page without a hint, and works on a phone with 30 seasons and with 100 episodes.
- [ ] The owner has seen pictures of the view and of the image, light and dark, before it is released.
- [ ] The lint and the full suite pass.

## 101. Share a title through one sheet, with a link that opens it

**[Blocking for 1.0]** · Area: Sharing (Rust app only, `rust/`, branch `rust-slice`; the page needs the server and renar.app)

**Why:** sharing sends one image, always with the header picture, and nothing leads back to Renar. The owner wants to choose what is sent without making sharing slower, and a link so that people find Renar.
**Done on 2026-12-27** (branch `combined-1-0`; the page on renar-backend's branch `title-page`): the sheet and what it
remembers, the card without the header, the address on the picture and beside it, the public page, the website's two
files (`landing/_redirects`, `landing/.well-known/assetlinks.json`) and, on Android, links opening the app. Nothing of it
is live. Left, in this order, each with the owner's yes:
1. Update the server, so that `https://api.renar.app/t/<id>` answers.
2. Publish the website (`docs/development.md`, "Publish the website") and open `https://renar.app/t/<id>` in a browser.
3. Release the app; on a phone, `adb shell pm get-app-links app.renar` says `verified` for renar.app, and a link sent in a
   chat shows the poster and opens the title.

**Goal:** Share opens one small sheet, set as the last time, so one more tap sends it; and the link opens the title for anyone.

### Behaviour
- The sheet shows a preview and: Picture (Poster, With header, None), Link to Renar (on at first), Title in (the app's language, Original, More), and the Share button. The first time it is Poster, with the link, in the app's language.
- It remembers the choices on the device. A language picked under More is for that time only.
- None with the link off can't be shared: turning one off then turns the other on.
- With Renar installed the link opens the title in the app. Without it, a public page anyone can see without an account shows the poster, the description and a button to get Renar. Chats show the poster and the name as the link's preview.
- Where an app takes the picture without the text, the link is also on the picture as a short address.
- The page says nothing about who shared it.

### Out of scope
- Comments, reviews and Wrapped keep their own images; they can use the sheet later.

### Implementation
1. The three steps above.

### Tests
- What is remembered and what isn't; the sheet's rules; the card with and without header; the title in each language, and without a translation.
- The page: an unknown title, a removed one, a book, a film and a series, and a title with markup in its name.
- A link opened with and without the app, on the test phone.

### Docs
- `docs/design-decisions.md`: why one sheet that remembers, and why a public page. `docs/user-guide.md`: a short section. Changelog.

### Done when
- [ ] Sharing as the last time takes two taps.
- [ ] A link sent to a phone without Renar shows the title, and one with Renar opens it in the app.
- [ ] The lint and the full suite pass, and the owner agreed to publish the page.
