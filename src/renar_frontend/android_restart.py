#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:43:32.939471
Revised: 2026/11/25 14:22:08.204391

Let the app be reopened in the process Android kept.

Back on the first screen closes Android's window but not the process, and so
does Android itself to an app in the background. Opening the app again starts a
new Flutter client in it, and Flet swaps its `FletDartBridgeServer` for a new
one, then closes the old one. Flet 1.1 hands every one of them the same thread
pool and shuts that pool down on close, so the new session's `page.run_thread`
raised "cannot schedule new futures after shutdown" and every screen kept its
loading mark for good.

`install()` gives each server a pool of its own.
"""

import functools
import logging
from concurrent.futures import ThreadPoolExecutor

_log = logging.getLogger(__name__)

_INSTALLED_FLAG = "_renar_own_executor"


def _with_own_executor(init):
    @functools.wraps(init)
    def wrapper(self, *args, **kwargs):
        # Flet's shared pool starts no thread until used: dropping it costs nothing
        kwargs["executor"] = ThreadPoolExecutor()
        init(self, *args, **kwargs)

    setattr(wrapper, _INSTALLED_FLAG, True)
    return wrapper


def install() -> None:
    """Give each Flet bridge server its own thread pool. Idempotent.

    Call it before `ft.run()`. Only packaged builds have the bridge: anywhere
    else there is nothing to do.
    """
    try:
        from flet.messaging.flet_dart_bridge_server import FletDartBridgeServer
    except ModuleNotFoundError:
        _log.debug("no dart_bridge: this run has no session to restart")
        return
    if getattr(FletDartBridgeServer.__init__, _INSTALLED_FLAG, False):
        return
    FletDartBridgeServer.__init__ = _with_own_executor(FletDartBridgeServer.__init__)
