#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.788958
Revised: 2026/12/23 18:37:16.903676

`uv run app` / `uv run web` / `uv run build` — wrap `flet run` / `flet build`.

The flet CLI only takes the port via -p/--port (it ignores
FLET_SERVER_PORT and pyproject, and picks a random free port
without the flag), so this entry point bridges
RENAR_FRONTEND_PORT -> --port. Extra flet run args pass
through, e.g.: uv run app --web
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B42 lands.

import base64
import html
import io
import logging
import os
import platform
import re
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urlparse

from dotenv import find_dotenv, load_dotenv

from renar_frontend.build_paths import files_with_name, leak_message, neutral_temp
from renar_frontend.helper_interpreter import ship_helper_interpreter
from renar_frontend.local_port import configured_port
from renar_frontend.release_channels import server_address_allowed
from renar_frontend.release_sign import decrypt_signing_key, published_apk_name, signature_text, signing_key_problem
from renar_frontend.update.target import target_for_build

_log = logging.getLogger(__name__)


def _remove_tree(path: Path) -> None:
    """Delete a build folder. A folder that can't be removed is logged, not
    ignored silently: a stale tree left behind is the kind of thing that ships
    old code, so the log must say so. It doesn't stop the build."""
    if not path.exists():
        return
    try:
        shutil.rmtree(path)
    except OSError:
        _log.warning("could not remove %s — a stale copy may be used", path, exc_info=True)


_BUILD_PLATFORM_DIRS = {"Windows": "windows", "Darwin": "macos", "Linux": "linux"}
_FLET_VERSION_STAMP = Path("build") / ".flet_build_version"


def _clear_stale_build_output() -> None:
    # flet_desktop always prefers a binary under build/<platform>/ over its own
    # client cache (undocumented, no flet-run flag to disable it), so a build/
    # left over from a one-off `flet build` run silently shadows every later
    # `flet run` with old code instead of the current dev server. `flet run`
    # is dev-mode only — a real packaged build/run cycle is a separate manual
    # step — so it's always safe to clear this before starting.
    platform_dir = _BUILD_PLATFORM_DIRS.get(platform.system())
    if platform_dir:
        _remove_tree(Path.cwd() / "build" / platform_dir)


def _clear_stale_flutter_template() -> None:
    # build/flutter is a checkout of Flet's Flutter bootstrap template,
    # cached across builds keyed by nothing but its own presence — a flet
    # version bump doesn't invalidate it. That leaves old and new Gradle
    # templates (different AGP/Kotlin versions) coexisting in the same
    # directory, which broke `flet build apk` after the 0.28->0.85 migration
    # (a plugin's build.gradle.kts called a Kotlin Gradle Plugin API the
    # stale cached template's older KGP didn't have). Stamp the flet version
    # that last regenerated build/flutter, and wipe it whenever that
    # version changes so the template is always rebuilt fresh for the flet
    # version actually in use.
    import flet.version

    current = flet.version.flet_version
    stamped = _FLET_VERSION_STAMP.read_text().strip() if _FLET_VERSION_STAMP.exists() else None
    if stamped == current:
        return
    _remove_tree(Path.cwd() / "build" / "flutter")
    _remove_tree(Path.cwd() / "build" / ".hash")
    _FLET_VERSION_STAMP.parent.mkdir(exist_ok=True)
    _FLET_VERSION_STAMP.write_text(current)


def _clear_package_hash() -> None:
    # flet build's packaging step skips reinstalling Python dependencies
    # (`--skip-site-packages`) whenever build/.hash/package still matches the
    # current pip args — and that file only gets wiped by
    # _clear_stale_flutter_template() on a flet version bump, never on a
    # plain pyproject.toml dependency edit. Concretely: adding
    # `certifi>=2025.6.15` to project.dependencies (flet-dev/flet#5376
    # workaround, see pyproject.toml) didn't actually reach the shipped APK
    # until this was added — the stale hash kept short-circuiting the
    # reinstall, so certifi was pinned in source but never present in
    # build/apk/*.apk, and the app crashed on device with
    # `ModuleNotFoundError: No module named 'certifi'` despite a "fresh"
    # rebuild. Clearing this one small file unconditionally forces a real
    # pip resolve/install every build (cheap: a handful of pure-Python
    # deps) instead of trusting a cache that can silently go stale.
    (Path.cwd() / "build" / ".hash" / "package").unlink(missing_ok=True)


def _stage_flutter_extensions() -> None:
    """Make Flet's installed Flutter extensions available before its first
    ``dart pub get``.

    Flet 0.85 writes path dependencies such as ``flet_webview`` into the
    initial generated pubspec, but copies those packages from the Python
    environment only *after* that first pub solve. A completely fresh
    ``build/.hash`` therefore fails before Flet reaches its own copy step.
    Stage the small, already-installed extension directory up front so a
    clean build is genuinely buildable in one invocation.
    """
    destination = Path.cwd() / "build" / "flutter-packages"
    # The Windows console re-exec can be driven by the uv-managed interpreter
    # rather than the project's venv, so sys.prefix alone is not dependable.
    # sys.path does include the active environment's site-packages in both
    # cases; search every such ``flutter`` directory and merge its packages.
    sources = {Path(sys.prefix) / "Lib" / "site-packages" / "flutter"}
    sources.update(Path(path) / "flutter" for path in sys.path if path)
    for source in sources:
        if not source.is_dir():
            continue
        for extension in source.iterdir():
            if (extension / "pubspec.yaml").is_file():
                shutil.copytree(extension, destination / extension.name, dirs_exist_ok=True)


def _clear_app_pycache() -> None:
    # flet build zips tool.flet.app.path verbatim into app.zip, __pycache__
    # included. A .pyc compiled before a source edit still has the old
    # constants folded into its bytecode, and the packaged runtime's mtime
    # check doesn't reliably invalidate it after zip extraction on-device —
    # so a stale .pyc can silently ship instead of the edited .py (e.g. an
    # old _version.py bytecode overriding a bumped version string).
    app_dir = Path(__file__).resolve().parent
    for pycache in app_dir.rglob("__pycache__"):
        _remove_tree(pycache)


def _stamp_app_version() -> None:
    # flet build packages only the app dir (tool.flet.app.path) plus
    # pip-installed dependencies: on device there is neither dist metadata
    # for renar-frontend nor a pyproject.toml, so both of
    # api_client.frontend_version()'s dev-side sources come up empty.
    # Freeze the version into the packaged sources instead.
    with Path("pyproject.toml").open("rb") as f:
        version = tomllib.load(f)["project"]["version"]
    stamp = Path(__file__).resolve().parent / "_version.py"
    stamp.write_text(f'version = "{version}"\n', encoding="utf-8")


def _build_api_url() -> str:
    """The backend this build is compiled against (and publishes to)."""
    return os.environ.get("RENAR_BUILD_API_URL", "http://127.0.0.1:8000")


# Every build (release_channels.py) bakes in RENAR_BUILD_API_URL and talks to
# it only over https, so an unset (localhost) or plain-http address would ship
# a copy that can't reach the real backend, or that sends sign-in traffic
# unencrypted. The check reads the value that _stamp_api_url() writes.
def _check_release_api_url(target_platform: str | None) -> None:
    url = _build_api_url()
    channel = target_platform or "unknown"
    if not server_address_allowed(url, channel):
        raise SystemExit(
            f"`{channel}` builds need RENAR_BUILD_API_URL set to an https:// backend address "
            f"(it is frozen into the app); got {url!r}"
        )


_API_URL_STAMP = Path(__file__).resolve().parent / "_api_url.py"
_BUILD_CHANNEL_STAMP = Path(__file__).resolve().parent / "_build_channel.py"


