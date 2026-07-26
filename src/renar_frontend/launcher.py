#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.788958
Revised: 2026/07/24 11:07:20.480022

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
_LOADING_PAGE_BG_LIGHT = "0xFFFBF1C7"  # matches pyproject.toml's [tool.flet.splash] color
_LOADING_PAGE_BG_DARK = "0xFF282828"  # matches pyproject.toml's [tool.flet.splash] dark_color


def _branded_loading_page_dart() -> str:
    assets_dir = Path(__file__).resolve().parent / "assets"
    # icon_small.png is the pale mark (reads on a dark ground); icon_small_light.png
    # is the dark mark (reads on a light ground) — same pairing as icon.png/
    # icon_light.png elsewhere in this codebase, just the already-shrunk variant so
    # this doesn't inline a ~150KB PNG into a patched Dart source file for a 56dp mark.
    dark_bg_logo = base64.b64encode((assets_dir / "icon_small.png").read_bytes()).decode()
    light_bg_logo = base64.b64encode((assets_dir / "icon_small_light.png").read_bytes()).decode()
    return f'''{_LOADING_PAGE_MARKER}
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';

const String _kLogoDarkBg = "{dark_bg_logo}";
const String _kLogoLightBg = "{light_bg_logo}";
final Uint8List _kLogoDarkBgBytes = base64Decode(_kLogoDarkBg);
final Uint8List _kLogoLightBgBytes = base64Decode(_kLogoLightBg);
const Color _kBgLight = Color({_LOADING_PAGE_BG_LIGHT});
const Color _kBgDark = Color({_LOADING_PAGE_BG_DARK});
// branding.themes' default (gruvbox) theme's primary/on_surface tokens —
// this widget renders before Python can tell Flutter the real page.theme,
// same limitation the two colors above already have.
const Color _kBarFillLight = Color(0xFFB57614);
const Color _kBarFillDark = Color(0xFFFABD2F);
const Color _kBarTrackLight = Color(0x247C6F64);
const Color _kBarTrackDark = Color(0x24A89984);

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

  @override
  void initState() {{
    super.initState();
    // Half-cycle 900ms, scale 1.0->1.08, opacity 0.88->1.0 — matches
    // branding.pulsing_logo()'s Python-side splash, so the logo doesn't
    // visibly change rhythm at the hand-off from this screen to that one.
    _pulseController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 900),
    )..repeat(reverse: true);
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
    var isDark = theme.brightness == Brightness.dark;

    if (widget.isLoading) {{
      final logoBytes = isDark ? _kLogoDarkBgBytes : _kLogoLightBgBytes;
      // Mirrors main.py's own splash (branding.pulsing_logo(72) + a
      // ProgressBar parked at 0.55 + a blank status line) exactly — same
      // logo size, same bar position/value/colors, no message text (Python's
      // own splash starts blank too) — so this screen and Python's first
      // paint read as one continuous screen instead of two back-to-back
      // loading screens. See _patch_loading_page()'s docstring.
      child = Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          AnimatedBuilder(
            animation: _pulseController,
            builder: (context, _) {{
              final t = _pulseController.value;
              return Opacity(
                opacity: 0.88 + (0.12 * t),
                child: Transform.scale(
                  scale: 1.0 + (0.08 * t),
                  child: Image.memory(logoBytes, width: 72, height: 72),
                ),
              );
            }},
          ),
          const SizedBox(height: 12),
          SizedBox(
            width: 130,
            height: 3,
            // value: null (indeterminate) + year2023: true matches main.py's
            // own splash_bar exactly — no fabricated percentage for a wait
            // neither screen can actually measure, and the classic (pre-M3)
            // indicator style so this doesn't animate its fill in from 0 the
            // instant Python's own fresh ProgressBar widget replaces this
            // one, which the newer style does on every mount.
            child: LinearProgressIndicator(
              value: null,
              minHeight: 3,
              year2023: true,
              backgroundColor: isDark ? _kBarTrackDark : _kBarTrackLight,
              valueColor: AlwaysStoppedAnimation<Color>(
                  isDark ? _kBarFillDark : _kBarFillLight),
            ),
          ),
        ],
      );
    }} else if (widget.message != "") {{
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
          color: widget.isLoading
              ? (isDark ? _kBgDark : _kBgLight)
              : theme.colorScheme.surface,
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
    Flutter's own default theme colors, not ours — Flutter can't know
    page.theme_mode until Python responds, same limitation pyproject.toml's
    [tool.flet.splash] colors already documents for the native splash below
    it. Swap it for our own pulsing logo + brand colors instead of leaving
    it generic.

    Patches the flet package's actual resolved copy in Dart's pub-cache
    (found via package_config.json — see _resolve_flet_package_dir), not a
    machine-specific hardcoded path, so this reproduces on any dev machine
    the same way `flutter pub get` does. That cache is global and outlives
    a single project's build/ directory, so once patched for a given flet
    version it stays patched — this only does real work again after a flet
    version bump repopulates the cache entry. Idempotent either way: a file
    already carrying _LOADING_PAGE_MARKER is left untouched.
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


def main() -> None:
    load_dotenv(find_dotenv(usecwd=True))
    _clear_stale_build_output()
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
    args = ["--split-per-abi" if a == "--split" else a for a in sys.argv[1:]]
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
    if startup_screen_patched or loading_page_patched:
        # main.dart/loading_page.dart only just got patched by the calls
        # above (first build ever, or whatever last invalidated them — a
        # flet-version bump for main.dart, a flet-version bump repopulating
        # the pub-cache entry for loading_page.dart) — that first build
        # already compiled from the unpatched files, so rebuild once more
        # now that the patch is in place. A no-op on every later build: both
        # patches are idempotent and find nothing left to change, so this
        # branch is skipped.
        _run_flet_build()
    _verify_android_dependencies_bundled(target_platform, requested_archs)
