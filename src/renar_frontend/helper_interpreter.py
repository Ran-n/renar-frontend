#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 13:00:00.000000
Revised: 2026/12/10 12:53:18.147421

Shipping the interpreter the desktop updater's helper runs in (Windows builds).

The helper cannot run in the Flet runner: the runner opens its window before any Python starts, and its Dart host
sends every argument into developer mode (its first argument becomes a page URL). So the build copies the Python
interpreter of the build's own Python, `python.exe`, beside the app's code; it loads the runtime DLL the app ships
(`pythonNNN.dll`, which differs in bytes from the build Python's copy). `update/helper.py` runs it with a bootstrap.
"""

import logging
import shutil
import subprocess
from pathlib import Path

_log = logging.getLogger(__name__)

HELPER_PYTHON_ROOT = Path("build") / "flutter" / "build"
HELPER_INTERPRETER = "python.exe"
_VERSION_PROBE = "import sys; print('.'.join(map(str, sys.version_info[:3])))"


def interpreter_version(exe: Path) -> str:
    """The version the interpreter reports when it runs from its own folder, i.e. with the runtime DLL beside it."""
    done = subprocess.run(
        [str(exe), "-I", "-c", _VERSION_PROBE], cwd=exe.parent, capture_output=True, text=True, timeout=60, check=False
    )
    if done.returncode != 0 or not done.stdout.strip():
        raise SystemExit(f"{exe} does not start from its own folder (exit {done.returncode}): {done.stderr.strip()}")
    return done.stdout.strip()


def ship_helper_interpreter(output: Path, python_root: Path = HELPER_PYTHON_ROOT) -> bool:
    """Copy the build's Python interpreter into `output` (a Windows build's folder). Returns whether a copy was made.

    The copy must run on the runtime the app ships: it is started from `output` and must report the same version as
    the build's Python. A mismatch, a missing runtime or no build Python stops the build.
    """
    if not output.is_dir():
        raise SystemExit(f"{output} is missing: the desktop updater's helper interpreter can't be shipped")
    sources = sorted(python_root.glob(f"build_python_*/python/{HELPER_INTERPRETER}"))
    if not sources:
        raise SystemExit(f"no build Python under {python_root}: the desktop updater's helper can't run")
    source = sources[-1]
    if len(sorted(output.glob("python3[0-9][0-9].dll"))) != 1:  # the versioned runtime (python314.dll), not python3.dll
        raise SystemExit(f"{output} holds no single runtime DLL: refusing to ship a helper interpreter")
    target = output / HELPER_INTERPRETER
    wanted = interpreter_version(source)
    if target.is_file() and _same_bytes(target, source) and interpreter_version(target) == wanted:
        return False
    shutil.copyfile(source, target)
    found = interpreter_version(target)
    if found != wanted:
        target.unlink(missing_ok=True)
        raise SystemExit(f"the app's runtime reports Python {found}, the build's Python {wanted}: refusing to ship")
    _log.info("shipped the helper interpreter %s (Python %s) from %s", target, found, source)
    return True


def _same_bytes(a: Path, b: Path) -> bool:
    return a.stat().st_size == b.stat().st_size and a.read_bytes() == b.read_bytes()