def _stamp_api_url() -> None:
    # .env lives at the project root, outside tool.flet.app.path, so it
    # never reaches the packaged build and there's no runtime env on-device
    # to read RENAR_API_URL from either — main.py would silently fall
    # back to its localhost default. Freeze RENAR_BUILD_API_URL into the
    # packaged sources instead, same trick as _stamp_app_version() above.
    _API_URL_STAMP.write_text(f'api_url = "{_build_api_url()}"\n', encoding="utf-8")


def _build_identifier() -> str:
    """The short commit this build is made from: the build identifier Profile → About shows beside the version.
    "unknown" when git can't name one, and that is logged."""
    here = Path(__file__).resolve().parent
    try:
        done = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=here, capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.SubprocessError):
        _log.warning("could not read the git commit for the build identifier", exc_info=True)
        return "unknown"
    commit = done.stdout.strip()
    if done.returncode != 0 or not commit:
        _log.warning("git named no commit for the build identifier (exit %s): %s", done.returncode, done.stderr.strip())
        return "unknown"
    return commit


def _stamp_build_channel(target: str | None) -> None:
    # Which distribution channel this build is (`apk`, `aab`, `web`, ...) and
    # which commit it is made from, frozen into the packaged sources like
    # _stamp_app_version(). The app reads the channel through
    # api_client.build_channel() to decide whether it may update itself: a Play
    # (`aab`) install must only ever update through Play, and there's no runtime
    # way to tell an aab install from an apk one. The commit is the build
    # identifier Profile → About shows (api_client.build_identifier()).
    # The desktop release target (`windows-x64`, ...) is stamped beside it, so
    # the in-app updater (update/target.py) knows which portable zip to fetch.
    desktop = target_for_build(target, platform.machine())
    _BUILD_CHANNEL_STAMP.write_text(
        f'channel = "{target or "unknown"}"\ntarget = "{desktop}"\nbuild = "{_build_identifier()}"\n',
        encoding="utf-8",
    )


_LICENSES_STAMP = Path(__file__).resolve().parent / "_licenses.json"
_APP_LICENSE_STAMP = Path(__file__).resolve().parent / "_app_license.json"


def _app_modules_on_path() -> None:
    app_dir = str(Path(__file__).resolve().parent)
    if app_dir not in sys.path:
        sys.path.append(app_dir)  # the app's modules import each other flat, as on the device


def _stale_flutter_lock(build_dir: Path = Path("build") / "flutter") -> bool:
    """Whether pubspec.lock is from an older build: it names package versions the pub cache
    has moved past. Then the stamp before the first flet pass is skipped, and the stamp after
    it, from the fresh lock the pass writes, is the one that must find every license."""
    _app_modules_on_path()
    from licenses import stale_lock_packages

    stale = stale_lock_packages(build_dir)
    if stale:
        _log.info(
            "pubspec.lock is from an older build (%d package(s) not in the pub cache, such as %s): "
            "the licenses are stamped after the flet pass",
            len(stale),
            stale[0],
        )
    return bool(stale)


def _stamp_licenses(build_dir: Path = Path("build") / "flutter") -> bool:
    # Profile → About shows the notice of everything the app bundles: the app's
    # LICENSE, the Python packages, the Flutter packages and the Flutter SDK.
    # The packaged app has no pyproject.toml, pubspec.lock or pub cache to read
    # them from, so the build writes them here. A package with no license text
    # stops the build before the slow flet build starts. Returns whether the
    # Flutter list is in the stamp: pubspec.lock only exists after a flet pass.
    _app_modules_on_path()
    from licenses import MissingLicenseError, app_stamp_text, collect_licenses, stamp_text

    try:
        licenses = collect_licenses(build_dir)
    except MissingLicenseError as err:
        raise SystemExit(f"release build stopped: {err}") from err
    _LICENSES_STAMP.write_text(stamp_text(licenses), encoding="utf-8")
    _APP_LICENSE_STAMP.write_text(app_stamp_text(licenses.app), encoding="utf-8")
    return bool(licenses.flutter)


def _read_generated(path: Path) -> str | None:
    """The text of a file `flet build` generates, or None when this build has
    none. One that is there but can't be read stops the build: it would ship
    without the patch."""
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        _log.info("%s does not exist: nothing to patch there", path)
        return None
    except OSError as exc:
        raise SystemExit(f"could not read {path}, so it can't be patched: {exc}") from exc


_CLEARTEXT_ATTRIBUTE = re.compile(r'\s*android:usesCleartextTraffic="true"')


def _patch_android_manifest() -> bool:
    """Remove `android:usesCleartextTraffic="true"` from the generated Android
    manifest's `<application>` tag, which earlier builds added. Returns
    whether anything changed — same idempotent-rebuild-trigger contract as
    _patch_android_signing_config() below.

    Earlier builds added it so the register screen's Turnstile WebView could
    load an http:// backend page. Every apk and aab build now targets an
    https backend (_check_release_api_url) and the app refuses http server
    addresses in built copies (release_channels.py), so the permission only
    widened what the app may send in the clear. build/flutter is reused
    across builds, so a manifest patched by an older build keeps the
    attribute until it's removed here.
    """
    manifest = Path("build") / "flutter" / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
    text = _read_generated(manifest)
    if text is None:
        return False
    cleaned = _CLEARTEXT_ATTRIBUTE.sub("", text)
    if cleaned == text:
        return False
    manifest.write_text(cleaned, encoding="utf-8")
    _log.info("removed usesCleartextTraffic from %s: built copies talk https only", manifest)
    return True


_TOOLS_NS = 'xmlns:tools="http://schemas.android.com/tools"'
_INSTALL_PERMISSION_REMOVAL = (
    '    <uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" tools:node="remove"/>\n'
)


def _patch_install_permission(target_platform: str | None) -> bool:
    """Strip REQUEST_INSTALL_PACKAGES from `aab` (Play) builds; keep it on apk.

    The flet_apk_installer extension's own manifest requests it for the
    in-app updater, and Android merges every library manifest into the app.
    Google Play restricts that permission and Play installs must only update
    through Play anyway, so an `aab` build carries a `tools:node="remove"`
    line that drops it at merge time. Toggled both ways because build/flutter
    is reused between targets: an `apk` build after an `aab` one must get the
    permission back. Returns whether anything changed — same idempotent
    rebuild-trigger contract as _patch_android_manifest() above.
    """
    manifest = Path("build") / "flutter" / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
    text = _read_generated(manifest)
    if text is None:
        return False
    patched = text.replace(_INSTALL_PERMISSION_REMOVAL, "")
    if target_platform == "aab":
        if _TOOLS_NS not in patched:
            patched = patched.replace("<manifest ", f"<manifest {_TOOLS_NS} ", 1)
        head, sep, rest = patched.partition(">\n")
        patched = f"{head}{sep}{_INSTALL_PERMISSION_REMOVAL}{rest}" if sep else patched
    if patched == text:
        return False
    manifest.write_text(patched, encoding="utf-8")
    return True


