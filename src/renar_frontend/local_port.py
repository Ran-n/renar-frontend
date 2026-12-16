#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/02 21:17:48.229020
Revised: 2026/12/14 01:36:12.234786

The port the app listens on when it runs on this computer (`flet run`, the
web server, a desktop build without a host socket). It lives on its own so
main.py can read it on a phone: launcher.py is a build tool that imports the
installed `renar_frontend` package, which a packaged app doesn't have.
"""

import os

DEFAULT_PORT = "8550"


def configured_port() -> str:
    """RENAR_FRONTEND_PORT, or DEFAULT_PORT when it is unset or blank: an empty value counts as unset, as the
    other variables do (FLET_SESSION_TIMEOUT)."""
    return os.environ.get("RENAR_FRONTEND_PORT", "").strip() or DEFAULT_PORT
