#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 05:14:47.952925
Revised: 2026/12/28 05:34:31.791589

What a release already has on GitHub and GitLab, so publish_forges.py can go on after an upload that was cut off: which
files are there whole, which are missing, and which are other files than the ones on this PC. It only reads.

GitHub tells each file's SHA-256 and has drafts. GitLab has neither: a release is public as soon as it is made, and a
file is linked to it only once it was uploaded whole, so there a name in the list is a file that arrived.
"""

import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

REPO = "Ran-n/renar-frontend"
_UPLOADED = "uploaded"  # GitHub's word for a file that arrived whole; one cut off stays in another state


@dataclass(frozen=True)
class OnGitHub:
    """The release's files, each with its SHA-256, or None for one that didn't arrive whole."""

    is_draft: bool
    files: dict[str, str | None]

    def lacks(self, paths: list[Path]) -> list[Path]:
        """Those of `paths` that aren't there, or not whole."""
        return [path for path in paths if self.files.get(path.name) is None]

    def differs(self, paths: list[Path]) -> list[Path]:
        """Those of `paths` that are there whole with other content."""
        there = [path for path in paths if self.files.get(path.name)]
        return [path for path in there if self.files[path.name] != sha256(path)]


def sha256(path: Path) -> str:
    """As GitHub writes it. Only to compare with GitHub's: Renar's own checksums are BLAKE3."""
    with path.open("rb") as file:
        return f"sha256:{hashlib.file_digest(file, 'sha256').hexdigest()}"


def read_github(text: str) -> OnGitHub:
    """What `gh release view --json isDraft,assets` printed."""
    told = json.loads(text)
    files = {one["name"]: one["digest"] if one["state"] == _UPLOADED else None for one in told["assets"]}
    return OnGitHub(told["isDraft"], files)


def read_gitlab(text: str) -> set[str]:
    """The names of the files in what `glab release view --output json` printed."""
    return {one["name"] for one in json.loads(text)["assets"]["links"]}


def on_github(version: str) -> OnGitHub:
    """The release on GitHub; stops when the workflow hasn't drafted it."""
    command = ["gh", "release", "view", f"v{version}", "-R", REPO, "--json", "isDraft,assets"]
    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=False)
    if done.returncode != 0:
        raise SystemExit(f"GitHub shows no release v{version}: {done.stderr.strip()}")
    return read_github(done.stdout)


def on_gitlab(version: str) -> set[str] | None:
    """The names of the release's files on GitLab; None when there is no release yet."""
    command = ["glab", "release", "view", f"v{version}", "-R", REPO, "--output", "json"]
    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=False)
    if done.returncode == 0:
        return read_gitlab(done.stdout)
    if "release does not exist" in done.stderr:
        return None
    raise SystemExit(f"GitLab didn't say whether it has v{version}: {done.stderr.strip()}")