# Google Play wants a signed .aab (`uv run build aab`), not the debug-
# signed .apk used for ad-hoc/Telegram distribution — see TODO.md's
# former "Android release build/signing not set up" entry. Read from the
# environment rather than a checked-in file: the upload keystore is a real,
# irreplaceable credential (losing it blocks all future updates to the same
# Play listing), so it must never land in the repo or in build/flutter
# (regenerated freely, see _clear_stale_flutter_template's docstring).
_ANDROID_KEYSTORE_PATH_ENV = "RENAR_ANDROID_KEYSTORE_PATH"
_ANDROID_KEYSTORE_PASSWORD_ENV = "RENAR_ANDROID_KEYSTORE_PASSWORD"
_ANDROID_KEY_ALIAS_ENV = "RENAR_ANDROID_KEY_ALIAS"
_ANDROID_KEY_PASSWORD_ENV = "RENAR_ANDROID_KEY_PASSWORD"
_ANDROID_SIGNING_ENV = (
    _ANDROID_KEYSTORE_PATH_ENV,
    _ANDROID_KEYSTORE_PASSWORD_ENV,
    _ANDROID_KEY_ALIAS_ENV,
    _ANDROID_KEY_PASSWORD_ENV,
)
_ANDROID_TARGETS = frozenset({"apk", "aab"})
_SIGNING_MARKER = "// flet: android_signing \n"
_DEBUG_SIGNING = 'signingConfig = signingConfigs.getByName("debug")'
_RELEASE_SIGNING = 'signingConfig = signingConfigs.getByName("release")'
_SIGNING_CONFIGS_BLOCK = f"""
    signingConfigs {{
        create("release") {{
            storeFile = System.getenv("{_ANDROID_KEYSTORE_PATH_ENV}")?.let {{ file(it) }}
            storePassword = System.getenv("{_ANDROID_KEYSTORE_PASSWORD_ENV}")
            keyAlias = System.getenv("{_ANDROID_KEY_ALIAS_ENV}")
            keyPassword = System.getenv("{_ANDROID_KEY_PASSWORD_ENV}")
        }}
    }}
"""


def _missing_signing_env() -> list[str]:
    return [name for name in _ANDROID_SIGNING_ENV if not os.environ.get(name)]


def _patch_android_signing_config(target_platform: str | None) -> bool:
    """Wire a release upload-key signing config into the generated Gradle
    build script, read from the four RENAR_ANDROID_* env vars above — same
    "empty = disabled" convention as brevo_api_key/ONESIGNAL_*. A no-op
    (returns False, build stays debug-signed like every ad-hoc .apk today)
    when none of the four is set, so a checkout with no keystore configured
    keeps building exactly as before (some set and some not is a warning: the
    build isn't signed as asked). With all four set, an Android build that
    can't be wired stops: it would come out debug-signed, which neither Play
    nor an installed app accepts as an update.

    Same idempotent-rebuild-trigger contract as _patch_android_manifest()
    above, and the same reason this can't be a one-off manual edit: `flet
    build` regenerates build/flutter's Gradle files from its own template on
    a flet-version bump, `--clear-cache`, or a fresh checkout, silently
    dropping any hand-patch. Flet's own template ships `// flet: android_
    signing` / `// flet: end of android_signing` marker comments in
    build.gradle.kts specifically for a build step like this one to hook —
    not scraped/guessed formatting, an intentional extension point.

    Deliberately does not write a key.properties file: the four values are
    read straight from the environment via Kotlin's System.getenv() in the
    generated signingConfigs block, so no secret ever touches disk under
    build/flutter (wiped/regenerated freely) or anywhere else in the repo.
    """
    missing = _missing_signing_env()
    if target_platform not in _ANDROID_TARGETS or missing:
        if 0 < len(missing) < len(_ANDROID_SIGNING_ENV):
            _log.warning("this build is debug-signed: %s not set", ", ".join(missing))
        return False
    gradle_file = Path("build") / "flutter" / "android" / "app" / "build.gradle.kts"
    text = _read_generated(gradle_file) or ""
    if 'signingConfigs.getByName("release")' in text:
        return False  # already patched
    if _SIGNING_MARKER not in text or _DEBUG_SIGNING not in text:
        raise SystemExit(
            f"{gradle_file} doesn't have the signing markers of Flet's template, so this build would be "
            "debug-signed. Update _patch_android_signing_config() for the new template."
        )
    patched = text.replace(_SIGNING_MARKER, f"// flet: android_signing {_SIGNING_CONFIGS_BLOCK}", 1)
    gradle_file.write_text(patched.replace(_DEBUG_SIGNING, _RELEASE_SIGNING), encoding="utf-8")
    return True


# Material's own "no seed" defaults — reused wherever a theme has no explicit bgcolor of its own (built-in seed-only
# themes like Midnight/Light, and every custom theme, which never sets an explicit page bg either), so the boot screen's
# fallback and main.py's splash_bg are the same literal values, not independently invented ones.
_BOOT_BG_LIGHT = "#fffbfe"
_BOOT_BG_DARK = "#141218"
# The Dart the boot screen reads, written into the extension's source on every build (see _stamp_boot_screen).
_BOOT_STAMP = Path("lib") / "src" / "boot_themes.dart"
# The extension's Dart source. `flet build` packs it into the extension's wheel (its pyproject force-includes this
# folder) and rebuilds build/flutter-packages from that wheel, so a file written into build/flutter-packages before
# the build is deleted before Dart compiles (0.27.0's first APK build failed on the missing boot_themes.dart).
_EXTENSION_DIR = Path("flutter_packages") / "flet_apk_installer" / "src" / "flutter" / "flet_apk_installer"


def _dart_color(hex_color: str) -> str:
    return f"0xFF{hex_color.lstrip('#').upper()}"


def _boot_look(look: tuple[bool, str, str | None], style: str) -> str:
    """Dart for one BootThemeSplash: a look's (is_light, background, accent) and its native splash style."""
    is_light, bg, accent = look
    return (
        f"BootThemeSplash(isLight: {str(is_light).lower()}, bg: {_dart_color(bg)}, "
        f"accent: {_dart_color(accent) if accent else 'null'}, style: '{style}')"
    )


def _custom_style_dart() -> str:
    """Dart constants naming the splash style a custom theme takes, one per brightness."""
    from renar_frontend.branding.system_splash import custom_style_name

    light = custom_style_name({"mode": "light"})
    dark = custom_style_name({"mode": "dark"})
    return f"const String kCustomSplashStyleLight = '{light}';\nconst String kCustomSplashStyleDark = '{dark}';"


def _theme_splash_table() -> list[tuple[str, bool, str, str | None]]:
    """(name, is_light, bg_hex, accent_hex-or-None) for every built-in theme,
    generated at build time from branding/themes.py's THEMES — the single
    source of truth an account's saved theme name (renar.theme) indexes into
    — so a new/edited theme there is picked up here automatically instead of
    needing a hand-kept duplicate. accent_hex is each theme's own "yellow"
    accent (accents()'s ACCENT_KEYS role used for the progress bar in
    main.py's splash too — see its own comment — not the Material-derived
    ColorScheme.primary Flutter would compute from a seed color, which Dart
    has no way to reproduce without running Material's own HCT algorithm on
    the seed) when it's a literal "#rrggbb" string; None for the couple of
    built-in themes (midnight, light) whose accents are named Material
    colors (ft.Colors.AMBER_800 and friends) instead — Flet resolves those
    fine at Python runtime but Dart has no equivalent resolver, so those two
    fall back to the neutral grey accent in boot_screen.dart instead.
    """
    import flet as ft

    from renar_frontend.branding.themes import THEMES

    table = []
    for name, spec in THEMES.items():
        is_light = spec["mode"] == ft.ThemeMode.LIGHT
        bg = spec.get("bgcolor") or (_BOOT_BG_LIGHT if is_light else _BOOT_BG_DARK)
        accent = spec.get("accents", {}).get("yellow")
        if not (isinstance(accent, str) and accent.startswith("#")):
            accent = None
        table.append((name, is_light, bg, accent))
    return table


