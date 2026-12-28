<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/09 11:43:55.422000
+ Revised: 	2026/12/28 09:31:11.984575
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
| **17** | **36** |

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
for life; credentials kept by the owner, never in a repository), ads, content rating,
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
   tester mark, imports, deleted accounts' replies), all four dated that day. The home page `landing/index.html` is not published:
   `docs/development.md`, "Publish the website", names everything it waits
   for. Until then `renar.app/` redirects to `/privacy/`.
4. The account is a personal developer account. Done 2026-12-22: the 0.29.1
   AAB, signed with the upload key, was uploaded to the closed test track "Prueba cerrada -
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
   The track still holds 0.29.1, the older app. Once this review is over, not
   during it (a new upload restarts it), upload `renar-<version>.aab` of the
   newest release. `rust/packaging/android/release.py` writes it to
   `rust/dist/` beside the APKs; it isn't on the forges.
5. **Owner:** let renar.app links open the copy installed from Play. Google
   signs that copy with a certificate of its own, and
   `landing/.well-known/assetlinks.json` names only the upload key's.
   - In Play Console open Renar, then in the menu **Protected with Play** →
     **Play Store distribution** → **Go to Play app signing**, or
     **Protected with Play** → **Play Store protection** → **Manage Play app
     signing**. Under **App signing key**, not "Upload key certificate", copy
     the **SHA-256** fingerprint, and each of them if there is more than one
     key (<https://support.google.com/googleplay/android-developer/answer/9842756>).
   - Paste it, in quotes, as another line of `sha256_cert_fingerprints` in
     `landing/.well-known/assetlinks.json`, with a comma after the first. The
     first stays: the downloaded APKs are signed with it.
   - Publish the website again (`docs/development.md`, "Publish the website").
   - Install or update Renar from Play on a phone:
     `adb shell pm get-app-links app.renar` says `verified` for renar.app.
6. Keep 12 or more opted-in testers for 14 days in a row, then apply for
   production access.
7. Keep the upload key safe, as losing it blocks every future update of the
   Play listing. The owner knows where it is.

## 32. Verify in-app updates end to end on a real phone

**[Pending manual review]** · Area: Android updates (`rust/packaging/android/UpdateInstaller.kt`,
`rust/crates/platform/update/src/install/android.rs`)

**Why:** the older app updated itself on a real phone (0.28.0 to 0.29.0, 2026-12-22), and the Rust one on the emulator
(0.31.0 to the signed 0.31.1, 2026-12-27). The Rust app has not done it on a real phone, where Play Protect and the
maker's own installer take part.
**Goal:** a phone on a published Rust build updates itself to the next one.

### Behaviour
- As shipped; this item only checks it.

### Out of scope
- Any code change. A bug found here becomes a new item.
- The Google Play bundle: `rust/packaging/android/release.py` stops when it still asks to install apps.

### Implementation
1. Have the last release on the phone, signed in, with a home-made theme and another language than the phone's.
2. When the next one is published to the server, open Renar, press the update and accept "Install unknown apps" once.
3. Look at the notice, the download, Android's question and the first start, in light and in dark.

### Tests
- None new.

### Docs
- `docs/design-decisions.md`: anything the phone does by itself.

### Done when
- [ ] The phone went from one Rust release to the next from inside the app, and kept the session, the theme and the
      language.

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

**Why:** the app offers only releases signed with the project's key, on Android and Windows, and checks the downloaded file
against that signature (`rust/crates/platform/update/src/signature/`). On 2026-12-27 the signed 0.31.1 was offered to
0.31.0 on the emulator and installed. What is left is the owner's: keeping the keys safe.
**Goal:** the release key and its backup are put away, encrypted and apart from each other.

### Done when
- [ ] The owner says it is done.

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

**[Pending manual review]** · Area: Books (`rust/packaging/android/ScanActivity.kt`, `rust/crates/ui/explore/src/isbn/`,
`rust/crates/ui/book/src/editions.rs`)

**Why:** scanning, typing the ISBN and picking the edition are in the app on Android, and typing it on Windows. The
camera has only read a barcode on the emulator's wall, never a printed book.
**Goal:** a printed book opens with its own edition.

### Behaviour
- As shipped (`docs/user-guide.md`, "Books").

### Out of scope
- Scanning several books in a row.

### Implementation
1. On a real phone: scan a book, use the light, close the camera, and refuse the camera once.

### Tests
- None new.

### Docs
- `docs/user-guide.md` only if the phone behaves differently.

### Done when
- [ ] A printed book opened with the right edition and page count, the light worked, and the camera went off after it.

## 68. Authenticator code at login, and anyone can turn one on

**[Pending manual review]** · Area: Signing in (`rust/crates/ui/auth/src/`, `rust/crates/ui/security/src/`)

**Why:** the code at sign-in, the set-up that admins and moderators have to make, the recovery codes and Profile,
Security are in the app, and `rust/window-tests/journey_guard.py` presses all of it on Windows before every push. An
admin has not signed in with it on a real phone.
**Goal:** the same on a phone, with the code of a real authenticator app.

### Behaviour
- As shipped; this item only checks it.

### Out of scope
- Any code change. A bug found here becomes a new item.

### Implementation
1. Sign in as an admin on a real phone and type the code from the authenticator app; paste one too.
2. Use the same authenticator's code in the admin panel.

### Tests
- None new.

### Docs
- None.

### Done when
- [ ] An admin signed in on a real phone with the code, and the panel took its code too.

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

**[Pending manual review]** · Area: Android release

**Why:** on 2026-12-22, on a Redmi Note 8 Pro with Play Protect on, the in-app update of the older app was stopped with
"Harmful app blocked", and went in with **Install anyway**. The Rust app says beforehand what to press (`ready_text`
in `rust/crates/ui/update/src/wording.rs`, in every language). Google has not been asked to look at the app again. What is
known of the cause is in `docs/design-decisions.md`, "Google Play Protect can block a verified update".
**Goal:** a downloaded Renar and its updates install without that block.

### Behaviour
- Once the appeal is accepted, only Android's own question is left.
- Until then the notice stays.

### Out of scope
- The Google Play copy, and turning Play Protect off on any phone.

### Implementation
1. With the first Rust release that a phone updates to (item 32), see whether the block still comes: the older app's
   likely causes, a bundled Python and its native code, are gone.
2. **Owner:** if it does, send the appeal from
   https://support.google.com/googleplay/android-developer/contact/protectappeals: the package `app.renar`, the
   certificate's SHA-256 (in `landing/.well-known/assetlinks.json`), the release page, and that the app installs only its
   own signed updates after checking them.
3. Read whether Android's developer verification for apps outside Google Play applies to Renar, from when and in which
   countries, and write down what it needs, for the owner to decide.
4. Take the notice out once updates go in without the block.

### Tests
- `rust/crates/ui/update/src/wording.rs` has the notice's; change them with it.

### Docs
- `docs/design-decisions.md`: the answer of the appeal, and the verification's dates.

### Done when
- [ ] A phone with Play Protect on updated without the block, or the appeal is sent and its date written down.
- [ ] What developer verification asks of Renar is written down.

## 93. Add the premium badge showcase and tier progress, with a premium prompt

**[Blocking for 1.0]** · Area: Badges (`rust/crates/ui/stats/src/badges/`)

**Why:** the owner's premium extras for badges: choose which come first on the profile, and see how close every next tier
is. The Badges screen lists what was earned, and only the daily streak says how far the next badge is
(`rust/crates/ui/stats/src/streak/road.rs`). The server has all three routes (`GET /badges/catalog`,
`GET /badges/progress`, `PUT /badges/showcase`), and the app calls none.
**Goal:** premium readers order their badges and see the way to every next tier. The others see the same, dimmed, with
one line about premium.

### Behaviour
- "Your badge showcase", a screen opened from the Badges screen: every earned badge in its saved order, with the "Move
  up" and "Move down" of a list (`rust/crates/ui/lists/src/detail.rs`). Each move is saved at once. One that fails goes
  back and says so.
- The profile shows the first five of the server's order. Today the app sorts them itself (`best_first` and `few` in
  `kinds.rs`), which has to give way to the saved order. Without one, or once premium has ended, the server's
  answer decides.
