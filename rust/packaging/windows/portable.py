#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 14:19:29.234766
Revised: 2026/12/29 01:20:03.478295

Builds the Windows release's portable form: the zip Renar has always shipped, searched for build-machine paths, with its
BLAKE3 checksum and release signature. The installer is build_installer.py's.

    python packaging/windows/portable.py [--exe <built exe>] [--out <folder>] [--release-key <file.gpg>]
                                      [--old-updater-copy] [--unsigned] [--trial]

Writes dist/renar-<version>-windows-x86_64-portable.zip (.b3, .minisig). The zip holds the program at its root, with no
folder around it: unpack it anywhere and open it; nothing is installed. The program keeps the name the Flet releases
gave it (PROGRAM): the README's instructions, people's shortcuts, and the Flet copies' own updater all start it by that
name.

`--old-updater-copy` also writes the same bytes as renar-<version>-windows-x64-portable.zip with a checksum and a
signature of its own. That is the name the Flet copies' updater (0.28.0 to 0.30.0) looks for in a release; with it
there, their "Update and restart" swaps their folder for this zip's files and starts PROGRAM.

`--unsigned` leaves the release signature out: GitHub builds the release, and the maintainer signs it later. `--trial`
is for trying the build: no signature either, and any https server in RENAR_BUILD_API_URL, not only the production one.
"""

import argparse
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import release_env  # packaging/, found through the path above
import stamps
from release_files import finish, release_key

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "crates" / "app" / "renar"
PROGRAM = "renar-frontend.exe"
TARGET = "windows-x86_64"  # as the shared rules name it, and `WINDOWS` in crates/platform/update/src/target.rs
OLD_UPDATER_TARGET = "windows-x64"  # the Flet releases' name for it, which only their own updater still asks for
CHANNEL = "windows"
# every entry gets this date, so the same program always makes the same zip
ZIP_DATE = (2026, 1, 1, 0, 0, 0)
_log = logging.getLogger("packaging.windows.portable")


def zip_name(version: str) -> str:
    """The download's name: the target, and that it is the portable form."""
    return f"renar-{version}-{TARGET}-portable.zip"


def old_updater_name(version: str) -> str:
    """The name the Flet copies' updater asks a release for."""
    return f"renar-{version}-{OLD_UPDATER_TARGET}-portable.zip"


def built_exe() -> Path:
    """Where dx leaves the release program."""
    target_dir = Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "target"))
    return target_dir / "dx" / "renar-rust" / "release" / "windows" / "app" / "renar-rust.exe"


def build_exe(server: str) -> Path:
    """dx's release build for `server`, stamped as the Windows release and with this machine's paths remapped."""
    env = stamps.stamped(release_env.release_env(), server, CHANNEL, TARGET)
    # the app shows every package's license; the list isn't in the repository
    subprocess.run([sys.executable, ROOT / "scripts" / "app_licenses.py", "--system", "windows"], check=True)
    command = ["dx", "build", "--platform", "desktop", "--release"]
    _log.info("+ %s", " ".join(command))
    subprocess.run(command, cwd=APP, check=True, env=env)
    exe = built_exe()
    if not exe.is_file():
        raise SystemExit(f"dx left no {exe}")
    return exe


def staged(exe: Path, stage: Path) -> list[Path]:
    """The files the zip holds, in the new folder `stage`: the program under its release name, the license, and dx's
    `assets` folder when the build made one."""
    stage.mkdir(parents=True)
    program = stage / PROGRAM
    shutil.copyfile(exe, program)
    release_env.scrub(program)
    shutil.copyfile(ROOT.parent / "LICENSE", stage / "LICENSE.txt")
    assets = exe.parent / "assets"
    if assets.is_dir() and any(assets.iterdir()):
        shutil.copytree(assets, stage / "assets")
    return sorted(path for path in stage.rglob("*") if path.is_file())


def write_zip(files: list[Path], stage: Path, out: Path) -> Path:
    """`files` at the root of the zip `out`, each with the same date and plain permissions."""
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            entry = zipfile.ZipInfo(path.relative_to(stage).as_posix(), date_time=ZIP_DATE)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = (0o755 if path.suffix == ".exe" else 0o644) << 16
            archive.writestr(entry, path.read_bytes())
    return out


def settle(args: argparse.Namespace) -> tuple[str, Path | None]:
    """The server to build for and the signing key, or None without a signature. Asked for before the long build."""
    server = (stamps.trial_url if args.trial else stamps.release_url)(os.environ)
    return server, None if args.trial or args.unsigned else release_key(args.release_key)


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the Windows portable zip.")
    parser.add_argument("--exe", type=Path, help="an already built program (skips the build)")
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--release-key", type=Path, help="the GPG-encrypted signing key (default: RENAR_RELEASE_KEY)")
    parser.add_argument("--old-updater-copy", action="store_true", help="also the name the Flet copies update from")
    parser.add_argument("--unsigned", action="store_true", help="no release signature: it is signed later")
    parser.add_argument("--trial", action="store_true", help="no release signature, any server")
    return parser.parse_args()


def main() -> None:
    args = arguments()
    version = stamps.workspace_version()
    server, signing_key = settle(args)
    exe = args.exe or build_exe(server)
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="renar-portable-") as scratch:
        stage = Path(scratch) / "zip"
        made = [write_zip(staged(exe, stage), stage, args.out / zip_name(version))]
    release_env.check(made[0])  # before it is signed or copied: a leaked path never ships
    release_env.check_server(made[0], server)
    if args.old_updater_copy:
        made.append(Path(shutil.copyfile(made[0], args.out / old_updater_name(version))))
    finish(made, signing_key)
    for path in made:
        sys.stdout.write(f"{path}\n")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    main()