# Size reason: over the limits until BACKLOG B42 splits it.
def _boot_themes_dart() -> str:
    """Dart for the Renar boot screen's theme table, generated from THEMES.

    The boot screen runs before Python does, so it can't read branding/themes.py: it gets the table here, with the
    saved-theme keys and the two marks (the pale mark for a dark ground, the dark mark for a light one) as base64.
    """
    assets_dir = Path(__file__).resolve().parent / "assets"
    # icon_small.png is the pale mark; icon_small_light.png the dark mark. The already-shrunk variants, so the screen
    # doesn't carry a ~150 KB PNG for a 72 px mark.
    dark_logo = base64.b64encode((assets_dir / "icon_small.png").read_bytes()).decode()
    light_logo = base64.b64encode((assets_dir / "icon_small_light.png").read_bytes()).decode()

    from renar_frontend.branding.boot_look import BOOT_FOLLOWS_OS_KEY, signed_out_boot_looks
    from renar_frontend.branding.system_splash import FOLLOW_OS_STYLE, builtin_style_name
    from renar_frontend.branding.themes import CUSTOM_THEME_KEY, DEFAULT_THEME, THEME_KEY

    # Both signed-out looks name the follow-OS splash style, so the boot screen never pins the last run's look.
    signed_out = {
        is_light: _boot_look((is_light, bg, accent), FOLLOW_OS_STYLE)
        for is_light, (bg, accent) in signed_out_boot_looks().items()
    }
    entries = "\n".join(
        f"  '{name}': {_boot_look((is_light, bg, accent), builtin_style_name(name))},"
        for name, is_light, bg, accent in _theme_splash_table()
    )
    return f"""// Written by launcher.py's _stamp_boot_screen() on every build from THEMES in branding/themes.py:
// change those, not this file.
import 'dart:convert';
import 'dart:typed_data';

// The keys branding/themes.py saves the theme under, in SharedPreferences.
const String kThemeKey = "{THEME_KEY}";
const String kCustomThemeKey = "{CUSTOM_THEME_KEY}";
const String kDefaultThemeName = "{DEFAULT_THEME}";

// With no saved theme: whether the first screen follows the OS (branding/boot_look.py; missing on a first launch,
// which is signed out, so it counts as true), and the look it then has for a light and a dark OS.
const String kBootFollowsOsKey = "{BOOT_FOLLOWS_OS_KEY}";
const BootThemeSplash kSignedOutLight = {signed_out[True]};
const BootThemeSplash kSignedOutDark = {signed_out[False]};

// A theme with no bgcolor of its own, and a custom theme (which never sets one), use these.
const int kFallbackBgLight = {_dart_color(_BOOT_BG_LIGHT)};
const int kFallbackBgDark = {_dart_color(_BOOT_BG_DARK)};

// The native splash style a custom theme takes (branding/system_splash.py), by its brightness.
{_custom_style_dart()}

final Uint8List kLogoDarkBg = base64Decode("{dark_logo}");
final Uint8List kLogoLightBg = base64Decode("{light_logo}");

class BootThemeSplash {{
  final bool isLight;
  final int bg;
  final int? accent;
  // The native splash style of the look: the window and status bar take its colours (TODO 60).
  final String style;
  const BootThemeSplash({{required this.isLight, required this.bg, this.accent, required this.style}});
}}

const Map<String, BootThemeSplash> kBootThemes = {{
{entries}
}};
"""


def _stamp_boot_screen(extension_dir: Path = _EXTENSION_DIR) -> None:
    """Write the Renar boot screen's Dart into the extension's source for this build.

    `flet build` builds the extension's wheel from this folder and compiles the copy it unpacks into
    build/flutter-packages, so the file must be in the source before the build starts (it is git-ignored, being
    generated from THEMES). Stops the build when the folder is missing: the Android app would ship without its
    boot screen.
    """
    if not extension_dir.is_dir():
        raise SystemExit(f"{extension_dir} is missing: the Renar boot screen can't be built without it")
    target = extension_dir / _BOOT_STAMP
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_boot_themes_dart(), encoding="utf-8")


def _run_flet_build() -> None:
    """Run `flet build` in-process. flet_cli's own `cleanup()` calls
    `sys.exit(exit_code)` unconditionally — success (0) included, not just
    failure — so a bare `flet_main()` call never returns: anything after it
    in `build()` (the startup-screen patch below, and the Android
    dependency check at the end of this module) silently never ran, on
    either outcome. Swallowing a clean `SystemExit(0)` here is what actually
    lets `build()` keep going after a real success; a non-zero code still
    propagates so a genuine failure still surfaces (and still exits the
    process) exactly as before.
    """
    from flet.cli import main as flet_main
    from flet_cli.commands.build_base import BaseBuildCommand

    # BaseBuildCommand deletes build/flutter-packages when its package hash
    # changes, then launches ``dart run serious_python:main package`` before
    # its own extension-registration step. Restage at that precise launch
    # boundary: Dart's pub solver can now see its path dependencies, while
    # Flet still gets to regenerate the packages normally afterwards.
    if not getattr(BaseBuildCommand, "_renar_extension_staging", False):
        original_run = BaseBuildCommand.run

        # Size reason: over the limits until BACKLOG B42 splits it.
        def run_with_staged_extensions(self, args, cwd, env=None, capture_output=True):
            if "serious_python:main" in args:
                _stage_flutter_extensions()
            return original_run(self, args, cwd, env, capture_output)

        BaseBuildCommand.run = run_with_staged_extensions
        BaseBuildCommand._renar_extension_staging = True

    try:
        flet_main()
    except SystemExit as exc:
        if exc.code:
            raise


_ANDROID_ABIS = ("arm64-v8a", "armeabi-v7a", "x86_64")
# Flet 1.1 (serious_python 1.x) stores the bundled site-packages as an asset;
# Flet 0.x stored them per ABI as a fake shared library. Accept either.
_SITE_PACKAGES_ASSET = "assets/sitepackages.zip"
_SITE_PACKAGES_LIB_SUFFIX = "/libpythonsitepackages.so"


def _site_packages_bundles(apk_entries: list[str]) -> list[str]:
    """The APK entries that hold the bundled third-party Python packages."""
    return [
        name
        for name in apk_entries
        if name == _SITE_PACKAGES_ASSET or (name.startswith("lib/") and name.endswith(_SITE_PACKAGES_LIB_SUFFIX))
    ]


def _verify_android_dependencies_bundled(target_platform: str, requested_archs: list[str]) -> None:
    # Bundling third-party deps (flet, httpx, certifi, ...) into an Android
    # build goes through a separate Gradle task in the serious_python_android
    # plugin (zipSitePackages_<abi>) that produces assets/sitepackages.zip
    # (lib/<abi>/libpythonsitepackages.so before Flet 1.1) — a distinct file
    # from the Python stdlib bundle, present even when this is missing. That task silently no-ops
    # instead of failing when nothing matches its target ABI — e.g. passing
    # `--arch arm64` instead of the real Android ABI name `arm64-v8a` makes
    # it match zero architectures — or when the flet-dev/flet#5376 stale-hash
    # bug drops a pinned dep. Either way `flet build` reports success and
    # produces an APK with no third-party Python packages at all, which
    # crashes on first launch on-device with no build-time signal. Catch it
    # here instead of finding out from a phone traceback.
    if target_platform != "apk":
        return
    apk_dir = Path("build") / "apk"
    for apk_path in sorted(apk_dir.glob("*.apk")):  # noqa: PLR1702 until BACKLOG B42 splits it
        apk_abi = next((abi for abi in _ANDROID_ABIS if abi in apk_path.stem), None)
        if requested_archs and apk_abi is not None and apk_abi not in requested_archs:
            # --arch restricted *packaging* to other ABI(s); --split-per-abi
            # still produces a Gradle output for every ABI in the plugin's
            # hardcoded abiFilters regardless, so this one was never meant to
            # carry a real site-packages bundle in this particular build.
            continue
        with zipfile.ZipFile(apk_path) as apk:
            site_pkg_libs = _site_packages_bundles(apk.namelist())
            if not site_pkg_libs:
                raise SystemExit(
                    f"{apk_path}: no {_SITE_PACKAGES_ASSET} (or lib/*/libpythonsitepackages.so) bundled — third-party "
                    "dependencies (flet, httpx, certifi, ...) are missing from this build. "
                    "Check that --arch matches a real Android ABI (arm64-v8a / armeabi-v7a "
                    "/ x86_64), not a bare arch name like 'arm64'."
                )
            for lib_name in site_pkg_libs:
                with zipfile.ZipFile(io.BytesIO(apk.read(lib_name))) as site_packages:
                    if not any(name.startswith("certifi/") for name in site_packages.namelist()):
                        raise SystemExit(
                            f"{apk_path}!/{lib_name}: certifi missing from bundled "
                            "site-packages (flet-dev/flet#5376) — rerun the build."
                        )


