<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/23 17:53:40.091221
+ Revised: 	2026/12/29 15:35:25.506225
-->

# Development guide

[README](../README.md) · [User guide](user-guide.md) · **Development guide** · [Design decisions](design-decisions.md) · [The name and the mark](name-and-mark.md) · [Play Store listing](play-store-listing.md)

How to set up, run, build, sign and test the app. New here? Read [Repository layout](#repository-layout), then
[Set up](#set-up).

[Clone](#clone) · [Layout](#repository-layout) · [Set up](#set-up) · [Run](#run) · [Build](#build) · [Release signing](#release-signing) · [Releasing](#releasing) · [Tests](#tests)

## Clone

| Forge | HTTPS | SSH |
|---|---|---|
| GitHub | `https://github.com/Ran-n/renar-frontend.git` | `git@github.com:Ran-n/renar-frontend.git` |
| GitLab | `https://gitlab.com/Ran-n/renar-frontend.git` | `git@gitlab.com:Ran-n/renar-frontend.git` |

The app needs a [Renar server](https://github.com/Ran-n/renar-backend) to talk to, and the browser tests start one from
a sibling folder named `renar-backend`, so clone both side by side.

## Repository layout

| Path | What it is |
|---|---|
| `src/renar_frontend/` | The app: `main.py` (start and navigation), `api_client.py` (every call to the server), `launcher.py` (the `app`, `web` and `build` commands) |
| `src/renar_frontend/views/` | The screens, one folder per area |
| `src/renar_frontend/branding/`, `i18n/`, `update/` | Themes and the animated mark; the five languages; the desktop updater |
| `src/renar_frontend/assets/` | Icons, fonts and pictures shipped with the app |
| `rust/` | The app in Rust (Dioxus): a Cargo workspace. `crates/app/renar` is the program, `crates/ui/*` the screens, `crates/platform/*` what touches the system, `crates/model/*` the data |
| `rust/Cargo.toml` | The one place the app's version is written (`[workspace.package] version`) |
| `rust/packaging/android/` | The Android side: the Kotlin files, `build.py` (a test APK) and `release.py` (the release files) |
| `rust/packaging/windows/` | The Windows release files: `portable.py` (the zip) and `build_installer.py` with `renar.iss` (the installer); `try_installs.py` installs and uninstalls it, on GitHub's runners only |
| `rust/packaging/` | What both share: `stamps.py` (version, build numbers, the server, what is compiled in), `release_env.py` (no build-machine paths, the right server), `release_files.py` (checksums, signatures), `release_notes.py`, `publish_forges.py` with `forge_state.py`, `publish_backend.py` |
| `rust/dist/` | Where release files are written (not in git) |
| `scripts/ci.sh` | Every check, for the pre-push hook and for GitHub |
| `.github/workflows/` | `ci.yml` (pull requests) and `release.yml` (a tag builds the Windows files, tries the installer and drafts the release) |
| `flutter_packages/` | The app's own Flutter extensions: APK installer, barcode scanner, splash theme, launcher icon |
| `landing/` | The website at renar.app, legal pages included |
| `branding-tools/` | The scripts that draw the mark, the icons and the README's screenshots |
| `tests/` | Unit tests; `integration/` drives the real app in a browser, `rendered/` in a desktop window |
| `docs/` | These documents |
| `assets/renar-mark.svg` | The Renar mark in the README, light and dark in one file |
| `assets/screenshots/` | The README's screenshots, written by `branding-tools/readme_screenshots.py` |
| `assets/breren-logo.svg` | Breren's original logo (README footer) |
| `assets/badges/` | The README's badges (shields.io, see the README's credits) |

## Set up

```powershell
uv sync --extra desktop
cp .env.example .env   # adjust RENAR_FRONTEND_PORT / RENAR_API_URL
```

`RENAR_BUILD_API_URL` is a separate setting for packaged builds (APK, Windows,
Linux, macOS, iOS, web): `uv run build` stamps it into the app since packaged
builds have no runtime `.env`. It must be an `https://` address; `uv run build`
refuses any other, so a copy can never be built against a plain-http backend.

`FLET_MAX_UPLOAD_SIZE` (bytes) caps what a browser can upload to `uv run web`
(profile pictures, imports); keep it set on any public server.

`FLET_SERVER_IP` controls which interface `uv run web` binds to (default
`0.0.0.0`; set to `127.0.0.1` when running behind a reverse proxy).

`RENAR_TRUSTED_PROXIES` (IP addresses or CIDR ranges, comma-separated; default `127.0.0.1,::1`) names the
proxies whose `CF-Connecting-IP` or `X-Forwarded-For` tells the web server's abuse guard which visitor a
request came from. Such a header is believed only from one of them, so a client reaching the server directly
cannot claim another address. Cloudflare Tunnel sends `CF-Connecting-IP` for each visitor, so it needs nothing
more. Any other proxy, one on this machine included, must drop a visitor's `CF-Connecting-IP` and set
`X-Forwarded-For` to the visitor's address itself; otherwise a visitor can claim an exempt address or another
visitor's. A proxy on another machine must also be listed here.
A blank value trusts no proxy; a bad entry is logged at ERROR and skipped. `uv run web` (uvicorn) also reads
`X-Forwarded-For` from the addresses in `FORWARDED_ALLOW_IPS` (default `127.0.0.1,::1`); keep the two lists
in step.

`FLET_SECRET_KEY` signs `uv run web` upload URLs; unset or blank, each process picks a
random key, which is all a single server needs.

`RENAR_STALL_LOG` names a file the UI watchdog appends every event-loop stall
to as a JSON line; unset, stalls only go to the log. The responsiveness
integration tests use it to enforce their budget.

## Run

```powershell
# Desktop window
uv run app

# Web browser (own guarded FastAPI/uvicorn server, not the flet CLI's — see
# RENAR_ABUSE_GUARD_ENABLED and friends in .env.example)
uv run web

# Point at a different backend (or set RENAR_API_URL in .env)
$env:RENAR_API_URL = "http://192.168.0.50:8000"; uv run app
```

Both entry points read the port from `RENAR_FRONTEND_PORT` (default `8550`,
set via `.env` or the real environment); pass `--port`/`-p` to override.

## Build

The app needs [Rust](https://rustup.rs) (the workspace's `rust-version` or newer), the Dioxus CLI at the `dioxus`
crate's version, and for Android the SDK (build-tools, an NDK) and a JDK:

```sh
cargo install dioxus-cli --version 0.7.10 --locked
rustup target add aarch64-linux-android x86_64-linux-android
```

The packaging scripts are Python and use the repository's own environment (`uv sync`); run them from the repository's
root with `uv run python rust/packaging/...`.

**Run it from source** (a window on this computer):

```sh
cd rust
RENAR_API_URL=http://127.0.0.1:8000 cargo run -p renar-rust --features desktop
```

`RENAR_API_URL` is read when the app is compiled, not when it starts. A release build refuses any address that isn't
`https://`. A copy built for this computer's own server is a trial: its window is called "Renar trial", and it keeps
its settings in `%LOCALAPPDATA%\Renar trial` and its session under `renar-trial/`, apart from the installed app's.

**The log:** a Windows release writes `renar.log` in `%LOCALAPPDATA%\Renar` (1 MB, and the one before it in
`renar.old.log`), crashes included. While another program holds either file it grows to 4 MB at most. `LOG_LEVEL=debug` tells more. Other builds write to the terminal, and Android to its own log.

**A test APK** for one CPU, signed with Android's debug key, under its own id (`app.renar.rust`) so it installs
beside the released app:

```sh
uv run python rust/packaging/android/build.py --target aarch64-linux-android
```

### What a release build has compiled in

Every release file is built by a script that sets these, and the app reads them with `option_env!`
(`rust/packaging/stamps.py`):

| Variable at build time | From | What it is |
|---|---|---|
| `RENAR_API_URL` | `PRODUCTION` in `stamps.py` | The server. A trial (`--trial`) takes another `https://` one from `RENAR_BUILD_API_URL`; a release stops when that names any other |
| `RENAR_BUILD_CHANNEL` | the script | `apk`, `aab` or `windows`; a build without it was built from source |
| `RENAR_RELEASE_TARGET` | the script | Which release file is this copy's own: `android-<abi>`, `android-aab`, `windows-x86_64` |
| `RENAR_BUILD_ID` | `git rev-parse --short HEAD` | The commit, shown beside the version in Profile |

The version is the workspace's, in `rust/Cargo.toml`; nothing else holds it. `uv run python rust/packaging/stamps.py
version` prints it.

### Android

```sh
export RENAR_ANDROID_KEYSTORE_PATH=<the upload keystore>   RENAR_ANDROID_KEY_ALIAS=<its alias>
export RENAR_ANDROID_KEYSTORE_PASSWORD=...                 RENAR_ANDROID_KEY_PASSWORD=...
export RENAR_RELEASE_KEY=<the release signing key, .gpg>
uv run python rust/packaging/android/release.py
```

writes into `rust/dist/`, each with its `.b3`, and each APK with its `.minisig` (the bundle is Google Play's: it
goes to no release page and no installed app fetches it, so it carries no release signature):

| File | CPUs | Build number for 0.31.0 |
|---|---|---|
| `renar-<version>-arm64-v8a.apk` | 64-bit ARM, nearly every phone | 5100 |
| `renar-<version>-x86_64.apk` | emulators | 7100 |
| `renar-<version>-universal.apk` | both | 3100 |
| `renar-<version>.aab` | both, for Google Play | 3100 |

They install over the released app because three things are the released app's own:

- **the id**, `app.renar`. `Dioxus.toml` still says `app.renar.rust`, for test builds; the release script writes the
  id into dx's Gradle project.
- **the upload key**, under the same four `RENAR_ANDROID_*` variables the Flet build read (`--keystore` and
  `--key-alias` work too; the passwords only come from the environment). The build stops when an APK comes out signed with a
  certificate that `landing/.well-known/assetlinks.json` doesn't name, which is the released app's.
  `--expect-certificate <sha256>` (or `RENAR_ANDROID_CERT_SHA256`) names another one, and checks a trial too.
- **the build number**, which goes on from the Flet releases': major × 10000 + minor × 100 + patch (0.30.0 is 3000),
  plus 2000 for arm64-v8a and 4000 for x86_64, as Flutter's split builds added them (1000 was 32-bit ARM's, which
  Dioxus doesn't build for). A minor or
  patch of 100 or more stops the build, and so does a version whose number isn't above 3000. The universal APK and the
  bundle take no offset, as before, so the universal APK doesn't install over a per-CPU one of a nearby version: the
  app's own updater always fetches its CPU's file.

dx builds one CPU at a time, so the script runs it four times (each of the two CPUs for the `apk` channel and for the `aab`
one) and Gradle four, once per file. The bundle is a build of its own because Google Play forbids an app to update itself: its
libraries are stamped `aab`, and its manifest loses `REQUEST_INSTALL_PACKAGES` if it has it; the script reads the built
bundle and stops if the permission is still there. Before a file is signed it is searched, nested zips included, for
this machine's home folder and user name, and a hit stops the build (`rust/packaging/release_env.py`; the compiler
is told to write neutral paths, and what Dioxus still leaves in the library is overwritten). Every program in it must
also hold the server's address.

`--trial` is for trying the build: no release signature, any version, and the server that `RENAR_BUILD_API_URL` names. A keystore made for the trial stands in for
the upload key:

```sh
keytool -genkeypair -keystore trial.jks -storetype PKCS12 -alias upload -keyalg RSA -keysize 2048 -validity 2 \
  -storepass trial-pass -keypass trial-pass -dname "CN=Renar trial"
```

Never run it beside another Gradle build of the same project: the build ends by stopping its own Gradle daemon.

### Windows

```sh
uv run python rust/packaging/windows/portable.py            # --unsigned: signed later; --trial: also for another server
uv run python rust/packaging/windows/build_installer.py --exe rust/target/dx/renar-rust/release/windows/app/renar-rust.exe
```

write into `rust/dist/`, each with its `.b3` and `.minisig` and both around the same program:

- **The installer**, `renar-<version>-windows-x86_64-setup.exe` (Inno Setup 6: `winget install JRSoftware.InnoSetup`).
  It installs for all users, or for the current one when asked, with a Start menu entry and an uninstaller. Never change
  its `AppId` (`renar.iss`): Windows matches every later upgrade on it. For all users and outside Program Files, it lets
  only administrators write in the folder.
- **The portable zip**, `renar-<version>-windows-x86_64-portable.zip`: `renar-frontend.exe` and `LICENSE.txt` at its root;
  unpack it anywhere and open the program, which keeps the file name the Flet releases gave it, so shortcuts still work.
  The same input always gives the same zip.

Both draw with Windows' own WebView2, which Windows 11 has and Windows 10 gets through Windows Update. The installer and
the app say so when it is missing, and offer Microsoft's page.

An installed copy updates itself: it downloads the next installer, checks its signature, and "Update and restart" runs
it without a window and opens the new version. A copy for all users asks Windows for administrator rights first and
checks the file again with them. A note left before the installer starts lets the old version say, at its next start,
that the new one was not installed. A portable copy only says that there is a new version and where to get it.

`portable.py --old-updater-copy` also writes `renar-<version>-windows-x64-portable.zip`, the same bytes under the name the
Flet copies' own updater (0.28.0 to 0.30.0) asks a release for. No release has carried it yet, so those copies say there
is no build for their system. See "Releasing" before turning it on.

### What an update from the Flet app keeps

The first start takes over what the Flet program left, once, and only when the new app has no settings of its own
(`rust/crates/platform/settings/src/flet*`):

- **Android:** the settings (`FlutterSharedPreferences.xml`) and the saved session, which the old app's plugin kept
  encrypted with a key in Android's keystore. The old files and the key are deleted once the session is in the new
  vault. If it can't be read, the app opens at sign-in, and tries again at the next two starts unless somebody signs in
  meanwhile; what is left of it is deleted once the app has a session of its own. Settings that are there and can't be read are left for the next
  start, and nothing is written or deleted meanwhile.
- **Windows:** the settings (`%APPDATA%\Breren\Renar\shared_preferences.json`, the keys starting `renar.`) and the
  session (`flutter_secure_storage.dat` beside it, which Windows decrypts for the same user), which goes into Windows
  Credential Manager, with the same tries. Both old files stay, because the old program is still on the disk and can be opened. The new
  program's own settings are `%LOCALAPPDATA%\Renar\settings.json`; a damaged file is kept once beside it, as
  `settings.damaged.json`.

## Release signing

The app installs an update only when it carries this project's release
signature: a `.minisig` in [minisign](https://jedisct1.github.io/minisign/)'s
format whose trusted comment names the version, the APK's file name and its
BLAKE3 hash (`rust/crates/platform/update/src/signature`). The two release public keys (also in the README,
"Check that a download is genuine"), signing key first:

```
RWSIa71sHn8EtiXMgSVRaGSxfGtC4dkmPVisavQM8dYLSgWMn2oZ2QIQ
RWTOaPFAcNjqH0p5utQGKexqnkoc9SlN3AmvkRCV/BjbDAcbFCNhXykG
```

Check a downloaded APK by hand with
`minisign -Vm renar-<version>-<abi>.apk -P <key>` (the `.minisig` next to
it), or with `cargo run -q -p renar-sign -- verify <apk>` in `rust/`, from the release's checkout.

The Windows files (`renar-<version>-windows-x86_64-setup.exe` and `-portable.zip`) are checked the same way with the same
keys. On Windows the app looks for the newest release on GitHub or GitLab and checks the `.minisig` statement before it
downloads; after the download it checks the file against the statement and the signature, and only then runs it.

The signing key is kept encrypted, and the backup key apart from it.
`rust/packaging/release_files.py` writes the `.b3` and, with the signing key, the `.minisig` of each file, then checks
each against the keys built into the app. It never looks for the key: `--key`, `--release-key` on the build scripts, or
`RENAR_RELEASE_KEY` names the GPG-encrypted file, which is decrypted straight into the signing tool and never written
anywhere. The tool is the workspace's `renar-sign`; `RENAR_SIGN_TOOL` names another command line.

```bash
uv run python rust/packaging/release_files.py --key <signing key .gpg> rust/dist/renar-<version>-arm64-v8a.apk
gpg --batch -q -d <signing key .gpg> | cargo run -q --release -p renar-sign -- sign - <file>...
cargo run -q -p renar-sign -- verify <file>...
```

Neither the signing key nor the upload key ever goes to GitHub, GitLab or any other machine.

## Releasing

1. Run every test group (`bash scripts/ci.sh full`), raise the version in `rust/Cargo.toml`
   (`cargo set-version --workspace --bump <level>`, in `rust/`), promote `[Unreleased]` in `CHANGELOG.md`, commit that
   alone as `[R] bump version`.
2. Install each file as a user would, on a phone that has the last release and on Windows, and look at it: the icon
   everywhere, the start from cold in light and dark, the update keeping the session and the settings.
3. To try the installer before the tag, push the branch and run `gh workflow run release.yml --ref master`. It builds the
   Windows files and installs them on GitHub's own machine, over the released 0.31.1 (`OLD` in the workflow) and out
   again, for one user and for all. The tag does the same and drafts nothing when it fails.
4. Tag `vX.Y.Z` and push the branch and the tag to both forges. The pre-push hook runs `scripts/ci.sh` on the commit
   first. The addresses work whatever a clone calls its remotes:

```sh
git push git@github.com:Ran-n/renar-frontend.git master vX.Y.Z
git push git@gitlab.com:Ran-n/renar-frontend.git master vX.Y.Z
```

5. GitHub's `release.yml` refuses a tag that isn't the workspace version or has no CHANGELOG section, builds the
   Windows installer and zip, checks their `.b3` with a pinned `b3sum`, attests the build, tries the installer, and drafts
   the release "Renar X.Y.Z". GitLab runs nothing.
6. On the maintainer's PC, from the tag's checkout. None of this reaches anybody:

```sh
uv run python rust/packaging/publish_forges.py fetch     # the draft's Windows files, checked against their .b3 and attestation
uv run python rust/packaging/publish_forges.py sign      # their .minisig
uv run python rust/packaging/android/release.py          # the three APKs, signed twice, and the bundle; stops on a wrong certificate
uv run python rust/packaging/publish_forges.py check     # 5 files, each with a .b3 and a .minisig that hold, for the right server
```

7. Deploy the server's own release, if this app needs it, and see that it answers. Every step after this one hands the
   app to people, and an app that calls routes the server doesn't have breaks for them.
8. Publish, in this order:

| Step | Whom it reaches |
|---|---|
| [The website](#publish-the-website), with the web version | Whoever uses Renar in a browser, and readers of the legal pages. Android reads its file about links when the app is installed or updated, so it goes before the app |
| `uv run python rust/packaging/publish_forges.py github` | Installed Windows copies, within the hour (0.31 within a day; they ask GitHub and GitLab), and whoever downloads from the release page |
| `uv run python rust/packaging/publish_forges.py gitlab` | The same, where GitHub doesn't answer |
| `uv run python rust/packaging/publish_backend.py` ([below](#publish-to-the-server)) | Installed Android phones, at once |
| `renar-<version>.aab` uploaded to Google Play | Whoever installed from Play |

Every signature is checked again before anything is sent. `github` and `gitlab` can be run again after an upload that was
cut off: they send what is missing, and on GitHub also replace what came broken or from an older build, while the release
is a draft. A published release is never changed. `--dry-run` asks the forges what they have and prints the commands that
would change something.

| Runs on | File | Made by |
|---|---|---|
| GitHub, `windows-latest` | `renar-<v>-windows-x86_64-setup.exe`, `renar-<v>-windows-x86_64-portable.zip` | `rust/packaging/windows/build_installer.py`, `portable.py` |
| The maintainer's PC | `renar-<v>-<abi>.apk` ×2, `renar-<v>-universal.apk` (and `renar-<v>.aab`, for Google Play only) | `rust/packaging/android/release.py` |

**The Flet copies on Windows.** Turning on `--old-updater-copy` (in `release.yml`, with `FILES: "6"`) makes every
0.28.0 to 0.30.0 Windows copy offer the update. Their updater unpacks the zip beside their folder, swaps the folders and
starts `renar-frontend.exe`. That path was only ever tried by hand on two builds, never from a real release, and not
at all for a copy under `C:\Program Files`; try it on a copy of 0.30.0 with a draft's files before publishing a
release that carries the copy. Without it those copies are updated by hand, as until now, best with the installer: a portable copy doesn't update itself.

### Publish to the server

Installed phones ask the server, not the forges: `GET /app-releases/latest?platform=android-<abi>`. So a release
reaches them only when its two per-CPU APKs are uploaded there, each with the text of its `.minisig`:

```sh
export RENAR_BUILD_API_URL=https://<the server>
uv run python rust/packaging/publish_backend.py --notes "what changed, as the app shows it"
```

It takes `rust/dist/renar-<version>-<abi>.apk` as they were built and checked on a device, and builds nothing. Running
it again is safe: the same file is reported as already published. Then confirm
`GET /app-releases/latest?platform=android-arm64-v8a` names the version with the file's size.

The server's `ADMIN_API_TOKEN` and `ADMIN_PATH` come from the system's credential store, keyed by the server's host,
and are stored once per server with `uv run python -c "import keyring; keyring.set_password('renar-backend-admin',
'<host>:api_token', '<ADMIN_API_TOKEN>')"` and the same for `<host>:admin_path`. A server behind Cloudflare Access also
needs `<host>:cf_access_client_id` and `<host>:cf_access_client_secret`, both or neither. The admin path has no default: on a server that renamed it,
`/admin` permanently bans the caller. The address must be `https://` (plain http only to this computer).

This comes after the server's own release and the forges ("Releasing", steps 7 and 8). The two APKs' signatures are
checked again before either is sent.

## Publish the website

`renar.app` is the Cloudflare Pages project `renar-site`. It serves the web version of the app at its root, the four
legal pages, the address of a shared title (`/t/<id>`, which goes to the server's page of it) and the file that lets
Android open those addresses in the app. **A deploy replaces the whole site**, so the app and the pages always go out
together, from the release's tag:

```bash
cd rust
uv run python packaging/web/build.py            # writes dist/web/, for https://api.renar.app
npx wrangler pages deploy dist/web --project-name renar-site --branch main
```

Publish after **every release**, and after a change to the legal pages, once the server release they need is live; then
check the "Last updated" date on all four: a page can show its old text for a few seconds. The server must list
`https://renar.app` in `CORS_ORIGINS`, or the web version can't read its answers.

The web version has the app's screens, with what a browser does differently: it keeps the session and the settings in
the site's storage (signed in until signing out), downloads a share picture or a copy of the data instead of opening a
share sheet or a save dialog, has no barcode camera and no updater, and draws share pictures with Poppins alone, so a
title in a script Poppins doesn't write is left out of the picture. To try it on this computer:

```bash
cd rust
RENAR_BUILD_API_URL=http://127.0.0.1:8000 uv run python packaging/web/build.py --trial
uv run python packaging/web/serve.py dist/web   # http://localhost:8550, which the server must list in CORS_ORIGINS
```

`landing/.well-known/assetlinks.json` names the app and the certificate its APKs are signed with
(`apksigner verify --print-certs <apk>`). `python rust/packaging/android/links.py <sha256>...` prints
it: give it every certificate, that of the downloaded APKs first. Google Play
signs with certificates of its own, and without them links open the browser for whoever installed from Play. The file has
the three that Play Console showed on 2026-12-29 (the present one, its post-quantum one and the one before); if Google
changes its key, `TODO.md`, item 25, says where they are shown. Android reads the file when the app is installed or updated; on
a phone, `adb shell pm get-app-links app.renar` says whether it accepted it (`verified`).

### What the home page waits for

`landing/index.html` isn't published. Before it can be, it needs:

- **What only the owner can give:** the contact address (`[CONTACT EMAIL]`), the price of Premium (`[PREMIUM PRICE]`,
  with "pricing not finalized" under it), and the three figures of "Early days" (`[X]` testers, titles and episodes), or
  that part taken out.
- **Links that lead somewhere:** "Get Renar" and "Download" go to the page itself, and both stores say "Soon", while the
  Android and Windows downloads are on the release page. Google Play's needs the listing to be public.
- **What Renar is today:** books and Windows aren't mentioned, "Movies and shows" is all over the page, and "Early days"
  speaks of a closed test alone.
- **Renar's own mark:** the bar and the footer draw a fox, with a line about one, instead of the spiral
  ([The name and the mark](name-and-mark.md)).
- **Its picture for chats:** `og:image` has to be a whole address (`https://renar.app/assets/og-image-icon.png`).
- **An address:** the root of `renar.app` is the web version of the app, so the home page needs a path of its own, or
  to take the root back.

Its fonts, Manrope and Instrument Serif, come from `landing/assets/fonts/`, so it asks no other site for anything.

## Tests

`scripts/ci.sh` must pass before a push to `master` or of a version tag. On the maintainer's PC a git pre-push hook runs
it on the pushed commit, in a clean clone, and refuses the push if it fails. GitHub runs its Rust job for pull requests
and when started by hand (`gh workflow run ci.yml --ref <branch>`); GitLab runs nothing.

```bash
bash scripts/ci.sh          # the Flet app's format, lint and default tests; on Windows, the Rust app too
bash scripts/ci.sh rust     # the Rust app alone: format, clippy (desktop, Android and web), tests, cargo audit, window tests
bash scripts/ci.sh python   # the Python side alone, the packaging scripts' tests included
bash scripts/ci.sh full     # before a release: every group below too (needs a sibling renar-backend and the network)
```

The packaging scripts' own tests are `rust/packaging/tests/` (numbers, names, the notes, what may be uploaded where);
the default `uv run pytest` finds them. Installing for real is only tried on GitHub's runners ("Releasing", step 3). The Rust tests run with `cargo test --workspace --features renar-rust/desktop`
in `rust/`; the test of the Windows take-over encrypts a made-up session with Windows itself and writes nothing to
Credential Manager.

The window tests (`rust/window-tests/`, marker `window`, Windows only) start the real program against a test server and
press everything in it, as a reader does. Run them alone with `uv run pytest -m window rust/window-tests`, or one area
with `-k series`; they take about a minute once both programs are built. They need:

- a `renar-backend` checkout with `rust/crates/tools/contract-server`, beside this repository or named in
  `RENAR_BACKEND_DIR`. The tests build it as it stands and start it, so it has to be as new as what the app shows: an
  older one has no streak, say, and its button is then missed. It plays the catalogues itself, so nothing leaves this
  computer;
- PostgreSQL on this computer, where the server makes a schema for the run and removes it at the end.

An area is a `journey_<area>.py` with a `play`, listed in `AREAS` in `window_run.py`; four play at once, each with its
own program, folder, account and recording proxy. After every step the program must still run, its output must tell of
no panic, and its page of no error; what was saved is asked of the server. The last tests say what was left out, counting only the writes the server took: a new
write in `platform/api/src/calls/` or a new `Screen` fails the check until a journey reaches it, or `UNSENT`/`UNSEEN` in
`test_window_areas.py` says why none can. A failure tells the last steps and leaves a picture of the page in
`rust/target/window-tests/`. `RENAR_SHOW_TEST_WINDOW=1` shows the windows, which otherwise stay out of sight.

`RENAR_WINDOW_TESTS=web` plays the same areas on the web version instead, in Playwright's Chromium, against a build
served on port 8550.

`uv run pytest` alone covers the pure modules: locale-table completeness, the status-label and
verb mappings, `ApiClient`'s result-cache, URL-building and request/response
wiring (cross-module with `httpx.MockTransport`), the web server's anti-abuse
guard, home-view layout math, lazy-list grid padding, library-view filter
helpers, rating-arc geometry and score banding, rewatch tally shapes, stats
formatting, `ui.py` hex-color and email-confirm state helpers,
welcome-view spotlight alignment, and navigation helpers. Screens are
exercised by the rendered and visual groups below. That default run also includes
the `property` (hypothesis-driven `is_future_episode` / `_tmdb_resize`
invariants) and `snapshot` (locale table sizes and `ApiClient` method surface)
marker suites; everything that spins up a real process (a sibling
`renar-backend` checkout, a headless browser) or hits the network is gated
behind its own marker:

```powershell
uv run pytest -m integration        # ApiClient against a live renar-backend
uv run pytest -m ui                 # Playwright driving the real Flet web canvas
                                     # (includes the full register/search/add/rate/sign-out
                                     # journey, tests/integration/test_e2e_journey.py, against
                                     # the fake catalog: no TMDB key or network needed)
uv run pytest -m smoke              # fastest post-boot sanity check
uv run pytest -m regression         # curated critical-path subset
uv run pytest -m contract           # ApiClient vs. the backend's OpenAPI schema
uv run pytest -m visual             # screenshot diff against a checked-in baseline
uv run pytest -m security           # bandit (SAST) + pip-audit (needs network)
uv run pytest -m desktop tests/rendered  # Windows only: the updater screens in a hidden app window, against reviewed PNGs
```

The visual tests (`-m visual`) compare every screen in a light and a dark look with its baseline in
`tests/integration/visual_baselines/` (`<screen>_dark.png`, `<screen>_light.png`). To add a screen, describe it as a
`Screen` in the module of its area (`tests/integration/test_visual_*.py`, see `visual_support.py`), then record it with
`UPDATE_SNAPSHOTS=1 uv run pytest -m visual <module>` and look at every PNG it writes, in both looks, before committing.

The README's screenshots are taken from a made-up account at the size of a phone. Its posters are film artwork, so they
are kept out of the repository: `RENAR_README_POSTERS` names the folder that has them (the names are in the test), and
without it the test is skipped. Take them and write `assets/screenshots/` with:

```sh
# one look at a time: Stats ranks an account among the others of its run
uv run pytest -m visual tests/integration/test_visual_readme.py -k dark    # writes <poster folder>/captures/
uv run pytest -m visual tests/integration/test_visual_readme.py -k light
uv run python branding-tools/readme_screenshots.py
```

The rendered desktop tests (`tests/rendered`, marker `desktop`, Windows only) start the real app
in a Flet window against throwaway data, with the update server replaced by an in-process fake, and compare its updater
screens (Settings › Updates for each state, the banner, the "not installed" notice) with reviewed PNGs in
`tests/rendered/baselines/`, light and dark. The window is nearly transparent rather than hidden (see
`docs/design-decisions.md`); `RENAR_SHOW_TEST_WINDOW=1` shows it as it runs. A missing baseline fails the test. To
refresh them after an intended change, run `UPDATE_SNAPSHOTS=1 uv run pytest -m desktop tests/rendered`, then look at
every PNG it writes before committing it.

Every `ui` test also fails if the app's interface was held up for more than a
second while it ran, and `tests/integration/test_e2e_responsiveness.py` holds
the busiest paths of a 120-title library to 400 ms. A test whose page stops
answering is ended and fails after 10 minutes; a test long by design asks
for more with `@pytest.mark.page_deadline(seconds)` (the web-memory test takes
1800). Run each group in its own command, as above: one run that mixes the
unit tests with `ui` or `visual` (for example `-m "not security"`) breaks
hundreds of unit tests with "asyncio.run() cannot be called from a running
event loop", because Playwright's loop stays open across the run. To see what holds the
interface up while running the app yourself, set `RENAR_STALL_LOG` to a file
path: each hold of 250 ms or more is appended there (and always logged as a
warning) with what the app was doing.
