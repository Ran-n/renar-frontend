#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/09 21:52:55.933596
Revised: 2026/11/09 23:36:49.005170
"""

from flet.controls.base_control import control
from flet.controls.services.service import Service

# Long enough for the user to read the "Install unknown apps" screen being
# opened; the native side answers as soon as it has launched an intent.
_INSTALL_TIMEOUT_SECONDS = 30


@control("ApkInstaller")
class ApkInstaller(Service):
    """Hands a downloaded APK to Android's own package installer (Android only)."""

    async def install(self, path: str) -> str:
        """Open the system installer for the APK at ``path``.

        Returns ``"started"`` (install dialog shown), ``"needs_permission"``
        (Android hasn't allowed this app to install apps yet; the system
        "Install unknown apps" screen for it was opened instead) or
        ``"error:<message>"``.
        """
        return await self._invoke_method("install", {"path": path}, timeout=_INSTALL_TIMEOUT_SECONDS)
