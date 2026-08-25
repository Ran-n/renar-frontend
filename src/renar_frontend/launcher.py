#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.788958
Revised: 2026/08/24 12:39:31.829032

`uv run app` / `uv run web` / `uv run build` — wrap `flet run` / `flet build`.

The flet CLI only takes the port via -p/--port (it ignores
FLET_SERVER_PORT and pyproject, and picks a random free port
without the flag), so this entry point bridges
RENAR_FRONTEND_PORT -> --port. Extra flet run args pass
through, e.g.: uv run app --web
"""

import base64
import io
import json
import logging
import os
import platform
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

from dotenv import find_dotenv, load_dotenv

_log = logging.getLogger(__name__)

DEFAULT_PORT = "8550"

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
        shutil.rmtree(Path.cwd() / "build" / platform_dir, ignore_errors=True)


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
    shutil.rmtree(Path.cwd() / "build" / "flutter", ignore_errors=True)
    shutil.rmtree(Path.cwd() / "build" / ".hash", ignore_errors=True)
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
        shutil.rmtree(pycache, ignore_errors=True)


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


def _stamp_api_url() -> None:
    # .env lives at the project root, outside tool.flet.app.path, so it
    # never reaches the packaged build and there's no runtime env on-device
    # to read RENAR_API_URL from either — main.py would silently fall
    # back to its localhost default. Freeze RENAR_BUILD_API_URL into the
    # packaged sources instead, same trick as _stamp_app_version() above.
    api_url = os.environ.get("RENAR_BUILD_API_URL", "http://127.0.0.1:8000")
    stamp = Path(__file__).resolve().parent / "_api_url.py"
    stamp.write_text(f'api_url = "{api_url}"\n', encoding="utf-8")


# Flet's shipped Flutter bootstrap template hardcodes both of these to
# "False" with no pyproject.toml key or `flet build` flag to override them
# (checked build_base.py's full argument list and every get_pyproject() call
# in it — genuinely not exposed in 0.85.3). Left false, Flutter shows a bare
# black Scaffold for the entire span between the native splash dismissing
# and main.py's own first page.update() — which covers Python's interpreter
# cold-boot plus every view module main.py imports, not something app code
# can paint over since Python hasn't started running yet. Patching the
# checked-out template directly is the only way to get Flutter's own
# spinner+message onto that gap instead.
_STARTUP_SCREEN_PATCHES = {
    'final showAppBootScreen = bool.tryParse("False".toLowerCase()) ?? false;': (
        'final showAppBootScreen = bool.tryParse("True".toLowerCase()) ?? false;'
    ),
    "const appBootScreenMessage = 'Preparing the app for its first launch…';": (
        "const appBootScreenMessage = 'Preparing Renar for its first launch…';"
    ),
    'final showAppStartupScreen = bool.tryParse("False".toLowerCase()) ?? false;': (
        'final showAppStartupScreen = bool.tryParse("True".toLowerCase()) ?? false;'
    ),
    "const appStartupScreenMessage = 'Getting things ready…';": ("const appStartupScreenMessage = 'Starting Renar…';"),
}


def _patch_startup_screen() -> bool:
    """Flip Flet's boot/startup screen constants on in the checked-out
    Flutter template. Returns whether anything changed — False both when
    main.dart doesn't exist yet (nothing to patch) and when it's already
    patched from an earlier build, so callers can skip an unnecessary
    rebuild in the common case.

    build/flutter is reused in place once checked out (see
    _clear_stale_flutter_template's docstring) rather than re-copied on
    every build, so this only needs to run again after a flet version bump
    wipes the template — not on every single build.
    """
    main_dart = Path("build") / "flutter" / "lib" / "main.dart"
    try:
        text = main_dart.read_text(encoding="utf-8")
    except OSError:
        return False
    patched = text
    for old, new in _STARTUP_SCREEN_PATCHES.items():
        patched = patched.replace(old, new)
    if patched == text:
        return False
    main_dart.write_text(patched, encoding="utf-8")
    return True


def _patch_android_manifest() -> bool:
    """Add `android:usesCleartextTraffic="true"` to the generated Android
    manifest's `<application>` tag. Returns whether anything changed — same
    idempotent-rebuild-trigger contract as _patch_startup_screen() above.

    Why this needs to be automated, not a one-off manual edit: the register
    screen's Cloudflare Turnstile widget loads its page in a WebView, and
    Android blocks cleartext (`http://`) traffic for the system WebView
    component by default since API 28 — independently of the app's own
    httpx-based API calls, which use Python's own socket stack and are
    unaffected. The backend has no TLS in front of it yet (see
    renar-backend's docs/backlog.md HTTPS item), so this is required for the
    widget to load at all, not just a nice-to-have. A manual edit to this
    *generated* file doesn't reliably survive: build/flutter is reused in
    place across ordinary builds (see _clear_stale_flutter_template's
    docstring) so a hand-patch technically persists build-to-build — right up
    until anything invalidates the template (a flet version bump,
    `--clear-cache`, a fresh checkout, or `_clear_stale_flutter_template`
    itself deciding to re-render for an unrelated reason), which silently
    regenerates this file from the unpatched upstream template and drops the
    edit with no error anywhere in the build output. That's exactly what
    happened before this function existed: the widget started failing with
    "Webpage not available" days after the manual patch was originally
    applied, with nothing in a normal build log pointing at why.
    """
    manifest = Path("build") / "flutter" / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
    try:
        text = manifest.read_text(encoding="utf-8")
    except OSError:
        return False
    if "usesCleartextTraffic" in text:
        return False
    patched = text.replace("<application\n", '<application\n        android:usesCleartextTraffic="true"\n', 1)
    if patched == text:
        return False
    manifest.write_text(patched, encoding="utf-8")
    return True


# Google Play wants a signed .aab (`flet build appbundle`), not the debug-
# signed .apk used for ad-hoc/Telegram distribution — see docs/backlog.md's
# former "Android release build/signing not set up" entry. Read from the
# environment rather than a checked-in file: the upload keystore is a real,
# irreplaceable credential (losing it blocks all future updates to the same
# Play listing), so it must never land in the repo or in build/flutter
# (regenerated freely, see _clear_stale_flutter_template's docstring).
_ANDROID_KEYSTORE_PATH_ENV = "RENAR_ANDROID_KEYSTORE_PATH"
_ANDROID_KEYSTORE_PASSWORD_ENV = "RENAR_ANDROID_KEYSTORE_PASSWORD"
_ANDROID_KEY_ALIAS_ENV = "RENAR_ANDROID_KEY_ALIAS"
_ANDROID_KEY_PASSWORD_ENV = "RENAR_ANDROID_KEY_PASSWORD"


def _patch_android_signing_config() -> bool:
    """Wire a release upload-key signing config into the generated Gradle
    build script, read from the four RENAR_ANDROID_* env vars above — same
    "empty = disabled" convention as brevo_api_key/ONESIGNAL_*. A no-op
    (returns False, build stays debug-signed like every ad-hoc .apk today)
    when any of the four is unset, so a checkout with no keystore configured
    keeps building exactly as before.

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
    if not all(
        os.environ.get(name)
        for name in (
            _ANDROID_KEYSTORE_PATH_ENV,
            _ANDROID_KEYSTORE_PASSWORD_ENV,
            _ANDROID_KEY_ALIAS_ENV,
            _ANDROID_KEY_PASSWORD_ENV,
        )
    ):
        return False
    gradle_file = Path("build") / "flutter" / "android" / "app" / "build.gradle.kts"
    try:
        text = gradle_file.read_text(encoding="utf-8")
    except OSError:
        return False
    if 'signingConfigs.getByName("release")' in text:
        return False  # already patched

    signing_configs_block = (
        "\n    signingConfigs {\n"
        '        create("release") {\n'
        f'            storeFile = System.getenv("{_ANDROID_KEYSTORE_PATH_ENV}")?.let {{ file(it) }}\n'
        f'            storePassword = System.getenv("{_ANDROID_KEYSTORE_PASSWORD_ENV}")\n'
        f'            keyAlias = System.getenv("{_ANDROID_KEY_ALIAS_ENV}")\n'
        f'            keyPassword = System.getenv("{_ANDROID_KEY_PASSWORD_ENV}")\n'
        "        }\n"
        "    }\n"
    )
    patched = text.replace(
        "// flet: android_signing \n",
        f"// flet: android_signing {signing_configs_block}",
        1,
    )
    patched = patched.replace(
        'signingConfig = signingConfigs.getByName("debug")',
        'signingConfig = signingConfigs.getByName("release")',
    )
    if patched == text:
        return False
    gradle_file.write_text(patched, encoding="utf-8")
    return True


def _resolve_flet_package_dir() -> Path | None:
    """The `flet` Flutter package lives in Dart's global pub-cache (fetched
    by `flutter pub get`, keyed by version — not vendored under build/flutter
    like main.dart), so its path isn't fixed relative to this project. Read
    it back out of build/flutter's own resolved package_config.json instead
    of hardcoding a pub-cache location, so `_patch_loading_page()` finds the
    right copy on any machine."""
    config_path = Path("build") / "flutter" / ".dart_tool" / "package_config.json"
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except OSError:
        return None
    for pkg in config.get("packages", []):
        if pkg.get("name") == "flet":
            return Path(url2pathname(urlparse(pkg["rootUri"]).path))
    return None


_LOADING_PAGE_MARKER = "// renar: branded loading_page.dart — see launcher.py's _patch_loading_page()"
# Material's own "no seed" defaults — reused wherever a theme has no
# explicit bgcolor of its own (built-in seed-only themes like Midnight/
# Light, and every custom theme, which never sets an explicit page bg
# either — see apply_custom_theme's page.bgcolor = None), so this pre-
# Python screen's fallback and main.py's own (see its splash_bg) are the
# same literal values, not independently invented ones.
_LOADING_PAGE_BG_LIGHT = "#fffbfe"
_LOADING_PAGE_BG_DARK = "#141218"


def _dart_color(hex_color: str) -> str:
    return f"0xFF{hex_color.lstrip('#').upper()}"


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
    fall back to _patch_loading_page()'s neutral grey bar instead.
    """
    import flet as ft

    from renar_frontend.branding.themes import THEMES

    table = []
    for name, spec in THEMES.items():
        is_light = spec["mode"] == ft.ThemeMode.LIGHT
        bg = spec.get("bgcolor") or (_LOADING_PAGE_BG_LIGHT if is_light else _LOADING_PAGE_BG_DARK)
        accent = spec.get("accents", {}).get("yellow")
        if not (isinstance(accent, str) and accent.startswith("#")):
            accent = None
        table.append((name, is_light, bg, accent))
    return table


def _branded_loading_page_dart() -> str:
    assets_dir = Path(__file__).resolve().parent / "assets"
    # icon_small.png is the pale mark (reads on a dark ground); icon_small_light.png
    # is the dark mark (reads on a light ground) — same pairing as icon.png/
    # icon_light.png elsewhere in this codebase, just the already-shrunk variant so
    # this doesn't inline a ~150KB PNG into a patched Dart source file for a 56dp mark.
    dark_bg_logo = base64.b64encode((assets_dir / "icon_small.png").read_bytes()).decode()
    light_bg_logo = base64.b64encode((assets_dir / "icon_small_light.png").read_bytes()).decode()

    from renar_frontend.branding.themes import CUSTOM_THEME_KEY, DEFAULT_THEME, THEME_KEY

    theme_entries = "\n".join(
        f"  '{name}': _ThemeSplash(isLight: {str(is_light).lower()}, bg: {_dart_color(bg)}, "
        f"accent: {_dart_color(accent) if accent else 'null'}),"
        for name, is_light, bg, accent in _theme_splash_table()
    )
    return f'''{_LOADING_PAGE_MARKER}
import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

const String _kLogoDarkBg = "{dark_bg_logo}";
const String _kLogoLightBg = "{light_bg_logo}";
final Uint8List _kLogoDarkBgBytes = base64Decode(_kLogoDarkBg);
final Uint8List _kLogoLightBgBytes = base64Decode(_kLogoLightBg);
// Fallback for a theme with no explicit bg of its own — matches
// launcher.py's _LOADING_PAGE_BG_LIGHT/DARK (Material's own "no seed"
// defaults), which main.py's splash_bg falls back to too.
const Color _kFallbackBgLight = Color({_dart_color(_LOADING_PAGE_BG_LIGHT)});
const Color _kFallbackBgDark = Color({_dart_color(_LOADING_PAGE_BG_DARK)});
// Neutral grey: used only when the saved theme's own accent can't be
// resolved here (see _ThemeSplash.accent's docstring in launcher.py) or
// before the async SharedPreferences read below resolves at all.
const Color _kNeutralAccentLight = Color(0xFF757575);
const Color _kNeutralAccentDark = Color(0xFFBDBDBD);

// SharedPreferences keys — literally the same strings branding/themes.py's
// apply_theme()/apply_custom_theme() write to (THEME_KEY/CUSTOM_THEME_KEY),
// read directly off the same on-device storage those write to via Flet's
// own SharedPreferencesService (see its shared_preferences.dart: plain
// prefs.setString(key, value), no added prefix) — so this screen can settle
// on the real saved theme itself instead of guessing, without waiting for
// Python to even start.
const String _kThemeKey = "{THEME_KEY}";
const String _kCustomThemeKey = "{CUSTOM_THEME_KEY}";
const String _kDefaultThemeName = "{DEFAULT_THEME}";

class _ThemeSplash {{
  final bool isLight;
  final int bg;
  final int? accent;
  const _ThemeSplash({{required this.isLight, required this.bg, this.accent}});
}}

// Generated from THEMES in branding/themes.py — see _theme_splash_table()'s
// docstring. Keep that the only place anyone edits; this is regenerated on
// every build.
const Map<String, _ThemeSplash> _kThemeSplash = {{
{theme_entries}
}};

class LoadingPage extends StatefulWidget {{
  final bool isLoading;
  final String message;

  const LoadingPage(
      {{super.key, required this.isLoading, required this.message}});

  @override
  State<LoadingPage> createState() => _LoadingPageState();
}}

class _LoadingPageState extends State<LoadingPage>
    with SingleTickerProviderStateMixin {{
  late final AnimationController _pulseController;
  // Guess the default theme until the async prefs read below resolves —
  // the common case (most installs are on the default theme, or freshly
  // installed with nothing saved yet), and unlike the neutral grey this
  // used to hold statically, it's already the *right* answer more often
  // than not, so the one-frame gap before _loadSavedTheme's setState lands
  // rarely reads as a color change at all.
  bool _isLight = _kThemeSplash[_kDefaultThemeName]!.isLight;
  Color _bg = Color(_kThemeSplash[_kDefaultThemeName]!.bg);
  Color? _accent = _kThemeSplash[_kDefaultThemeName]!.accent == null
      ? null
      : Color(_kThemeSplash[_kDefaultThemeName]!.accent!);

  @override
  void initState() {{
    super.initState();
    // Ticker only — the breath's phase comes from the wall clock in build()
    // below, not from this controller's value, so its duration just sets the
    // repaint cadence. One full breath (1800ms) keeps that cadence aligned
    // with the cycle being drawn.
    _pulseController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1800),
    )..repeat();
    _loadSavedTheme();
  }}

  Color _fromHex(String hex) {{
    final v = hex.startsWith('#') ? hex.substring(1) : hex;
    return Color(int.parse('FF$v', radix: 16));
  }}

  Future<void> _loadSavedTheme() async {{
    try {{
      final prefs = await SharedPreferences.getInstance();
      final customRaw = prefs.getString(_kCustomThemeKey);
      bool isLight;
      Color bg;
      Color? accent;
      if (customRaw != null) {{
        // Same shape apply_custom_theme()/build_theme_from_palette() read
        // in themes.py: {{"mode": "light"|"dark", "seed_color": "#rrggbb",
        // ...}}. page.bgcolor is always None for a custom theme (see
        // apply_custom_theme), so this always uses the fallback bg, exactly
        // like main.py's splash_bg does for the same reason.
        final custom = jsonDecode(customRaw) as Map<String, dynamic>;
        isLight = custom['mode'] == 'light';
        bg = isLight ? _kFallbackBgLight : _kFallbackBgDark;
        final seed = custom['seed_color'];
        accent = (seed is String && seed.startsWith('#')) ? _fromHex(seed) : null;
      }} else {{
        final name = prefs.getString(_kThemeKey) ?? _kDefaultThemeName;
        final entry = _kThemeSplash[name] ?? _kThemeSplash[_kDefaultThemeName]!;
        isLight = entry.isLight;
        bg = Color(entry.bg);
        accent = entry.accent == null ? null : Color(entry.accent!);
      }}
      if (!mounted) return;
      setState(() {{
        _isLight = isLight;
        _bg = bg;
        _accent = accent;
      }});
    }} catch (_) {{
      // Corrupt/unreadable prefs entry — keep the default-theme guess above
      // rather than crash the loading screen over a cosmetic read.
    }}
  }}

  @override
  void dispose() {{
    _pulseController.dispose();
    super.dispose();
  }}

  @override
  Widget build(BuildContext context) {{
    Widget? child;

    var theme = Theme.of(context);
    final accentColor = _accent ?? (_isLight ? _kNeutralAccentLight : _kNeutralAccentDark);
    final trackColor = accentColor.withValues(alpha: 0.14);

    // Show the brand whenever there is no *error* to show — which is both
    // while Flet is loading and, crucially, after it clears isLoading. That
    // flag drops the instant the client registers, well before Python has
    // painted anything, and with no views yet Flet renders this widget with
    // nothing in it: a blank screen. Staying up through that window is what
    // lets this one screen cover the whole wait (see main.py, which paints
    // no splash of its own on the platforms that get this patched file).
    //
    // `message` is not an error channel on its own: while isLoading is set,
    // Flet passes appStartupScreenMessage ("Starting Renar…") through it, so
    // keying purely off `message == ""` renders that perfectly normal status
    // text in the red error box below — which is exactly what it did on the
    // first attempt at this.
    final showBrand = widget.isLoading || widget.message == "";
    if (showBrand) {{
      final logoBytes = _isLight ? _kLogoLightBgBytes : _kLogoDarkBgBytes;
      // On mobile this is the *only* loading screen: it stays up for the
      // whole wait and main.py deliberately paints no splash of its own
      // there, so there is nothing to hand off to and no seam to hide. The
      // layout still mirrors main.py's splash (branding.pulsing_logo(72) + a
      // 130x3 indeterminate bar, no status text) because desktop and web —
      // which run a prebuilt client this patch never reaches — do show that
      // one, and the two shouldn't drift into looking like different apps.
      // See _patch_loading_page()'s docstring.
      child = Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          AnimatedBuilder(
            animation: _pulseController,
            builder: (context, _) {{
              // Phase comes from the wall clock rather than from how long
              // this screen has been up, and the curve is the same cosine
              // gen_logo_pulse_frames.py bakes into the frames
              // branding.pulsing_logo() plays. Python's splash derives its
              // frame from that same clock, so when Flutter swaps this
              // screen for that one the mark is already the size the next
              // screen is about to draw it — without this it snapped back
              // to the start of the breath at the hand-off, which read as
              // the loading screen reloading itself partway through.
              // Scale only: those frames carry no opacity ramp, so fading
              // here would make the logo jump in brightness at that swap.
              // Quantized to the same 24 steps the frame set is baked at
              // (gen_logo_pulse_frames.py's FRAMES) rather than drawn
              // continuously, so the two screens render the *same* size at
              // any given instant — drawn smoothly here, this side would sit
              // up to half a frame ahead of the frame Python is showing and
              // the mark would still twitch as they traded places.
              final t = (DateTime.now().millisecondsSinceEpoch % 1800) / 1800.0;
              final step = (t * 24).floor() / 24.0;
              return Transform.scale(
                scale: 1.0 + 0.08 * (1 - math.cos(2 * math.pi * step)) / 2,
                child: Image.memory(logoBytes, width: 72, height: 72),
              );
            }},
          ),
          const SizedBox(height: 12),
          SizedBox(
            width: 130,
            height: 3,
            // value: null (indeterminate) — there is no real
            // fraction-complete to report for an interpreter cold boot, so a
            // moving-but-unquantified bar is the honest signal rather than a
            // fabricated percentage. year2023: true opts out of Material 3's
            // newer indicator, which animates its fill in from 0 on every
            // fresh mount; the classic style paints straight away, which
            // matters wherever this widget gets rebuilt mid-wait.
            child: LinearProgressIndicator(
              value: null,
              minHeight: 3,
              year2023: true,
              backgroundColor: trackColor,
              valueColor: AlwaysStoppedAnimation<Color>(accentColor),
            ),
          ),
        ],
      );
    }} else {{
      child = Container(
        margin: const EdgeInsets.all(20),
        padding: const EdgeInsets.all(10),
        decoration: BoxDecoration(
            color: theme.colorScheme.errorContainer,
            borderRadius: BorderRadius.circular(8)),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          Icon(Icons.error_outline,
              color: theme.colorScheme.onErrorContainer, size: 30),
          const SizedBox(width: 8),
          Flexible(
              child: SelectionArea(
                  child: Text(
            widget.message,
            softWrap: true,
            style: theme.textTheme.bodySmall!
                .copyWith(color: theme.colorScheme.onErrorContainer),
          )))
        ]),
      );
    }}

    return Scaffold(
      backgroundColor: Colors.transparent,
      body: Container(
          alignment: Alignment.center,
          color: showBrand ? _bg : theme.colorScheme.surface,
          child: child),
    );
  }}
}}
'''


def _patch_loading_page() -> bool:
    """Flet's own FletApp startup screen (shown once Flutter has connected
    but before main.py's first page.update() — a *different*, later gap than
    _patch_startup_screen's, which only covers the boot screen before that
    connection exists) ships as a stock Material spinner + plain text on
    Flutter's own default theme colors, not ours. Unlike the native OS-level
    splash below it (a static image baked at build time — genuinely can't
    read anything at runtime, see pyproject.toml's [tool.flet.splash]
    comment), this one runs as real Dart code after the Flutter engine and
    its plugin channels are up, just before Python's own isolate starts —
    so it reads the saved theme (renar.theme / renar.custom_theme) straight
    out of SharedPreferences itself and renders in the real theme, not a
    generic or neutral placeholder. See _theme_splash_table()'s and
    _branded_loading_page_dart()'s docstrings for how.

    Patches the flet package's actual resolved copy in Dart's pub-cache
    (found via package_config.json — see _resolve_flet_package_dir), not a
    machine-specific hardcoded path, so this reproduces on any dev machine
    the same way `flutter pub get` does. That cache is global and outlives
    a single project's build/ directory, so once patched for a given flet
    version it stays patched — this only does real work again after a flet
    version bump repopulates the cache entry. Idempotent either way: a file
    already carrying identical content (including the generated theme
    table — see _theme_splash_table()) is left untouched.
    """
    package_dir = _resolve_flet_package_dir()
    if package_dir is None:
        return False
    target = package_dir / "lib" / "src" / "widgets" / "loading_page.dart"
    try:
        current = target.read_text(encoding="utf-8")
    except OSError:
        return False
    desired = _branded_loading_page_dart()
    if current == desired:
        return False
    target.write_text(desired, encoding="utf-8")
    return True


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


def _verify_android_dependencies_bundled(target_platform: str, requested_archs: list[str]) -> None:
    # Bundling third-party deps (flet, httpx, certifi, ...) into an Android
    # build goes through a separate Gradle task in the serious_python_android
    # plugin (zipSitePackages_<abi>) that produces lib/<abi>/libpythonsitepackages.so
    # — a distinct file from the generic libpythonbundle.so (just the Python
    # stdlib, present even when this is missing). That task silently no-ops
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
    for apk_path in sorted(apk_dir.glob("*.apk")):
        apk_abi = next((abi for abi in _ANDROID_ABIS if abi in apk_path.stem), None)
        if requested_archs and apk_abi is not None and apk_abi not in requested_archs:
            # --arch restricted *packaging* to other ABI(s); --split-per-abi
            # still produces a Gradle output for every ABI in the plugin's
            # hardcoded abiFilters regardless, so this one was never meant to
            # carry a real site-packages bundle in this particular build.
            continue
        with zipfile.ZipFile(apk_path) as apk:
            site_pkg_libs = [
                name
                for name in apk.namelist()
                if name.startswith("lib/") and name.endswith("/libpythonsitepackages.so")
            ]
            if not site_pkg_libs:
                raise SystemExit(
                    f"{apk_path}: no lib/*/libpythonsitepackages.so bundled — third-party "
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


def _kill_stale_dev_processes() -> None:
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
    try:
        flet_windows = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq flet.exe", "/NH"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except OSError:
        return
    if "flet.exe" in flet_windows.stdout:
        return  # a real window is open — nothing here is provably orphaned

    own_pid = os.getpid()
    app_marker = str(Path(sys.executable).resolve().parent / "app.exe").lower()
    try:
        procs = subprocess.run(
            ["wmic", "process", "where", "name='python.exe'", "get", "ProcessId,ParentProcessId,CommandLine"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except OSError:
        return
    candidates: list[tuple[int, str]] = []
    parent_of: dict[int, int] = {}
    for line in procs.stdout.splitlines():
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
        subprocess.run(["taskkill", "/PID", pid_str, "/T", "/F"], capture_output=True)


def main() -> None:
    load_dotenv(find_dotenv(usecwd=True))
    _clear_stale_build_output()
    _kill_stale_dev_processes()
    args = sys.argv[1:]
    if "--port" not in args and "-p" not in args:
        args = ["--port", os.environ.get("RENAR_FRONTEND_PORT", DEFAULT_PORT), *args]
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
            os.environ["RENAR_FRONTEND_PORT"] = args[args.index(flag) + 1]
            break

    from .serve_web import run

    run()


_TELEGRAM_MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # Bot API sendDocument hard limit
_TELEGRAM_KEYRING_SERVICE = "renar-frontend-telegram"


def _project_version(pyproject_path: Path) -> str:
    try:
        with pyproject_path.open("rb") as f:
            return tomllib.load(f)["project"]["version"]
    except (OSError, KeyError):
        return "unknown"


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
    apk_dir = Path("build") / "apk"
    apk_path = next(
        (p for p in sorted(apk_dir.glob("*.apk")) if "arm64-v8a" in p.stem),
        next(iter(sorted(apk_dir.glob("*.apk"))), None),
    )
    if apk_path is None:
        raise SystemExit(f"--tg: no .apk found under {apk_dir}")
    size = apk_path.stat().st_size
    if size > _TELEGRAM_MAX_UPLOAD_BYTES:
        raise SystemExit(f"--tg: {apk_path} is {size / 1024 / 1024:.1f} MB, over Telegram's 50 MB sendDocument limit")
    frontend_version = _project_version(Path("pyproject.toml"))
    backend_version = _project_version(Path(__file__).resolve().parents[3] / "renar-backend" / "pyproject.toml")
    caption = f"📦 <b>Renar</b>\n<b>Frontend:</b> v{frontend_version}\n<b>Backend:</b> v{backend_version}"
    if message:
        caption = f"{caption}\n\n{message}"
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

    load_dotenv(find_dotenv(usecwd=True))
    _clear_app_pycache()
    _stamp_app_version()
    _stamp_api_url()
    _clear_stale_flutter_template()
    _clear_package_hash()
    _stage_flutter_extensions()
    raw_args = sys.argv[1:]
    send_to_telegram = "--tg" in raw_args
    tg_message = None
    skip_indices: set[int] = set()
    if send_to_telegram:
        tg_index = raw_args.index("--tg")
        skip_indices.add(tg_index)
        # Everything after --tg up to the next flag is a free-text message to
        # send alongside the APK, e.g. `uv run build apk --tg fixed the crash`.
        message_tokens = []
        i = tg_index + 1
        while i < len(raw_args) and not raw_args[i].startswith("-"):
            message_tokens.append(raw_args[i])
            skip_indices.add(i)
            i += 1
        tg_message = " ".join(message_tokens) or None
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
    target_platform = next((a for a in args if not a.startswith("-")), None)
    requested_archs = []
    if "--arch" in args:
        i = args.index("--arch") + 1
        while i < len(args) and not args[i].startswith("-"):
            requested_archs.append(args[i])
            i += 1
    sys.argv = ["flet", "build", *args]
    _run_flet_build()
    startup_screen_patched = _patch_startup_screen()
    loading_page_patched = _patch_loading_page()
    manifest_patched = _patch_android_manifest()
    signing_patched = _patch_android_signing_config()
    if startup_screen_patched or loading_page_patched or manifest_patched or signing_patched:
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
    if send_to_telegram:
        if target_platform != "apk":
            raise SystemExit("--tg is only supported for `uv run build apk`")
        _send_apk_to_telegram(tg_message)