- The Badges screen also lists the kinds that aren't earned yet. Each row: name, tier, a bar, and "{n} more to {tier}".
  The streak reads "{n} days to the {days}-day badge".
- Without premium: the order and the numbers are dimmed and can't be pressed, and "Premium shows your badge order and how
  close you are to the next one." opens Premium. No dialog. Where the server answers 403, the same line shows.
- When premium ends the saved order stays on the server.

### Out of scope
- The card of a new badge, and Wrapped (items 96 and 97).

### Implementation
1. `rust/crates/platform/api/src/calls/numbers.rs`: the three calls, with their types from `rust/scripts/wire.py`; take
   them out of `WITHOUT_A_CALL` in `rust/crates/platform/api/tests/routes.rs` and out of `_UNUSED` in
   `rust/window-tests/test_window_areas.py`. The server takes at most six badges in the showcase: say how the rest follow.
2. `badges/road.rs` (new): the bar's part, 1 at the top tier, and its words.
3. `badges/showcase.rs` (new) and its `Screen` in `rust/crates/ui/shared/src/nav.rs`.
4. `badges/screen.rs`: the unearned kinds, the bars and the locked look (`LockedRow` in `pieces.rs`).
5. The texts in every language (`rust/scripts/texts.py`).

### Tests
- The way: none, half, the top tier, and a streak that began again. The order: the first and last can't move further, a
  failed save goes back, and the profile follows the saved order.
