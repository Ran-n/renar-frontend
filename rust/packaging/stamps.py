#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:52:33.075715
Revised: 2026/12/27 20:32:08.272410

What every release build has compiled in, and the one place its version comes from.

The version is the workspace's (`[workspace.package] version` in Cargo.toml): the app reads it as CARGO_PKG_VERSION,
and every script takes it from here, for file names, Android's build number and the release's tag.

The stamps reach the compiler as environment variables, which the app reads with `option_env!`:

    RENAR_API_URL         the server, from RENAR_BUILD_API_URL as the Flet build took it; https only
    RENAR_BUILD_CHANNEL   how this copy is handed out: apk, aab or windows (a build without it is "source")
    RENAR_RELEASE_TARGET  which release file is this copy's own: android-<abi>, android-aab, windows-x86_64
    RENAR_BUILD_ID        the short commit, which Profile shows beside the version

    python packaging/stamps.py version        prints the workspace version
    python packaging/stamps.py number <abi>   prints Android's build number for it (abi: one of OFFSET, or "none")
"""

import logging
import re
import subprocess
import sys
import tomllib
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
API_URL_ENV = "RENAR_BUILD_API_URL"
# is_local in crates/platform/vault/src/lib.rs takes an app built for one of these for a trial copy
LOOPBACK = ("localhost", "127.0.0.1", "::1")
# Flutter's --split-per-abi offsets, which every released APK carries: Android only installs a higher number
OFFSET = {"arm64-v8a": 2000, "x86_64": 4000}
# 0.30.0, the last Flet release: a lower or equal number can't install over it
LAST_FLET_NUMBER = 3000
PART_LIMIT = 100
_log = logging.getLogger("packaging.stamps")


def workspace_version(root: Path = ROOT) -> str:
    """The version in the workspace's Cargo.toml."""
    return tomllib.loads((root / "Cargo.toml").read_text(encoding="utf-8"))["workspace"]["package"]["version"]


def base_number(version: str) -> int:
    """Android's build number without an ABI's offset: 0.30.0 is 3000, 1.0.0 is 10000."""
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version)
    if not match:
        raise SystemExit(f"version {version}: expected MAJOR.MINOR.PATCH")
    major, minor, patch = map(int, match.groups())
    if minor >= PART_LIMIT or patch >= PART_LIMIT:
        raise SystemExit(f"version {version}: minor and patch must stay under {PART_LIMIT} for the build number")
    return major * PART_LIMIT * PART_LIMIT + minor * PART_LIMIT + patch


def build_number(version: str, abi: str | None) -> int:
    """The build number of the APK for `abi`; without one, the universal APK's and the bundle's."""
    return base_number(version) + (OFFSET[abi] if abi else 0)


def refuse_no_update(version: str) -> None:
    """Stops a release that Android would refuse to install over the last Flet one."""
    if base_number(version) <= LAST_FLET_NUMBER:
        raise SystemExit(
            f"version {version} gives the build number {base_number(version)}, not above {LAST_FLET_NUMBER} "
            "(0.30.0): Android would refuse it as an update. Raise the workspace version first."
        )


def api_url(env: Mapping[str, str]) -> str:
    """The server a release talks to. Refused unless https: the address is compiled in, and sign-in goes through it."""
    url = env.get(API_URL_ENV, "").strip()
    if not url.lower().startswith("https://"):
        raise SystemExit(f"a release needs {API_URL_ENV} set to an https:// server address; got {url!r}")
    if urlsplit(url).hostname in LOOPBACK:
        raise SystemExit(f"{API_URL_ENV} is this computer ({url!r}): the app would take itself for a trial copy")
    if env.get("RENAR_EXTRA_CA"):
        raise SystemExit("RENAR_EXTRA_CA is set: a release trusts the public authorities only")
    return url.rstrip("/")


def build_id(root: Path = ROOT) -> str:
    """The short commit the build is made from; "unknown", logged, when git names none."""
    command = ["git", "rev-parse", "--short", "HEAD"]
    try:
        done = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError):
        _log.warning("could not read the git commit for the build identifier", exc_info=True)
        return "unknown"
    commit = done.stdout.strip()
    if done.returncode != 0 or not commit:
        _log.warning("git named no commit for the build identifier (exit %s)", done.returncode)
        return "unknown"
    return commit


def stamped(env: Mapping[str, str], channel: str, target: str) -> dict[str, str]:
    """`env` with the four stamps of a `channel` build whose own release file is `target`'s."""
    return {
        **env,
        "RENAR_API_URL": api_url(env),
        "RENAR_BUILD_CHANNEL": channel,
        "RENAR_RELEASE_TARGET": target,
        "RENAR_BUILD_ID": build_id(),
    }


def main(argv: list[str]) -> int:
    if argv == ["version"]:
        sys.stdout.write(workspace_version() + "\n")
        return 0
    if len(argv) == 2 and argv[0] == "number" and (argv[1] in OFFSET or argv[1] == "none"):
        abi = None if argv[1] == "none" else argv[1]
        sys.stdout.write(f"{build_number(workspace_version(), abi)}\n")
        return 0
    _log.error("usage: python packaging/stamps.py version | number <%s|none>", "|".join(OFFSET))
    return 2


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    sys.exit(main(sys.argv[1:]))
