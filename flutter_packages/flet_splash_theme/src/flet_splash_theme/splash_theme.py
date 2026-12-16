#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 07:47:06.885549
Revised: 2026/12/13 07:47:06.885549
"""

from flet.controls.base_control import control
from flet.controls.services.service import Service

# The native side answers at once: a call to the activity, no user involved.
_SET_TIMEOUT_SECONDS = 10


@control("SplashTheme")
class SplashTheme(Service):
    """Names the splash style the Android system splash paints from the next cold start (Android 13+ only)."""

    async def set_style(self, name: str) -> str:
        """Set the activity's splash style to the resource style ``name`` (``renar_splash_<theme>``).

        Returns ``"applied"``, ``"unsupported"`` (Android 12 or older, which keeps its fixed splash colour),
        ``"unknown_style"`` (no such style in this build), ``"no_activity"``, ``"missing_plugin"`` (the Android
        side isn't in this build) or ``"error:<message>"``.
        """
        return await self._invoke_method("set_style", {"name": name}, timeout=_SET_TIMEOUT_SECONDS)