- `rust/window-tests/`: a premium reader moves a badge and the server holds it; a free one sees the line.

### Docs
- `docs/design-decisions.md`, "Premium gates in the UI are visible but locked"; `docs/user-guide.md`: one line; changelog.

### Done when
- [ ] A premium reader's new order shows on the profile after one move, and a free one sees the dimmed screens.
- [ ] The way is right for a tier, for a streak and after it began again.
- [ ] Every language is complete, both looks were seen, and `scripts/ci.sh rust` passes.

## 94. Save another user's list, with a saved-lists section

**[Blocking for 1.0]** · Area: Lists (`rust/crates/ui/lists/`, `rust/crates/ui/social/`; needs renar-backend TODO 98)

**Why:** a reader only sees their own lists. The list badge of the social set counts lists that others saved, and nobody
can see or keep another's. The server has no public lists yet: renar-backend's item 98 adds them.
**Goal:** a reader opens somebody's public list from their profile, saves it with one button, and finds it under "Saved
lists".

**Decided:** saving is following. The saved list stays in step with its owner's, so there is one button.

### Behaviour
- A list has a "Public" switch in its menu, off at first.
- Somebody's page gets "Lists" after their library: the public ones, with how many titles each has.
- Another's list only opens: no removing, ordering or renaming. Its "Save list" turns into "Saved", with a filled mark,
  and can't be pressed while it is being sent. One's own list has none, and says how many people saved it.
- "Saved lists" on the Lists screen, under one's own: name, owner and count, with "Unsave", which asks nothing. When they
  can't be loaded, one's own still show, with "Try again" for these.
- A list its owner deleted or made private is no longer in what the server sends. One that was open says that it is not
  available any more.
- A row of a list opens the title. Today no list's rows do.

### Out of scope
- Following readers, which exists, and the badge, which is the server's.

### Implementation
1. `rust/crates/platform/api/src/calls/lists.rs`: `GET /users/{id}/lists`, `GET /lists/saved`, `PUT` and `DELETE
   /lists/{id}/save`, and `is_public` in the change of a list; the types from `rust/scripts/wire.py`.
2. `rust/crates/ui/lists/src/detail.rs`: the rows open titles; a list of somebody else's has no tools.
3. `rust/crates/ui/lists/src/saved.rs` (new): the section and the button. `store.rs` keeps the saved ones apart.
4. `rust/crates/ui/social/src/person.rs`: the "Lists" of a reader's page.
5. The texts in every language (`rust/scripts/texts.py`).

### Tests
- One press sends one save, and a failed one gives the button back; another's list has no tools; a list that is gone is
  said; a reader who is blocked shows no lists.
- `rust/window-tests/journey_shelves.py`: a second account's public list is saved and taken out.

### Docs
- `docs/design-decisions.md`: saving is following, and why. `docs/user-guide.md`: a line. Changelog.

