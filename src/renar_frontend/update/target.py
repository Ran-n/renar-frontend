#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:08:41.752372
Revised: 2026/12/10 09:47:43.271302

Which desktop build this copy is (`windows-x64`, `linux-x64`, `macos-arm64`), and the asset names its release uses.

The launcher stamps the target into `_build_channel.py` beside the channel. A build without a desktop target (Android,
web, or a checkout that was never built) is a build from source: it never checks and never replaces itself.
"""

import logging
import platform

from update import LOGGER_NAME

_log = logging.getLogger(LOGGER_NAME)

SOURCE = "source"
RELEASE_TARGETS = frozenset({"windows-x64", "windows-arm64", "linux-x64", "linux-arm64", "macos-x64", "macos-arm64"})
_OS_BY_FLET_TARGET = {"windows": "windows", "linux": "linux", "macos": "macos"}
_OS_BY_SYSTEM = {"Windows": "windows", "Linux": "linux", "Darwin": "macos"}
_ARCH_BY_MACHINE = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}


def target_for_build(flet_target: str | None, machine: str) -> str:
    """The stamp for a build: `<os>-<arch>` for a desktop target, "" for any other (Android, web, ...).

    `flet_target` None means the build host's own system, which is what `flet build` builds without a target.
    """
    os_name = _OS_BY_FLET_TARGET.get(flet_target) if flet_target else _OS_BY_SYSTEM.get(platform.system())
    arch = _ARCH_BY_MACHINE.get(machine.lower())
    if os_name is None or arch is None:
        return ""
    return f"{os_name}-{arch}"


def build_target() -> str:
    """This copy's release target, or SOURCE for a build without a known desktop target."""
    try:
        from _build_channel import target
    except ImportError:
        _log.debug("no _build_channel.py target stamp: running from source")
        return SOURCE
    if target in RELEASE_TARGETS:
        return target
    if not target:
        return SOURCE  # an Android or web build stamps no desktop target: not a desktop updater's copy
    _log.warning("build target %r is not a release target; in-app updates disabled", target)
    return SOURCE


def portable_name(version: str, target: str) -> str:
    """The portable zip of a release for `target` (`renar-<version>-<target>-portable.zip`)."""
    return f"renar-{version}-{target}-portable.zip"
