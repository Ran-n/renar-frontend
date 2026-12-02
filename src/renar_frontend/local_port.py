#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/02 21:17:48.229020
Revised: 2026/12/02 21:17:48.229020

The port the app listens on when it runs on this computer (`flet run`, the
web server, a desktop build without a host socket). It lives on its own so
main.py can read it on a phone: launcher.py is a build tool that imports the
installed `renar_frontend` package, which a packaged app doesn't have.
"""

DEFAULT_PORT = "8550"
