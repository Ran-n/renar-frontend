<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/07/07 13:28:52.220753
+ Revised: 	2026/12/23 17:56:56.331665
-->

# Renar Frontend

Flet app (desktop, web and mobile) for Renar — your personal media tracker (films, TV shows and books).

Requires the [backend](../renar-backend) running (default `http://127.0.0.1:8000`).

## Features

- **Library** — watch status, per-episode season tracking with checkboxes,
  favorites, posters, search and type filters; see and change when you
  watched an episode, a film or a rewatch, and where (a streaming service,
  the cinema, TV, a disc, a file)
- **Explore** — TMDB trending/popular feeds and search for films/shows, and Open Library books (Books tab), one-tap add
- **Books** — track reading by page, pick your edition (or type or scan its ISBN), and see the films and series made from a book
- **Social** — activity feed, find & follow users, view their profiles/libraries,
  comments with likes on every title
- **Blocking and reporting** — block another user from their profile, comment
  or review (neither of you sees the other's content any more; undo it from
  Profile → Blocked users), and report comments, reviews and profiles to the
  moderators
- **Ratings** — grade shows/films 1-100, rate individual episodes; shows get a
  combined score (average of your overall grade and your episode average)
- **Upcoming** — countdowns to next episodes and film premieres of tracked
  titles, with an independent premium-customizable accent color for each of
  the four countdown-pill tiers (today/tomorrow, this week, later, past)
- **Home** — "continue watching" screen: a featured hero card for the most
  recent in-progress title (backdrop art, two-ring progress badge for
  season + series progress) and a compact list of everything else in progress;
  progress-style setting (rings / capsule bar / percent chips) and its
  season/series accent colors live on their own screen, with a live full-size
  preview and a distinct radio-dot mark per style so browsing options never
  writes anything by itself; Upcoming's per-tier countdown-pill colors and
  Library's per-status colors live on a separate tabbed screen
- **Stats** — TV Time-style watch time overview with drill-down detail pages:
  recent activity + streaks + weekday breakdown, full genre breakdown, full
  rating distribution, most-watched shows ranking, and a leaderboard (ranking
  by watch time and other metrics; premium unlocks rank badge on the overview)
- **Badges** — earned by watching (new episodes on the day, binges, premieres, finales, a daily streak), on your profile, with a card when you earn one
- **Notifications** — bell with unread badge; alerts when tracked shows air new episodes
- **Import** — bring your history over from a TV Time GDPR export zip
- **Premium** — avatar ring color and username color pickers, verified-badge
  request flow, custom posters/backdrops (TMDB alternate or upload) and
  custom episode stills (TMDB alternate) on owned library entries; progress
  ring accent colors for the Home screen; independent accent colors for each
  Upcoming countdown-pill tier; per-status library card accent colors; every
  color picker takes a palette swatch or a typed hex code; episode label
  style picker (free `1×05`, premium `S01E05` /
  localized / verbose); free accounts see every control dimmed and locked with
  a link to the premium page, the backend is the actual enforcement
- **Account** — persistent login across restarts (token stored in the OS
  keystore on mobile, Windows Credential Manager on Windows), profile editing with avatar,
  background image, theme selection, language selection, change password,
  an optional authenticator code at login (Profile › Security; required for
  admins, set up at their next login, with recovery codes shown once),
  delete account; GDPR Art. 20 **personal data export** (request + poll +
  download as a zip — available to every account, premium only affects queue
  priority)
- **Registration** — Cloudflare Turnstile captcha (in the app on web and
  mobile; on desktop, which has no WebView, it opens in the system browser);
  email confirmation code step after
  account creation, with resend and email-correction support; while a
  username is typed, a line under it says whether it is **Available** or
  **Taken** (any case or look-alike spelling counts), or why the server
  would refuse it
- **Localization** — English, Galego, Português, Español, Esperanto
- **Updates** — the sideloaded Android app tells you when a new version is
  out; Profile → App version → **Update** downloads it, checks it and opens
  Android's install screen (Play Store installs update through Play). Play
  signs its copy with Google's key, so a phone can't switch between the
  Play copy and a downloaded APK without uninstalling first, which erases
  Renar's data on that phone.
  Windows, Linux and macOS copies check GitHub and GitLab from Settings ›
  Updates and prove the new portable zip signed; a Windows copy then
  replaces its own folder (Linux and macOS installs: TODO 79; releases carry
  the zips once TODO 75 ships, until then the check says there is no build
  for this system yet)
- **Onboarding** — a one-time welcome tour shown after first login/registration,
  gated server-side (`has_seen_welcome`) so it doesn't reappear on other devices
- **About Renar** — in-app page (Profile → About) covering the name's
  etymology, the spiral-mark's meaning, and the brand palette; available in
  every supported language
- **About (Profile → About)** — the build you run, the author and contact,
  Breren's mark, the license (PayBack License (PBL) v2.1) with its full text, and the
  license notices of every bundled third-party package, offline

## Setup (uses [uv](https://docs.astral.sh/uv/))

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

## Mobile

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
(the Setup command above) again after every plain `uv sync` before building.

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

### Release signing

The app installs an update only when it carries this project's release
signature: a `.minisig` in [minisign](https://jedisct1.github.io/minisign/)'s
format whose trusted comment names the version, the APK's file name and its
BLAKE3 hash (`src/renar_frontend/update_signature.py`). `--publish` signs each
APK with the signing key and sends the signature with it; it refuses to
start without the key. The two release public keys, signing key first:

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

Always build through `uv run build`, never `flet build` directly. Flet's
template ships its boot and startup screens disabled, and it is `uv run
build` that turns them on and brands them — *after* `flet build` returns,
rebuilding once more so the change lands. An APK built with a bare `flet
build apk` shows a blank screen for the whole pre-Python phase, which is
easy to misread as a broken splash. `--arch arm64` is also broken upstream
for Android (it writes an ABI name the NDK rejects); `--split` is the
supported way to get a per-ABI APK. See `docs/design-decisions.md`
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

## Tests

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

## Docs

See [docs/design-decisions.md](docs/design-decisions.md) for the reasoning
behind lazy list loading, the poster caching strategy, app startup order,
navigation, localization and premium/badge design,
[docs/name-and-mark.md](docs/name-and-mark.md) for what the name and the spiral
mark mean, and [TODO.md](TODO.md) for the work that blocks 1.0 and
[BACKLOG.md](BACKLOG.md) for ideas not yet scheduled.

## License

[PayBack License (PBL) v2.1](LICENSE)