def _process_listing(command: list[str]) -> str | None:
    """The output of a Windows process-listing command; None (logged) when it
    can't run or hangs. Never a reason not to start the app."""
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=10).stdout
    except OSError, subprocess.TimeoutExpired:
        _log.warning("could not look for leftover dev processes: %s failed", command[0], exc_info=True)
        return None


# Size reason: over the limits until BACKLOG B42 splits it.
def _kill_stale_dev_processes() -> None:  # noqa: C901, PLR0912, PLR0914, PLR0915 until BACKLOG B42 splits it
    """`flet run`'s file-watcher supervisor (flet_cli/commands/run.py) never
    verifies its own child app process actually started, and never exits
    itself when the visible window is closed by anything other than Flet's
    own graceful shutdown (killing `flet.exe` alone leaves the underlying
    `python.exe` server running — see docs/design-decisions.md). A supervisor
    whose child died on launch (e.g. this port already in use) or whose
    window got closed the blunt way is left orphaned indefinitely: still
    "watching" files, holding no port, doing nothing. Confirmed the hard way
    (2026-08-10): 4 such zombies accumulated from repeated dev launches, and
    a later `uv run app` has no way to tell whether it's about to collide
    with one — the actual visible window can end up talking to whichever
    process happens to win the port race, silently serving whatever stale
    code that zombie loaded at its own long-gone start time.

    Only sweep when no `flet.exe` window exists anywhere: that means every
    matching `app.exe` python.exe right now is provably orphaned (a real
    running instance always has a visible window attached), so this can
    never kill something the user is actively looking at.

    Excludes the *current* process's own ancestor chain, not just its own
    pid — confirmed the hard way (2026-08-10): uv's own trampoline (the
    compiled `app.exe`) re-execs itself once to attach a console, so the
    very first call to this function already sees two `python.exe`
    processes both running `app.exe` with an identical command line — this
    process and its own parent, not a stale zombie and an unrelated live
    one. Killing that parent with `/T` (kill tree) took this process down
    with it, so `uv run app`/`app.exe` exited silently before ever reaching
    flet — every ancestor has to be excluded the same way `own_pid` already
    was, or the very first launch in a session kills itself.
    """
    if platform.system() != "Windows":
        return
    windows = _process_listing(["tasklist", "/FI", "IMAGENAME eq flet.exe", "/NH"])
    if windows is None or "flet.exe" in windows:
        return  # a real window is open (or may be) — nothing here is provably orphaned

    own_pid = os.getpid()
    app_marker = str(Path(sys.executable).resolve().parent / "app.exe").lower()
    procs = _process_listing([
        "powershell",
        "-NoProfile",
        "-NonInteractive",
        "-Command",
        "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
        'ForEach-Object { "$($_.CommandLine) $($_.ParentProcessId) $($_.ProcessId)" }',
    ])
    if procs is None:
        return
    candidates: list[tuple[int, str]] = []
    parent_of: dict[int, int] = {}
    for line in procs.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.rsplit(None, 2)
        if len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
            continue
        command_line, ppid_str, pid_str = parts
        pid, ppid = int(pid_str), int(ppid_str)
        parent_of[pid] = ppid
        if app_marker in command_line.lower():
            candidates.append((pid, pid_str))

    protected = {own_pid}
    pid = own_pid
    while pid in parent_of and parent_of[pid] not in protected:
        pid = parent_of[pid]
        protected.add(pid)

    for pid, pid_str in candidates:
        if pid in protected:
            continue
        stopped = subprocess.run(["taskkill", "/PID", pid_str, "/T", "/F"], capture_output=True, text=True)
        if stopped.returncode != 0:
            _log.warning("could not stop leftover dev process %s: %s", pid_str, stopped.stderr.strip())


def main() -> None:
    load_dotenv(find_dotenv(usecwd=True))
    _clear_stale_build_output()
    _kill_stale_dev_processes()
    args = sys.argv[1:]
    if "--port" not in args and "-p" not in args:
        args = ["--port", configured_port(), *args]
    sys.argv = ["flet", "run", *args]
    from flet.cli import main as flet_main

    flet_main()


def web() -> None:
    # Not `flet run --web`: that shells out to the Flet CLI, which builds and
    # runs its own FastAPI/uvicorn app with no hook to attach middleware.
    # This is an internet-facing server that gets scanned directly (see
    # docs/design-decisions.md), so it needs AbuseGuardMiddleware attached —
    # serve_web.run() builds the same ASGI app via export_asgi_app=True and
    # wraps it before serving. `--port`/`-p` are parsed here (mirroring
    # `main()` above) since there's no more flet CLI to parse them for us.
    args = sys.argv[1:]
    for flag in ("--port", "-p"):
        if flag in args:
            at = args.index(flag)
            if at + 1 >= len(args):
                raise SystemExit(f"{flag} needs a port number, e.g. `{flag} 8080`")
            os.environ["RENAR_FRONTEND_PORT"] = args[at + 1]
            break

    from .serve_web import run

    run()


_TELEGRAM_MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # Bot API sendDocument hard limit
_TELEGRAM_KEYRING_SERVICE = "renar-frontend-telegram"


_UNKNOWN_VERSION = "unknown"


def _project_version(pyproject_path: Path) -> str:
    try:
        with pyproject_path.open("rb") as f:
            return tomllib.load(f)["project"]["version"]
    except OSError, KeyError:
        _log.warning("could not read the project version from %s", pyproject_path, exc_info=True)
        return _UNKNOWN_VERSION


# versionCode = major × 10000 + minor × 100 + patch, so minor and patch must stay under this.
_VERSION_PART_LIMIT = 100


def _android_build_number(version: str) -> int:
    """Android's versionCode for ``version``: rises with every version (0.25.2 → 2502, 1.0.0 → 10000)."""
    try:
        major, minor, patch = (int(part) for part in version.split(".")[:3])
    except ValueError as exc:
        raise SystemExit(f"can't work out an Android build number from version {version!r}") from exc
    if minor >= _VERSION_PART_LIMIT or patch >= _VERSION_PART_LIMIT:
        raise SystemExit(
            f"version {version}: minor and patch must stay under {_VERSION_PART_LIMIT} for the Android build number"
        )
    return major * _VERSION_PART_LIMIT * _VERSION_PART_LIMIT + minor * _VERSION_PART_LIMIT + patch


