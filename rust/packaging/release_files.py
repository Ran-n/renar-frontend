#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:52:31.921239
Revised: 2026/12/28 05:34:29.557800

What every release file gets beside it: a BLAKE3 checksum (`<file>.b3`, b3sum's format, so `b3sum --check` reads it)
and a signature in minisign's format (`<file>.minisig`, by `renar-sign`), whose trusted comment is the statement the
installed apps check: `renar-release-v2 version:<v> file:<name> blake3:<hash>`.

The signing key never rests in a plain file and is never looked for: its GPG-encrypted file is named by `--key` or
RENAR_RELEASE_KEY and decrypted straight into `renar-sign sign -`. The signing tool is RENAR_SIGN_TOOL (a command
line, run in the workspace), by default the workspace's own `renar-sign`.

    python packaging/release_files.py [--key <file.gpg>] <file>...    checksums and signs each file
    python packaging/release_files.py --unsigned <file>...            checksums only
"""

import argparse
import logging
import os
import shlex
import subprocess
from pathlib import Path

import blake3

ROOT = Path(__file__).resolve().parents[1]
KEY_ENV = "RENAR_RELEASE_KEY"
TOOL_ENV = "RENAR_SIGN_TOOL"
DEFAULT_TOOL = "cargo run -q --release -p renar-sign --"
_CHUNK = 1 << 20
_log = logging.getLogger("packaging.release_files")


def beside(path: Path, ending: str) -> Path:
    """`<path><ending>`, in the same folder."""
    return path.with_name(path.name + ending)


def write_checksum(path: Path) -> Path:
    """`<path>.b3` in b3sum's format."""
    hasher = blake3.blake3()
    with path.open("rb") as file:
        while chunk := file.read(_CHUNK):
            hasher.update(chunk)
    checksum = beside(path, ".b3")
    checksum.write_text(f"{hasher.hexdigest()}  {path.name}\n", encoding="utf-8", newline="\n")
    return checksum


def tool() -> list[str]:
    """The signing tool's command line."""
    return shlex.split(os.environ.get(TOOL_ENV) or DEFAULT_TOOL)


def release_key(named: Path | None = None) -> Path:
    """The encrypted signing key's file, from `named` or RENAR_RELEASE_KEY. There is no default place."""
    chosen = named or (Path(os.environ[KEY_ENV]) if os.environ.get(KEY_ENV) else None)
    if chosen is None:
        raise SystemExit(f"no release signing key: pass --key or set {KEY_ENV} to its .gpg file")
    if not chosen.is_file():
        raise SystemExit(f"{chosen} is missing: the release signing key (docs/development.md, 'Release signing')")
    return chosen


def verify(paths: list[Path]) -> None:
    """Checks each file's `.minisig` against the file and the keys built into the app, as an installed copy does."""
    done = subprocess.run([*tool(), "verify", *(str(path.resolve()) for path in paths)], cwd=ROOT, check=False)
    if done.returncode != 0:
        raise SystemExit("a release signature doesn't hold: publish nothing")


def sign(paths: list[Path], key: Path) -> None:
    """`<file>.minisig` beside each of `paths`, then each checked against the keys built into the app."""
    names = [str(path.resolve()) for path in paths]
    decrypt = ["gpg", "--batch", "-q", "--pinentry-mode", "error", "-d", str(key)]
    with subprocess.Popen(decrypt, stdout=subprocess.PIPE) as gpg:
        signed = subprocess.run([*tool(), "sign", "-", *names], stdin=gpg.stdout, cwd=ROOT, check=False)
        gpg.stdout.close()
    if gpg.returncode != 0:
        raise SystemExit("gpg couldn't decrypt the signing key without a prompt: stop and fix the GPG key")
    if signed.returncode != 0:
        raise SystemExit("renar-sign refused to sign")
    verify(paths)
    _log.info("signed %d files", len(paths))


def finish(paths: list[Path], key: Path | None) -> None:
    """Checksums for every file, and signatures when there is a `key` (none: a local test build). A signature left by
    an earlier build of the same name goes first: it isn't the new file's."""
    for path in paths:
        write_checksum(path)
        beside(path, ".minisig").unlink(missing_ok=True)
    if key is not None:
        sign(paths, key)


def main() -> None:
    parser = argparse.ArgumentParser(description="Checksum and sign release files.")
    parser.add_argument("--key", type=Path, help=f"the GPG-encrypted signing key (default: {KEY_ENV})")
    parser.add_argument("--unsigned", action="store_true", help="checksums only")
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    finish(args.files, None if args.unsigned else release_key(args.key))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    main()
