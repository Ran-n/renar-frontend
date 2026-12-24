<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/23 17:53:40.091221
+ Revised: 	2026/12/24 11:35:35.193854
-->

# Development guide

[README](../README.md) · [User guide](user-guide.md) · **Development guide** · [Design decisions](design-decisions.md) · [The name and the mark](name-and-mark.md) · [Play Store listing](play-store-listing.md)

How to set up, run, build, sign and test the app. New here? Read [Repository layout](#repository-layout), then
[Set up](#set-up).

[Clone](#clone) · [Layout](#repository-layout) · [Set up](#set-up) · [Run](#run) · [Build](#build) · [Release signing](#release-signing) · [Tests](#tests)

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

Test on a phone with the [Flet](https://flet.dev/docs/getting-started/testing-on-android) app,
or build installables with `uv run build` (wraps `flet build` — stamps the app
version and packaged API URL, clears a stale `build/flutter` template on flet
version bumps, patches Flet's boot/loading screen with Renar branding, stages
Flutter extensions before the first pub solve, verifies third-party Python
dependencies are bundled in the output APK, and on Windows re-execs with
`PYTHONUTF8=1` so Unicode status glyphs don't crash the console):

```powershell
uv run build apk --split   # Android, one APK per ABI (arm64-v8a is the one to
                            # ship — the unsplit "universal" APK is much bigger)
uv run build apk --split --tg   # ...and push the arm64 APK to Telegram
# ...and upload all three per-ABI APKs to the backend this build points at, for the in-app Update button;
# the words after --publish are the release notes
uv run build apk --split --publish fixed the crash
uv run build ipa           # iOS (requires macOS)
```

`uv run build` needs the `desktop` extra (`flet[all]`). A plain `uv sync`
removes that extra from the environment, so run `uv sync --extra desktop`
(the [Set up](#set-up) command above) again after every plain `uv sync` before building.

Grab the built APK from `build/apk/renar-<version>-arm64-v8a.apk` (the app version is in the name; each APK has a `.sha1` beside it).

`--publish [notes…]` uploads `build/apk/renar-<version>-<abi>.apk` for each ABI
to `RENAR_BUILD_API_URL`'s `POST <ADMIN_PATH>/app-releases`, with the version from
`pyproject.toml` and the words after the flag as release notes (re-running
is safe: an identical file is reported as already published). It refuses to
start the build unless the target is `apk`, `--split` is given, the four
`RENAR_ANDROID_*` release-signing variables are set (a debug-signed APK can't
update a release-signed install) and that backend's `ADMIN_API_TOKEN` and
`ADMIN_PATH` are in the OS keyring, and the address is https. They differ per server, so they are keyed
by the API host (`api.renar.app`, `api.dev.renar.app`, `127.0.0.1:8000`, …);
set them once per backend with:

```powershell
uv run python -c "import keyring; keyring.set_password('renar-backend-admin', 'api.renar.app:api_token', '<ADMIN_API_TOKEN>')"
uv run python -c "import keyring; keyring.set_password('renar-backend-admin', 'api.renar.app:admin_path', '<ADMIN_PATH>')"
```

For a release, publish the APKs that were already checked on a device rather
than letting `--publish` build new ones: put the three signed split APKs in
`build/apk/` as `renar-<version>-<abi>.apk` and, from that checkout, run

```powershell
uv run python -c "from dotenv import load_dotenv; load_dotenv('.env'); from renar_frontend import launcher; launcher._publish_apks('<notes>', launcher._publish_credentials('apk', ['--split-per-abi']))"
```

which runs the credential checks of `--publish` and its address check (https, or http to
127.0.0.1, ::1 or localhost: a `--publish` build refuses plain http, this path does not build) and
uploads without rebuilding,
then confirm `GET /app-releases/latest?platform=android-arm64-v8a` names the
version with the file's size.

Deploy the backend release first, then publish here: the in-app Update
button installs the new app on phones at once, and an app that calls routes
the server doesn't have yet (for 0.29.0: a watch's `screen` and platform, refused as an unknown field by an older server; for 0.28.0: `/catalog/*` and the authenticator
routes) breaks for everyone who updated.

The admin path is required, not defaulted to `/admin`: on a server that
renamed it, `/admin` is a honeypot that permanently bans the caller's IP.

A server whose admin path is behind Cloudflare Access (prod, once it is
set up) also needs an Access service token, or Cloudflare stops the upload
before the server sees it. Store its two halves the same way; they are
optional, and must be set both or neither:

```powershell
uv run python -c "import keyring; keyring.set_password('renar-backend-admin', 'api.renar.app:cf_access_client_id', '<id>')"
uv run python -c "import keyring; keyring.set_password('renar-backend-admin', 'api.renar.app:cf_access_client_secret', '<secret>')"
```

When they are set, every upload sends them as the `CF-Access-Client-Id` and
`CF-Access-Client-Secret` headers. If Access refuses the upload (token
missing or expired; it lasts one year), the command stops with "Cloudflare
Access blocked the upload".

Always build through `uv run build`, never `flet build` directly. Flet's
template ships its boot and startup screens disabled, and it is `uv run
build` that turns them on and brands them — *after* `flet build` returns,
rebuilding once more so the change lands. An APK built with a bare `flet
build apk` shows a blank screen for the whole pre-Python phase, which is
easy to misread as a broken splash. `--arch arm64` is also broken upstream
for Android (it writes an ABI name the NDK rejects); `--split` is the
supported way to get a per-ABI APK. See [design-decisions.md](design-decisions.md)
("Startup-screen changes are verified by measuring a real cold start") for
the rest of the traps in this area and how to verify a change on-device.

When testing on a phone, set `RENAR_API_URL` to your PC's LAN IP and add that
origin to the backend's `CORS_ORIGINS`.

Android builds get `--build-number` (Android's versionCode) worked out from
the version: major × 10000 + minor × 100 + patch, so 0.25.2 is 2502 and
1.0.0 is 10000; `--split` adds Flutter's 1000/2000/4000 per ABI. A minor or
patch of 100 or more stops the build, and a `--build-number` you pass wins.

Every build ends by searching its output, zips inside zips included, for
this machine's user folder name (Python keeps each module's source path in
its compiled code, Flutter the project's path). A hit stops the command
before `--publish` and `--tg`, naming up to five files. To build clean, work
from a copy of the project outside your user folder and set
`RENAR_BUILD_TMP` in `.env` to a folder outside it too: the build runs with
`TMP` and `TEMP` pointing there. Local path dependencies count too
(`flutter_packages/flet_apk_installer` records its source path in
`direct_url.json`), so they must sit in that copy, not under your user
folder.

## Release signing

The app installs an update only when it carries this project's release
signature: a `.minisig` in [minisign](https://jedisct1.github.io/minisign/)'s
format whose trusted comment names the version, the APK's file name and its
BLAKE3 hash (`src/renar_frontend/update_signature.py`). `--publish` signs each
APK with the signing key and sends the signature with it; it refuses to
start without the key. The two release public keys (also in the README,
"Check that a download is genuine"), signing key first:

```
RWSIa71sHn8EtiXMgSVRaGSxfGtC4dkmPVisavQM8dYLSgWMn2oZ2QIQ
RWTOaPFAcNjqH0p5utQGKexqnkoc9SlN3AmvkRCV/BjbDAcbFCNhXykG
```

Check a downloaded APK by hand with
`minisign -Vm renar-<version>-<abi>.apk -P <key>` (the `.minisig` next to
it), or with `uv run renar-sign verify <apk>` from the release's checkout.

The Windows, Linux and macOS portable zips (`renar-<version>-<target>-portable.zip`,
with its `.b3` and `.minisig`; published with releases once TODO 75 ships) are
checked the same way with the same keys:
`minisign -Vm renar-<version>-<target>-portable.zip -P <key>`. The in-app
updater (Settings › Updates) fetches the newest release from GitHub or
GitLab and checks the `.minisig` statement before it downloads. After the
download it checks the zip's BLAKE3 hash against the `.b3` file and the
signature, and only then installs. Desktop builds bundle BLAKE3 (`blake3`, listed per desktop
target in `pyproject.toml`); a build without it refuses to download and says so.

The signing key lives encrypted to the owner's GPG key at
`~/.release-keys/renar-frontend-release-signing.key.gpg` (a copy in the
owner's KeePass); the backup key only in KeePass. To sign by hand:

```bash
gpg --batch -q -d ~/.release-keys/renar-frontend-release-signing.key.gpg | uv run renar-sign sign - <apk>...
keepassxc-cli show -s -a Password <db> "renar-frontend release signing" | uv run renar-sign sign - <apk>...
```

## Publish the legal pages

`renar.app` is the Cloudflare Pages project `renar-site`. It serves only the four legal pages, and `/` redirects to
`/privacy/`; the marketing page in `landing/index.html` isn't published, because its footer still says
`[CONTACT EMAIL]`. A deploy replaces the whole site, so copy just those pages, from the release's tag, into an
empty folder:

```bash
mkdir -p <folder>/assets
cd landing
cp -r --parents privacy terms es/privacy es/terms <folder>/
cp assets/favicon.png <folder>/assets/
printf '/ /privacy/ 302\n' > <folder>/_redirects
npx wrangler pages deploy <folder> --project-name renar-site --branch main
```

Publish them once the server release they describe is live, then check the "Last updated" date on all four: a page can
show its old text for a few seconds.

## Tests

`scripts/ci.sh` must pass before a push to `master`. On the maintainer's PC a git
pre-push hook runs it on the pushed commit, in a clean clone, and refuses the push
if it fails. No forge runs it.

```bash
bash scripts/ci.sh         # format, lint and the default test run
bash scripts/ci.sh full    # before a release: every group below too (needs a sibling renar-backend and the network)
```

The default test run alone:

```powershell
uv run pytest
```

Covers the pure modules: locale-table completeness, the status-label and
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
