#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.788958
Revised: 2026/07/18 00:26:58.191408

`uv run app` / `uv run web` / `uv run build` — wrap `flet run` / `flet build`.

The flet CLI only takes the port via -p/--port (it ignores
FLET_SERVER_PORT and pyproject, and picks a random free port
without the flag), so this entry point bridges
RENAR_FRONTEND_PORT -> --port. Extra flet run args pass
through, e.g.: uv run app --web
"""

import os
import platform
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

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
    sys.argv = ["flet", "build", *args]
    from flet.cli import main as flet_main

    flet_main()