def _with_android_build_number(target_platform: str | None, args: list[str]) -> list[str]:
    """``args`` plus ``--build-number`` for an Android build, unless one was given.

    Without it every release is build 1, and Play refuses a second upload
    with a versionCode it has already seen."""
    if target_platform not in _ANDROID_TARGETS or "--build-number" in args:
        return args
    number = _android_build_number(_project_version(Path("pyproject.toml")))
    _log.info("Android build number %d", number)
    return [*args, "--build-number", str(number)]


def _use_neutral_temp() -> None:
    """Point TMP and TEMP at ``RENAR_BUILD_TMP`` so compiled code doesn't keep a
    path under the user's own folder; unset, the output check decides."""
    folder = neutral_temp()
    if folder is None:
        return
    os.environ["TMP"] = os.environ["TEMP"] = str(folder)
    _log.info("building with TMP and TEMP in %s", folder)


_FLET_APK_PREFIX = "renar-frontend-"


def _name_outputs(target_platform: str | None) -> None:
    """The last step of a build's output: a Windows build ships the interpreter its updater's helper runs in
    (update/helper.py); an APK build names its APKs with the app version (`renar-<version>-<abi>.apk`)."""
    if target_platform == "windows":
        ship_helper_interpreter(Path("build") / "windows")
    elif target_platform == "apk":
        _version_apks(Path("build") / "apk", _project_version(Path("pyproject.toml")))


def _version_apks(apk_dir: Path, version: str) -> None:
    """Rename flet's `renar-frontend-<abi>.apk` (and its .sha1) to the versioned name the updater checks."""
    for apk in sorted(apk_dir.glob(f"{_FLET_APK_PREFIX}*.apk")):
        abi = apk.stem[len(_FLET_APK_PREFIX) :]
        if abi not in _ANDROID_ABIS:
            continue
        name = published_apk_name(version, abi)
        apk.replace(apk_dir / name)
        checksum = apk.with_name(f"{apk.name}.sha1")
        if checksum.is_file():
            checksum.replace(apk_dir / f"{name}.sha1")


def _refuse_output_with_user_name(target_platform: str | None) -> None:
    """Stop before publishing when the output carries the user's folder name."""
    output = Path("build") / (target_platform or "")
    if not target_platform or not output.is_dir():
        return
    hits = files_with_name(output, Path.home().name)
    if hits:
        raise SystemExit(leak_message(hits))


def _refuse_tg_combination(send_to_telegram: bool, target_platform: str | None, args: list[str]) -> None:
    """--tg sends the arm64-v8a APK of an `apk` build made with --split; anything else is refused before the build."""
    if not send_to_telegram:
        return
    if target_platform != "apk":
        raise SystemExit("--tg is only supported for `uv run build apk`")
    if "--split-per-abi" not in args:
        raise SystemExit("--tg needs --split (it sends the arm64-v8a APK, which only a split build makes)")
    archs = _requested_archs(args)
    if archs and "arm64-v8a" not in archs:
        raise SystemExit("--tg sends the arm64-v8a APK, which the --arch list leaves out: add arm64-v8a or drop --arch")


def _requested_archs(args: list[str]) -> list[str]:
    """The values after `--arch`, up to the next flag; [] when the build names no `--arch`."""
    if "--arch" not in args:
        return []
    archs = []
    for value in args[args.index("--arch") + 1 :]:
        if value.startswith("-"):
            break
        archs.append(value)
    return archs


def _clear_telegram_apk(send_to_telegram: bool) -> None:
    """Remove the arm64-v8a APK that --tg sends, under this version's name and under flet's raw name, before the build:
    an APK an earlier build left in build/apk must never go out as this one. A file that cannot be removed stops it."""
    if not send_to_telegram:
        return
    apk_dir = Path("build") / "apk"
    version = _project_version(Path("pyproject.toml"))
    for name in (published_apk_name(version, "arm64-v8a"), f"{_FLET_APK_PREFIX}arm64-v8a.apk"):
        for path in (apk_dir / name, apk_dir / f"{name}.sha1"):
            try:
                path.unlink(missing_ok=True)
            except OSError as exc:
                raise SystemExit(f"--tg: could not remove the old {path}: {exc}") from exc


def _telegram_apk() -> Path:
    """This version's arm64-v8a APK, named exactly as the build names it. Matching on the ABI alone would let an
    older build's APK of the same ABI, left in build/apk, go out as the current version."""
    apk_dir = Path("build") / "apk"
    apk_path = apk_dir / published_apk_name(_project_version(Path("pyproject.toml")), "arm64-v8a")
    if not apk_path.is_file():
        raise SystemExit(f"--tg: no {apk_path.name} under {apk_dir}; build with --split first")
    return apk_path


def _send_apk_to_telegram(message: str | None) -> None:
    # arm64-v8a is the only ABI worth pushing to a phone over Telegram: it's
    # what every real Android device in use here runs, and --split-per-abi's
    # armeabi-v7a/x86_64 outputs would just be redundant bandwidth.
    import httpx
    import keyring

    # Stored in the OS credential manager (Windows Credential Manager here)
    # instead of any file in the working tree, so the bot token can never end
    # up in a commit or a stray backup/sync of the repo. Set once with:
    #   uv run python -c "import keyring; keyring.set_password('renar-frontend-telegram', 'bot_token', '<token>')"
    #   uv run python -c "import keyring; keyring.set_password('renar-frontend-telegram', 'chat_id', '<chat_id>')"
    token = keyring.get_password(_TELEGRAM_KEYRING_SERVICE, "bot_token")
    chat_id = keyring.get_password(_TELEGRAM_KEYRING_SERVICE, "chat_id")
    if not token or not chat_id:
        raise SystemExit(
            f"--tg requires 'bot_token' and 'chat_id' stored under the "
            f"'{_TELEGRAM_KEYRING_SERVICE}' keyring service — see the comment "
            "above _send_apk_to_telegram() for the setup command."
        )
    apk_path = _telegram_apk()
    size = apk_path.stat().st_size
    if size > _TELEGRAM_MAX_UPLOAD_BYTES:
        raise SystemExit(f"--tg: {apk_path} is {size / 1024 / 1024:.1f} MB, over Telegram's 50 MB sendDocument limit")
    frontend_version = _project_version(Path("pyproject.toml"))
    backend_version = _project_version(Path(__file__).resolve().parents[3] / "renar-backend" / "pyproject.toml")
    caption = f"📦 <b>Renar</b>\n<b>Frontend:</b> v{frontend_version}\n<b>Backend:</b> v{backend_version}"
    if message:
        caption = f"{caption}\n\n{html.escape(message)}"
    with apk_path.open("rb") as f:
        response = httpx.post(
            f"https://api.telegram.org/bot{token}/sendDocument",
            data={"chat_id": chat_id, "caption": caption, "parse_mode": "HTML"},
            files={"document": (apk_path.name, f, "application/vnd.android.package-archive")},
            timeout=120,
        )
    if response.status_code != 200:
        raise SystemExit(f"--tg: Telegram API returned {response.status_code}: {response.text}")
    _log.info("Sent %s to Telegram.", apk_path)


# The backend's app-release upload takes the server's ADMIN_API_TOKEN (the
# admin panel's own sign-in needs an authenticator code a script can't type)
# and lives under the server's ADMIN_PATH, which is secret and renamed on
# real servers; there, the default /admin is a honeypot that permabans the
# caller. Both differ per backend, so they are kept in the OS credential
# manager (never in .env or the repo), keyed by the API host the build
# targets (RENAR_BUILD_API_URL), e.g. for api.renar.app the keys are
# 'api.renar.app:api_token' and 'api.renar.app:admin_path'. docs/development.md's
# "Build" section has the keyring.set_password commands.
#
# A host whose admin path sits behind Cloudflare Access (prod) also needs an
# Access service token, or Cloudflare stops the upload before the server
# sees it: two more optional keys, '<host>:cf_access_client_id' and
# '<host>:cf_access_client_secret', stored both or neither.
_ADMIN_KEYRING_SERVICE = "renar-backend-admin"
_CF_ACCESS_ID_HEADER = "CF-Access-Client-Id"
_CF_ACCESS_SECRET_HEADER = "CF-Access-Client-Secret"  # a header name, not a secret
# What Cloudflare Access answers a request it doesn't let through: a
# redirect to its login page (browsers) or a plain refusal.
_CF_ACCESS_BLOCK_STATUSES = frozenset({302, 403})