### Done when
- [ ] A saved list follows its owner's changes, and one that is gone says so.
- [ ] Every language is complete, both looks were seen, and `scripts/ci.sh rust` passes.

## 95. Record where a title was added from, a list or a review

**[Blocking for 1.0]** · Area: Adding titles (`rust/crates/ui/title/`, `rust/crates/ui/lists/`; needs renar-backend
TODO 99, and item 94 first)

**Why:** the Tastemaker badge counts people who added a title after seeing it in somebody's list or review, and nothing
says where an add came from. The server doesn't take it yet: renar-backend's item 99 adds `added_from` to `POST /media`.
**Goal:** an add made on a page that was opened from a list says which list. Every other add says nothing.

### Behaviour
- The source is where this page was opened from: `{"kind": "list", "id": <list>}`. The same title opened from anywhere
  else later has none.
- Explore, search, the ISBN, Home and the library send none.
- A source the server no longer takes (a list made private meanwhile) never costs the add: it is sent again without one.
- No review sends one yet: the feed (`rust/crates/ui/social/src/feed.rs`) shows what readers did, not their reviews, and
  a title's own page is no source. When a screen shows reviews of other titles, it sends `{"kind": "review", ...}`.

### Out of scope
- The badge itself, and showing the source to anyone.

### Implementation
1. `rust/crates/ui/shared/src/nav.rs`: `Opening` carries the source; the rows of a list (item 94) give it.
2. `NewEntry` in the wire types gets `added_from` (`rust/scripts/wire.py`), left out when there is none.
3. Where the title's page adds: the source of its `Opening`.

### Tests
- From a list the add has the source; from Explore, and on a second visit, it has none; a refused source is sent again
  without.
- `rust/window-tests/journey_shelves.py`: a title added from a saved list, asked of the server's record.

### Docs
- `docs/design-decisions.md`: the rule, and why no review sends one. Changelog.

### Done when
- [ ] An add from a list says so and every other says nothing, seen against a test server.
- [ ] `scripts/ci.sh rust` passes.

## 96. Show Wrapped as swipeable story cards, each shareable as an image

**[Blocking for 1.0]** · Area: Stats (`rust/crates/ui/stats/`, `rust/crates/platform/share/`; needs renar-backend
TODO 101)

**Why:** Renar has no recap of the year. The owner wants one like TV Time's Wrapped: the year in numbers, as cards. The
server will compute and keep each year's (renar-backend's item 101, not built yet); the app shows it.
**Goal:** Stats has "Your {year} Wrapped", whose cards fill the screen, are swiped, and are shared one by one as pictures
that carry nobody else's name.

**Dates (decided):** the first is for 2027. Its preview, January to November, opens on 1 December 2027, and the whole
year on 1 January 2028. The entry shows from 1 December until the next preview.

### Behaviour
- Who gets it: a reader with a watch in at least 10 of the 12 months (the owner, 2026-12-27). It also opens from the
  reader's own All year round badge: "See your {year} Wrapped" on the badge up close, only for a year they may open.
- The entry is above the rows of Stats. Under its name: "Preview: January to November" in December, "Full year" after.
  The year is the device's.
- Cards, in order: (1) year and minutes; (2) episodes, films and books; (3) busiest month; (4) busiest weekday and hour;
  (5) the five series and films with most minutes; (6) genres, in the reader's language; (7) actors by minutes; (8) the
  longest binge and the longest run of days; (9) first and last watch; (10) platforms and screens, as percentages;
  (11) grades: the average, the best new series, and against everybody's; (12) series begun, finished and dropped;
  (13) badges earned; (14) the rank as "Top {p}%" alone.
- A card whose part of the answer is empty is left out. A year with nothing says "Nothing watched in {year} yet".
- Swiping, pressing the right or left third, and the arrow keys go on and back; the first has no back and the last no
  forward. Dots say where one is. The system's bars stay clear, and Back leaves.
- "Share" makes a picture of the card and hands it on as every other. Its maker is given the card's data only, which has
  no other reader's name.
- The screen follows the app's look; the picture has its own colours (item 97 adds a choice).

### Out of scope
- Card styles and past years (item 97).

