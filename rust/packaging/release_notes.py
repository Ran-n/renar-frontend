#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:52:32.234920
Revised: 2026/12/25 13:52:32.234920

The release's checks and notes: the tag must name the workspace version, and CHANGELOG.md (at the repository's root)
must have that version's section, which becomes the release's text on both forges, with a line saying which file to
install.

    python packaging/release_notes.py <tag> <notes file>

Fails (exit 1) on a tag that isn't `v<workspace version>` or a version without a CHANGELOG section.
"""

import logging
import re
import sys
from pathlib import Path

from stamps import ROOT, workspace_version

CHANGELOG = ROOT.parent / "CHANGELOG.md"
# under the changes: which file to take. No links into the repository: they don't resolve on a release page
INSTALL = (
    "**Install:** on Android `renar-{version}-arm64-v8a.apk` (nearly every phone); on Windows run "
    "`renar-{version}-windows-x86_64-setup.exe`, or unpack `renar-{version}-windows-x86_64-portable.zip` anywhere and "
    "open `renar-frontend.exe`. Every file has a `.b3` checksum and a `.minisig` signature beside it.\n"
)
_log = logging.getLogger("packaging.release_notes")


class ReleaseError(Exception):
    """The tag or the changelog doesn't fit a release."""


def version_of(tag: str, version: str) -> str:
    """The tag's version, when it is `v<version>`."""
    if tag != f"v{version}":
        raise ReleaseError(f"the tag {tag!r} isn't v{version}, the workspace's version")
    return version


def section(changelog: str, version: str) -> str:
    """The text under `## [version]` up to the next version's heading, without the heading."""
    heading = re.compile(rf"^## \[{re.escape(version)}\][^\n]*\n", re.MULTILINE)
    found = heading.search(changelog)
    if not found:
        raise ReleaseError(f"CHANGELOG.md has no section for {version}")
    rest = changelog[found.end() :]
    following = re.search(r"^## \[", rest, re.MULTILINE)
    text = (rest[: following.start()] if following else rest).strip()
    if not text:
        raise ReleaseError(f"CHANGELOG.md's section for {version} is empty")
    return text + "\n"


def notes(tag: str, changelog: Path = CHANGELOG) -> str:
    """The release text for `tag`: its CHANGELOG section, then which file to install."""
    version = version_of(tag, workspace_version())
    return section(changelog.read_text(encoding="utf-8"), version) + "\n" + INSTALL.format(version=version)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        _log.error("usage: python packaging/release_notes.py <tag> <notes file>")
        return 2
    tag, out = argv
    try:
        text = notes(tag)
    except ReleaseError as err:
        _log.error("%s", err)
        return 1
    Path(out).write_text(text, encoding="utf-8", newline="\n")
    _log.info("Renar %s: notes written to %s", tag.removeprefix("v"), out)
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(main(sys.argv[1:]))