class PublishTarget(NamedTuple):
    """Where and how --publish uploads: the server's admin path and API
    token, plus the Cloudflare Access service token when the host has one."""

    admin_path: str
    api_token: str
    cf_access_client_id: str | None = None
    cf_access_client_secret: str | None = None

    def headers(self) -> dict[str, str]:
        """Request headers for one upload. Never log the result."""
        headers = {"Authorization": f"Bearer {self.api_token}"}
        if self.cf_access_client_id and self.cf_access_client_secret:
            headers[_CF_ACCESS_ID_HEADER] = self.cf_access_client_id
            headers[_CF_ACCESS_SECRET_HEADER] = self.cf_access_client_secret
        return headers


_PUBLISH_TIMEOUT_SECONDS = 300
# Plain http is allowed for an upload only to this computer (a local backend, as in a source checkout), the same
# exception server_address_allowed makes for a source checkout; anywhere else the admin token would go in the clear.
_PUBLISH_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})


def _check_publish_url(url: str) -> None:
    """Refuse to send the admin token or the Access secret to `url` unless it is https, or http to a loopback host.

    Called before any credential is read or sent. `_publish_credentials` and `_publish_apks` both call it: the
    development guide's one-liner calls those two directly and never goes through `_build`'s `_check_release_api_url`.
    """
    parts = urlparse(url)
    if parts.scheme == "https" and parts.hostname:
        return
    if parts.scheme == "http" and parts.hostname in _PUBLISH_LOOPBACK_HOSTS:
        return
    raise SystemExit(
        f"--publish: {url!r} is not an https:// address; the admin token is only sent over https "
        "(plain http is allowed to 127.0.0.1, ::1 or localhost)"
    )


def _take_flag_message(raw_args: list[str], flag: str, skip_indices: set[int]) -> tuple[bool, str | None]:
    """Find ``flag`` plus the free-text words after it up to the next flag.

    Returns (present, message) and records every consumed index in
    ``skip_indices`` so the words never reach ``flet build``. Shared by
    ``--tg`` and ``--publish``, e.g. ``uv run build apk --tg fixed the crash``.
    """
    if flag not in raw_args:
        return False, None
    i = raw_args.index(flag)
    skip_indices.add(i)
    words = []
    i += 1
    while i < len(raw_args) and not raw_args[i].startswith("-"):
        words.append(raw_args[i])
        skip_indices.add(i)
        i += 1
    return True, " ".join(words) or None


# Size reason: over the limits until BACKLOG B42 splits it.
def _publish_credentials(target_platform: str | None, args: list[str]) -> PublishTarget:  # noqa: PLR0915 until BACKLOG B42 splits it
    """Every --publish refusal that can be known before the slow build.

    Returns the target backend's admin path and API token from the keyring.
    """
    _check_publish_url(_build_api_url())  # before any keyring read or check that could print a secret
    if target_platform != "apk":
        raise SystemExit("--publish is only supported for `uv run build apk`")
    if "--split-per-abi" not in args:
        raise SystemExit("--publish needs --split (one APK per ABI)")
    if "--arch" in args:
        # The upload takes every ABI from build/apk: the ones this build
        # leaves out would be an earlier build's files under its version.
        raise SystemExit("--publish builds every ABI; leave out --arch")
    if _project_version(Path("pyproject.toml")) == _UNKNOWN_VERSION:
        raise SystemExit("--publish: pyproject.toml has no readable version")
    if problem := signing_key_problem():
        # the app offers only updates signed with the release key (update_signature.py)
        raise SystemExit(f"--publish: {problem}")
    if _missing_signing_env():
        # Android refuses an update signed with a different key, so a
        # debug-signed upload would give every phone a failed install.
        raise SystemExit(
            "--publish needs release signing; a debug-signed APK can't update a release-signed install "
            f"(missing: {', '.join(_missing_signing_env())})"
        )
    import keyring

    host = urlparse(_build_api_url()).netloc
    token_key, path_key = f"{host}:api_token", f"{host}:admin_path"
    api_token = keyring.get_password(_ADMIN_KEYRING_SERVICE, token_key)
    admin_path = keyring.get_password(_ADMIN_KEYRING_SERVICE, path_key)
    if not api_token or not admin_path:
        raise SystemExit(
            f"--publish to {host} requires '{token_key}' and '{path_key}' stored under the "
            f"'{_ADMIN_KEYRING_SERVICE}' keyring service (the server's ADMIN_API_TOKEN and ADMIN_PATH). "
            "Set them with:\n"
            f"  uv run python -c \"import keyring; keyring.set_password('{_ADMIN_KEYRING_SERVICE}', "
            f"'{token_key}', '<ADMIN_API_TOKEN>')\"\n"
            f"  uv run python -c \"import keyring; keyring.set_password('{_ADMIN_KEYRING_SERVICE}', "
            f"'{path_key}', '<ADMIN_PATH>')\""
        )
    admin_path = "/" + admin_path.strip().strip("/")
    if admin_path == "/":
        raise SystemExit(f"--publish: '{path_key}' in the keyring is empty; store the server's ADMIN_PATH")
    client_id, client_secret = (
        (keyring.get_password(_ADMIN_KEYRING_SERVICE, f"{host}:{name}") or "").strip() or None
        for name in ("cf_access_client_id", "cf_access_client_secret")
    )
    if bool(client_id) != bool(client_secret):
        raise SystemExit(f"--publish: set both cf_access_client_id and cf_access_client_secret for {host}, or neither")
    return PublishTarget(
        admin_path=admin_path,
        api_token=api_token.strip(),
        cf_access_client_id=client_id,
        cf_access_client_secret=client_secret,
    )