### Implementation
1. `rust/crates/platform/api/src/calls/numbers.rs`: `GET /wrapped/{year}` and `GET /wrapped/years`, with their types from
   `rust/scripts/wire.py`.
2. `rust/crates/ui/stats/src/wrapped/` (new): the entry and its dates, the cards' words, the swiping (its threshold as in
   `rust/crates/ui/title/src/episode/steps.rs`), and the screen, a `Screen` of its own.
3. `rust/crates/platform/share/src/wrapped_card.rs` (new), beside `grid_card.rs`.
4. `rust/crates/ui/stats/src/badges/detail.rs`: the badge's button.
5. The texts in every language (`rust/scripts/texts.py`).

### Tests
- The entry on 30 November, 1 December and 1 January; a slow drag that goes nowhere; the ends; an empty year; each card's
  words. The picture's texts never hold a made-up name put into the answer.
- `rust/window-tests/`: a year is opened, swiped and shared.
- On a phone: swiped to the end and shared, in light and in dark.

### Docs
- `docs/design-decisions.md`: the dates, and that no picture names anybody. `docs/user-guide.md`: a line. Changelog.

### Done when
- [ ] The entry comes and changes on its days, every card swipes and shares, and no picture has a reader's name.
- [ ] Every language is complete, both looks were seen on Windows and on a phone, and `scripts/ci.sh rust` passes.

## 97. Add premium Wrapped extras: card themes and past years

**[Blocking for 1.0]** · Area: Stats (after item 96; needs renar-backend TODO 101)

**Why:** the owner's premium extras for Wrapped: styles for the pictures, and past years.
**Goal:** premium readers pick the style of their pictures and open any past year. The others keep the first style and
the latest year, and see the rest locked.

### Behaviour
- Four styles:
  - Night (everybody's, the first): ground `#15171c`, text `#f2efe6`, accent `#d8b25c`.
  - Paper: ground `#f4efe3`, text `#1d1b16`, accent `#8a3b12`.
  - Tyrian: ground the purple of `rust/crates/platform/share/src/palette.rs`, text `#f2efe6`, accent `#e7c9ff`.
  - Amber: ground `#1a1206`, text `#fff4dc`, accent `#ffb000`.
- Every text reaches 4.5:1 on its ground; a test measures it.
- "Card style" is Wrapped's last card: four samples, the picked one with a tick. A press picks and saves it at once
  (`PUT /wrapped/theme`), and a failed save goes back and says so. Without premium three are dimmed, with a lock and
  "Premium unlocks the other card styles and past Wrapped years.", which opens Premium.
- When premium ends the server answers Night, and keeps what was picked.
- "Past Wrapped" in Stats lists the years of `GET /wrapped/years`. Without premium only the latest opens.
- The style is the pictures' alone; the screen follows the app's look.

### Out of scope
- Styles for other pictures.

### Implementation
1. `rust/crates/platform/share/src/wrapped_card.rs`: the styles, one list; their keys are the ones the server takes.
2. `rust/crates/platform/api/src/calls/numbers.rs`: `PUT /wrapped/theme`.
3. `rust/crates/ui/stats/src/wrapped/`: the last card and the past years, locked with `LockedRow` (`pieces.rs`).
4. The texts in every language (`rust/scripts/texts.py`).

### Tests
- The contrast of each style; without premium only Night and the latest year; one save per press and a failed one undone;
  a different picture for each style.
- `rust/window-tests/`: a premium reader picks Paper, and the server holds it.

### Docs
- `docs/design-decisions.md`: the styles and what is premium. `docs/user-guide.md`: a line. Changelog.

### Done when
- [ ] The picked style is on the next picture, and without premium the rest is locked.
- [ ] Every language is complete, both looks were seen, and `scripts/ci.sh rust` passes.

## 98. Draw and name the history badges, the book-against-film ones among them

**[Blocking for 1.0]** · Area: Badges (`rust/crates/ui/stats/src/badges/`; goes out before renar-backend TODO 96 awards
them)

**Why:** the server's item 96 will award eight badges the app doesn't know: Long haul, Faithful, The Book Was Better,
Actually the Movie Was Better, Why Not Both?, Big screen, Opening week and World tour. A badge it doesn't know shows its
code as a name, no reason, and the title's poster or a plain medal.
**Goal:** each of them reads and looks as finished as the ones there are.

### Behaviour
- The Book Was Better, Actually the Movie Was Better and Why Not Both? are drawings of our own that nod to the meme, never
  a copy of its picture. The first: a smug open book with a small crown, looking askance at a clapperboard. The second:
  the same drawing turned round, with the crown on the clapperboard. The third: they share one crown.
- Their names keep the joke in each language instead of translating it. The reason names the book, the adaptation and the
  two grades, from what the server says.
- The other five look like the live ones (`art.rs`): the poster of their title in the hexagon, or a drawing when they
  aren't about one, and a sign of their own.
- Long haul and Faithful are about one series; the rest go under "Milestones" (`Kind::of` in `kinds.rs`).

### Out of scope
- Awarding them, and Visionary (renar-backend TODO 97).

### Implementation
1. `rust/crates/ui/stats/src/art/<code>.svg` for each badge that isn't about one title: 100 x 100, filled to the edges,
   nothing that matters in the corners the hexagon cuts nor in the lowest quarter, where the sign is, and no text.
2. `badges/art.rs`: `drawing` and `sign`. `badges/words.rs`: `name` and `sentences`; the book badges' grades need the
   fields renar-backend's item 96 adds.
3. The texts in every language (`rust/scripts/texts.py`).

### Tests
- `badges/words.rs` and `badges/art.rs`: every code has a name, a reason and a sign, and a drawing or a title.
- The drawings looked at at 20, 48 and 128 px, on light and on dark.

### Docs
- Changelog: a line that names them.

### Done when
- [ ] No badge of the server's catalogue falls back to its code or to the medal.
- [ ] The turned one is the same drawing, and the names keep the joke in every language.
- [ ] `scripts/ci.sh rust` passes.

## 100. Show a series' grades as a grid of seasons and episodes

**[Pending manual review]** · Area: A series' page (`rust/crates/ui/title/src/grades.rs`,
`rust/crates/platform/share/src/grid_card.rs`)

