#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:45:14.777625
Revised: 2026/12/28 05:34:29.858709

Builds the Windows release's installer, the file installed copies update themselves with: Inno Setup 6 packs the same
program as the portable zip, with its BLAKE3 checksum and release signature beside it.

    python packaging/windows/build_installer.py [--exe <built exe>] [--out <folder>] [--release-key <file.gpg>]
                                             [--unsigned] [--trial]

Writes dist/renar-<version>-windows-x86_64-setup.exe (.b3, .minisig). What it installs, for whom and how an update runs
it is renar.iss's. The program is installed as renar.exe; only the portable zip keeps the Flet releases' name.

`--exe` takes a program that is already built, dx's `assets` folder beside it if it made one: after portable.py, give it
the exe portable.py built, so both files hold the very same program. `--unsigned` and `--trial` are portable.py's.
Needs Inno Setup 6 (winget install JRSoftware.InnoSetup).
"""

import argparse
import logging
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import portable  # packaging/windows/ and packaging/, found through the paths above
import release_env
import stamps
from release_files import finish

SCRIPT = Path(__file__).resolve().parent / "renar.iss"


def setup_base(version: str) -> str:
    """The installer's name without its ending, as Inno Setup takes it."""
    return f"renar-{version}-{portable.TARGET}-setup"


def find_iscc() -> Path:
    """Inno Setup's compiler: on PATH, else where its per-user or its all-users install puts it."""
    if found := shutil.which("ISCC"):
        return Path(found)
    local, machine = os.environ.get("LOCALAPPDATA"), os.environ.get("PROGRAMFILES(X86)")
    folders = [Path(local) / "Programs" / "Inno Setup 6"] if local else []
    folders += [Path(machine) / "Inno Setup 6"] if machine else []
    for folder in folders:
        if (folder / "ISCC.exe").is_file():
            return folder / "ISCC.exe"
    raise SystemExit("no Inno Setup compiler (ISCC.exe): winget install JRSoftware.InnoSetup")


def license_for_inno(stage: Path) -> Path:
    """The staged license, rewritten with a byte-order mark: Inno Setup reads a .txt without one as ANSI."""
    text = stage / "LICENSE.txt"
    text.write_text(text.read_text(encoding="utf-8"), encoding="utf-8-sig")
    return text


def defines(version: str, stage: Path, out: Path) -> dict[str, str]:
    """What renar.iss is given: the staged files, and where the installer goes. The assets only when there are some."""
    values = {
        "AppVersion": version,
        "ProgramFile": str(stage / portable.PROGRAM),
        "LicenseText": str(stage / "LICENSE.txt"),
        "OutputDir": str(out.resolve()),
        "OutputBase": setup_base(version),
    }
    assets = stage / "assets"
    return {**values, "AssetsFolder": str(assets)} if assets.is_dir() else values


def compile_command(iscc: Path, values: dict[str, str]) -> list[str]:
    """Inno Setup's command line for renar.iss with `values`."""
    return [str(iscc), "/Q", *(f"/D{name}={value}" for name, value in values.items()), str(SCRIPT)]


def build_installer(exe: Path, version: str, out: Path, server: str) -> Path:
    """The installer of the built program `exe`, in `out`. A leaked path in the program, or another server than
    `server`, stops it before it is packed: nothing can be looked for in the installer itself."""
    iscc = find_iscc()
    with tempfile.TemporaryDirectory(prefix="renar-installer-") as scratch:
        stage = Path(scratch) / "app"
        portable.staged(exe, stage)
        release_env.check(stage / portable.PROGRAM)
        release_env.check_server(stage / portable.PROGRAM, server)
        license_for_inno(stage)
        subprocess.run(compile_command(iscc, defines(version, stage, out)), check=True)
    installer = out / f"{setup_base(version)}.exe"
    if not installer.is_file():
        raise SystemExit(f"ISCC left no {installer}")
    release_env.check(installer)
    return installer


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the Windows installer.")
    parser.add_argument("--exe", type=Path, help="an already built program (skips the build)")
    parser.add_argument("--out", type=Path, default=portable.ROOT / "dist")
    parser.add_argument("--release-key", type=Path, help="the GPG-encrypted signing key (default: RENAR_RELEASE_KEY)")
    parser.add_argument("--unsigned", action="store_true", help="no release signature: it is signed later")
    parser.add_argument("--trial", action="store_true", help="no release signature, any server")
    return parser.parse_args()


def main() -> None:
    args = arguments()
    version = stamps.workspace_version()
    find_iscc()  # this and the key before the long build, so a missing one fails at once
    server, signing_key = portable.settle(args)
    exe = args.exe or portable.build_exe(server)
    args.out.mkdir(parents=True, exist_ok=True)
    installer = build_installer(exe, version, args.out, server)
    finish([installer], signing_key)
    sys.stdout.write(f"{installer}\n")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    main()
