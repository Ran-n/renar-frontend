#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:08:38.863752
Revised: 2026/12/10 09:47:43.453647

A release as a forge reports it, and the rule that decides whether it is offered. No network, no state.

A release is offered when it is newer than the running copy (`app_update_release.is_newer`, the same integer x.y.z
comparison the Android updater uses) and, when it is a pre-release, the running copy is one too.
"""

from dataclasses import dataclass

from app_update_release import is_newer


@dataclass(frozen=True)
class Asset:
    """One file of a release: its name, its download address, and its announced size when the forge gives one."""

    name: str
    url: str
    size: int | None = None


@dataclass(frozen=True)
class Release:
    version: str
    prerelease: bool
    assets: dict[str, Asset]
    source: str  # the forge that reported it, for the status line


def version_of_tag(tag: str) -> str:
    """`v0.28.0` → `0.28.0`: forges tag releases with a leading v."""
    return tag[1:] if tag.startswith("v") else tag


def offered(release: Release, current: str, running_prerelease: bool) -> bool:
    """Whether `release` is newer than `current` and may be offered to a copy that is (or isn't) a pre-release."""
    if release.prerelease and not running_prerelease:
        return False
    return is_newer(release.version, current)


def version_key(version: str) -> tuple[int, ...]:
    """Sort key for x.y.z versions; an unreadable version sorts lowest."""
    try:
        return tuple(int(part) for part in version.split("."))
    except ValueError:
        return ()