# Size reason: over the limits until BACKLOG B42 splits it.
def _publish_apks(notes: str | None, target: PublishTarget, client=None) -> None:  # noqa: C901, PLR0912, PLR0914, PLR0915 until BACKLOG B42 splits it
    """Upload each per-ABI APK in build/apk to the backend this build targets.

    The universal APK is skipped: installed apps ask for their own ABI. A
    failure stops the command and names what was already published, so a
    re-run (idempotent on the server) is safe. ``client`` is injectable for
    tests; by default a fresh ``httpx.Client`` is used and closed.
    """
    import httpx

    version = _project_version(Path("pyproject.toml"))
    apk_dir = Path("build") / "apk"
    base_url = _build_api_url().rstrip("/")
    _check_publish_url(base_url)  # before the signing key is decrypted or a client is made
    published: list[str] = []

    def fail(reason: str) -> SystemExit:
        done = f" Already published: {', '.join(published)}." if published else ""
        return SystemExit(f"--publish: {reason}.{done}")

    secret = decrypt_signing_key()
    owns_client = client is None
    client = client or httpx.Client(timeout=_PUBLISH_TIMEOUT_SECONDS)
    try:  # noqa: PLR1702 until BACKLOG B42 splits it
        for abi in _ANDROID_ABIS:
            platform_name = f"android-{abi}"
            apk_path = apk_dir / published_apk_name(version, abi)
            if not apk_path.is_file():
                raise fail(f"no {abi} APK named {apk_path.name} under {apk_dir}")
            size_mb = apk_path.stat().st_size / (1024 * 1024)
            data = {
                "platform": platform_name,
                "version": version,
                # the release statement the app checks before offering it
                "signature": signature_text(secret, apk_path, version, name=published_apk_name(version, abi)),
            }
            if notes:
                data["notes"] = notes
            try:
                with apk_path.open("rb") as f:
                    response = client.post(
                        f"{base_url}{target.admin_path}/app-releases",
                        data=data,
                        files={"file": (apk_path.name, f, "application/vnd.android.package-archive")},
                        headers=target.headers(),
                    )
            except httpx.HTTPError as exc:
                _log.error("upload of %s to %s failed", apk_path, base_url, exc_info=True)
                raise fail(f"uploading {platform_name} to {base_url} failed: {exc}") from exc
            if response.status_code == 201:
                _log.info("published %s %s (%.1f MB)", platform_name, version, size_mb)
            elif response.status_code == 200:
                _log.info("already published %s %s (same file)", platform_name, version)
            elif response.status_code == 401:
                raise fail(f"admin API token rejected by {base_url} (HTTP 401)")
            elif response.status_code == 409:
                raise fail(
                    f"{version} is already published for {platform_name} with different content — bump the version"
                )
            elif response.status_code in _CF_ACCESS_BLOCK_STATUSES:
                host = urlparse(base_url).netloc
                raise fail(
                    f"Cloudflare Access blocked the upload to {host} (HTTP {response.status_code}); "
                    "store the service token in the keyring (see docs/development.md, Build)"
                )
            else:
                raise fail(f"{base_url} answered HTTP {response.status_code} for {platform_name}: {response.text}")
            published.append(platform_name)
    finally:
        if owns_client:
            client.close()


def build() -> None:
    if platform.system() == "Windows" and os.environ.get("PYTHONUTF8") != "1":
        # flet build's console output includes Unicode status glyphs that crash on
        # Windows' default cp1252 console encoding. PYTHONUTF8 only takes effect at
        # interpreter startup, so it can't be set from within this process — re-exec
        # build() in a fresh subprocess with it in the environment instead.
        env = os.environ | {"PYTHONUTF8": "1"}
        result = subprocess.run(
            [sys.executable, "-c", "from renar_frontend.launcher import build; build()", *sys.argv[1:]],
            env=env,
        )
        raise SystemExit(result.returncode)

    if _builds_nothing(sys.argv[1:]):
        # `--help` and friends: flet answers without building, so nothing is stamped or checked
        sys.argv = ["flet", "build", *sys.argv[1:]]
        _run_flet_build()
        return
    try:
        _build()
    finally:
        _remove_build_stamps()


# The targets `flet build` takes; the first of them among the arguments is the
# build's target (a flag's value, such as a colour, never is).
_FLET_TARGETS = frozenset({"apk", "aab", "ipa", "ios-simulator", "web", "windows", "macos", "linux"})


def _builds_nothing(args: list[str]) -> bool:
    """Arguments `flet build` answers without building (its help)."""
    return any(a in {"-h", "--help"} for a in args)


def _build_target(args: list[str]) -> str | None:
    return next((a for a in args if a in _FLET_TARGETS), None)


def _remove_build_stamps() -> None:
    """Delete the stamps that make the packaged copy a built one (its backend
    address and its channel) once the build is done: left in the source tree,
    a later `uv run app` would talk to the built backend, prod included, and
    count as that channel."""
    for stamp in (_API_URL_STAMP, _BUILD_CHANNEL_STAMP):
        stamp.unlink(missing_ok=True)


def _configure_build_logging() -> None:
    if not logging.getLogger().handlers:
        # So the launcher's own status lines (published/sent) reach the console.
        logging.basicConfig(level=logging.INFO, format="%(message)s")
    # httpx logs every request's URL, and Telegram's carries the bot token
    logging.getLogger("httpx").setLevel(logging.WARNING)
    load_dotenv(find_dotenv(usecwd=True))


def _stamp_build_inputs() -> None:
    """Stamp and clean the source tree so the flet build packages this checkout's state."""
    _clear_app_pycache()
    _stamp_app_version()
    _stamp_api_url()
    _clear_stale_flutter_template()
    _clear_package_hash()
    _stage_flutter_extensions()
    _stamp_boot_screen()


def _build() -> None:  # noqa: PLR0914, PLR0915 until BACKLOG B42 splits it
    _configure_build_logging()  # loads .env, which may hold RENAR_BUILD_API_URL, so the check comes after it
    # refused before anything is stamped, so a refused build leaves no stamp behind
    _check_release_api_url(_build_target(sys.argv[1:]))
    _stamp_build_inputs()
    raw_args = sys.argv[1:]
    skip_indices: set[int] = set()
    send_to_telegram, tg_message = _take_flag_message(raw_args, "--tg", skip_indices)
    publish, publish_notes = _take_flag_message(raw_args, "--publish", skip_indices)
    args = ["--split-per-abi" if a == "--split" else a for idx, a in enumerate(raw_args) if idx not in skip_indices]
    if "--android-adaptive-icon-background" not in args:
        # assets/icon.png is transparent (it's also the in-app logo control's
        # source), so without an explicit fill Android's adaptive icon
        # background defaults to Flet's own color. Default it to the app's
        # own default theme's background instead, so the home-screen icon at
        # least matches Renar's default look rather than an unrelated one —
        # a real per-install theme match isn't possible for a build-time
        # asset. Override with --android-adaptive-icon-background yourself
        # to pick a different theme's color for a given build.
        from renar_frontend.branding.themes import GRUVBOX

        args += ["--android-adaptive-icon-background", GRUVBOX["bg0"]]
    target_platform = _build_target(args)
    requested_archs = _requested_archs(args)
    # Refuse bad flag combinations before the slow build, not after it.
    _refuse_tg_combination(send_to_telegram, target_platform, args)
    _clear_telegram_apk(send_to_telegram)
    publish_credentials = _publish_credentials(target_platform, args) if publish else None
    _stamp_build_channel(target_platform)
    flutter_licenses_stamped = not _stale_flutter_lock() and _stamp_licenses()
    _use_neutral_temp()
    args = _with_android_build_number(target_platform, args)
    sys.argv = ["flet", "build", *args]
    _run_flet_build()
    # The first pass made pubspec.lock, so the Flutter list can be stamped now;
    # the pass that packs the app then needs to run once more.
    relicensed = not flutter_licenses_stamped and _stamp_licenses()
    manifest_patched = _patch_android_manifest()
    install_permission_patched = _patch_install_permission(target_platform)
    signing_patched = _patch_android_signing_config(target_platform)
    if manifest_patched or install_permission_patched or signing_patched or relicensed:
        # main.dart/loading_page.dart/AndroidManifest.xml/build.gradle.kts
        # only just got patched by the calls above (first build ever, or
        # whatever last invalidated them — a flet-version bump for main.dart,
        # a flet-version bump repopulating the pub-cache entry for
        # loading_page.dart, build/flutter getting wiped for the manifest and
        # Gradle files) — that first build already compiled from the
        # unpatched files, so rebuild once more now that the patch is in
        # place. A no-op on every later build: all four patches are
        # idempotent and find nothing left to change, so this
        # branch is skipped.
        _run_flet_build()
    _verify_android_dependencies_bundled(target_platform, requested_archs)
    _name_outputs(target_platform)
    _refuse_output_with_user_name(target_platform)
    if publish_credentials is not None:
        _publish_apks(publish_notes, publish_credentials)
    if send_to_telegram:
        _send_apk_to_telegram(tg_message)
