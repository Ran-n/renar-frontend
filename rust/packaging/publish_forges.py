#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:52:31.669367
Revised: 2026/12/25 13:52:31.669367

The maintainer's part of a release, after the tag `v<version>` is pushed and GitHub's workflow has drafted the release
with the Windows setup and zip (docs/development.md, "Releasing"). Run from the tag's checkout, one step at a time:

    python packaging/publish_forges.py <step> [--dist <folder>] [--key <file.gpg>] [--dry-run]

    fetch     the draft's files into dist/, each checked against its .b3 and its build attestation
    sign      the release signature for the fetched files (RENAR_RELEASE_KEY or --key)
    check     every file of the release is in dist/ with its .b3 and .minisig
    github    the Android files and every signature go to the draft, which is then published
    gitlab    the same release, with every file, on GitLab

Between `sign` and `check` come packaging/android/release.py (the upload key is only on this PC) and, after `gitlab`,
packaging/publish_backend.py. `--dry-run` prints the forge commands without running them. Nothing here builds.
"""

import argparse
import logging
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import blake3
import stamps
from release_files import beside, finish, release_key
from release_notes import notes

REPO = "Ran-n/renar-frontend"
PROOFS = (".b3", ".minisig")
_log = logging.getLogger("packaging.publish_forges")


def android_names(version: str) -> list[str]:
    """The APKs packaging/android/release.py makes. Its bundle is Google Play's and goes to no forge."""
    return [f"renar-{version}-{label}.apk" for label in (*stamps.OFFSET, "universal")]


def windows_names(version: str, dist: Path) -> list[str]:
    """The files GitHub's workflow makes: the setup (the one installed copies update from), the portable zip, and its
    copy for the Flet copies' updater when the draft has one."""
    names = [f"renar-{version}-windows-x86_64-{form}" for form in ("setup.exe", "portable.zip")]
    copy = f"renar-{version}-windows-x64-portable.zip"
    return [*names, copy] if (dist / copy).is_file() else names


def run(command: list[str]) -> None:
    """Runs `command`, shown first."""
    _log.info("+ %s", " ".join(command))
    subprocess.run(command, check=True)


def show(command: list[str]) -> None:
    """Only shows `command`: what `--dry-run` does with a forge command."""
    _log.info("would run: %s", " ".join(command))


def checksum_holds(path: Path) -> bool:
    """Whether `path` has the BLAKE3 hash its `.b3` names."""
    named = beside(path, ".b3").read_text(encoding="utf-8").split()[0].lower()
    return blake3.blake3(path.read_bytes()).hexdigest() == named


def fetch(version: str, dist: Path) -> list[Path]:
    """The draft's Windows files, each checked against its checksum and against what the workflow built."""
    dist.mkdir(parents=True, exist_ok=True)
    pattern = f"renar-{version}-windows-*"
    run(["gh", "release", "download", f"v{version}", "-R", REPO, "--dir", str(dist), "-p", pattern, "--clobber"])
    files = [dist / name for name in windows_names(version, dist)]
    for path in files:
        if not checksum_holds(path):
            raise SystemExit(f"{path.name} doesn't match its .b3: sign nothing")
        run(["gh", "attestation", "verify", str(path), "--repo", REPO])
    return files


def complete(version: str, dist: Path) -> list[Path]:
    """Every file of the release with its proofs; stops naming what is missing or doesn't match its checksum."""
    files = [dist / name for name in (*android_names(version), *windows_names(version, dist))]
    wanted = [path for file in files for path in (file, *(beside(file, ending) for ending in PROOFS))]
    missing = [path.name for path in wanted if not path.is_file()]
    if missing:
        raise SystemExit(f"{dist} lacks {', '.join(missing)}")
    wrong = [file.name for file in files if not checksum_holds(file)]
    if wrong:
        raise SystemExit(f"these don't match their .b3: {', '.join(wrong)}")
    _log.info("%d files, each with its .b3 and .minisig", len(files))
    return wanted


def github(version: str, dist: Path, forge: Callable[[list[str]], None]) -> None:
    """What the draft lacks goes up (the Android files, and the Windows files' signatures), then it is published."""
    everything = complete(version, dist)
    drafted = {name for file in windows_names(version, dist) for name in (file, f"{file}.b3")}
    upload = [str(path) for path in everything if path.name not in drafted]
    forge(["gh", "release", "upload", f"v{version}", "-R", REPO, *upload])
    forge(["gh", "release", "edit", f"v{version}", "-R", REPO, "--draft=false", "--latest"])


def gitlab(version: str, dist: Path, forge: Callable[[list[str]], None]) -> None:
    """The same release on GitLab, with every file: the apps ask it too."""
    everything = [str(path) for path in complete(version, dist)]
    text = dist / "notes.md"
    text.write_text(notes(f"v{version}"), encoding="utf-8", newline="\n")
    create = ["glab", "release", "create", f"v{version}", "-R", REPO, "--name", f"Renar {version}"]
    forge([*create, "--notes-file", str(text), *everything])


def main() -> None:
    parser = argparse.ArgumentParser(description="Sign and publish a release.")
    parser.add_argument("step", choices=("fetch", "sign", "check", "github", "gitlab"))
    parser.add_argument("--dist", type=Path, default=stamps.ROOT / "dist")
    parser.add_argument("--key", type=Path, help="the GPG-encrypted signing key (default: RENAR_RELEASE_KEY)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    version = stamps.workspace_version()
    if args.step == "fetch":
        fetch(version, args.dist)
    elif args.step == "sign":
        key = release_key(args.key)
        files = [args.dist / name for name in windows_names(version, args.dist)]
        if not all(checksum_holds(path) for path in files):
            raise SystemExit("a fetched file doesn't match its .b3: sign nothing")
        finish(files, key)
    elif args.step == "check":
        complete(version, args.dist)
    elif args.step == "github":
        github(version, args.dist, show if args.dry_run else run)
    else:
        gitlab(version, args.dist, show if args.dry_run else run)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(main())