**Why:** the grid, its sources and its picture are built and on the changelog of 0.32.0. The owner wanted to see them
before they are released.
**Goal:** the owner has seen them.

### Behaviour
- As built: `docs/design-decisions.md`, "Episode grade grid".

### Out of scope
- IMDb's grades. Its free data is for personal, non-commercial use only
  (https://developer.imdb.com/non-commercial-datasets), which has to be held against Renar's premium plan first. Neither
  IMDb nor Series Graph is scraped.

### Implementation
1. Show the owner the view and the picture, in light and in dark: a short series, one of 30 seasons and one of 100
   episodes, on a phone.

### Tests
- `rust/crates/platform/share/src/grid.rs` and `rust/window-tests/journey_series.py` have them.

### Docs
- None.

### Done when
- [ ] The owner has seen the pictures.

## 101. Share a title through one sheet, with a link that opens it

**[Pending manual review]** · Area: Sharing (`rust/crates/ui/share/`; the page is the server's and renar.app's)

**Why:** the sheet, the link beside the picture and on it, the public page and the opening of links on Android are built.
None of it is live, and a link sent before the page is there leads nowhere.
**Goal:** a link opens the title in Renar where it is installed, and its public page anywhere else.

### Behaviour
- As built: `docs/user-guide.md`, "Sharing".

### Out of scope
- Comments, reviews and Wrapped keep their own pictures; they can use the sheet later.

### Implementation
Each step with the owner's yes, in this order:
1. Update the server, so that `https://api.renar.app/t/<id>` answers.
2. Publish the website (`docs/development.md`, "Publish the website") and open `https://renar.app/t/<id>` in a browser.
3. Release the app. On a phone, `adb shell pm get-app-links app.renar` says `verified` for renar.app.
4. Send a link in a chat, to a phone with Renar and to one without.

### Tests
- `rust/crates/ui/share/src/` and `rust/packaging/tests/test_packaging_links.py` have them.

### Docs
- None.

### Done when
- [ ] The chat shows the poster and the name, a phone without Renar shows the page, and one with it opens the title.
