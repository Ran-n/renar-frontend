#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 17:01:47.653291
Revised: 2026/07/13 08:14:29.715165

Runs the frontend as a FastAPI/uvicorn web server directly, instead of
`flet run --web` shelling out to the Flet CLI's own web-server subprocess.
The CLI gives no hook to attach middleware to the ASGI app it builds, so
this uses `ft.run(..., export_asgi_app=True)` to get that same app back
and wraps it with AbuseGuardMiddleware before serving — see
docs/design-decisions.md.
"""

import logging
import os
import sys
from pathlib import Path

import flet as ft
import uvicorn
from dotenv import find_dotenv, load_dotenv

# main.py uses flat imports (`from api_client import ApiClient`), same as
# under `flet run` — mirror that by putting this file's own directory on
# sys.path, same trick tests/conftest.py uses.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from anti_abuse import AbuseGuardMiddleware  # noqa: E402
from launcher import DEFAULT_PORT  # noqa: E402

_log = logging.getLogger(__name__)


def run() -> None:
    load_dotenv(find_dotenv(usecwd=True))
    from main import main as flet_main  # deferred: main.py sets up logging/env/branding on import

    port = int(os.environ.get("XOUTAIM_FRONTEND_PORT", DEFAULT_PORT))
    host = os.environ.get("FLET_SERVER_IP", "0.0.0.0")

    app = ft.run(
        flet_main,
        assets_dir="assets",
        upload_dir="uploads",
        export_asgi_app=True,
    )
    app.add_middleware(AbuseGuardMiddleware)

    _log.info("Starting guarded Flet web server on %s:%s", host, port)
    # Flet keeps a persistent websocket open per connected browser tab.
    # Without a graceful-shutdown timeout, uvicorn waits indefinitely on
    # Ctrl+C for those sockets to close themselves (they won't, if a tab
    # is just left open), so "INFO: Shutting down" hangs forever instead
    # of exiting.
    uvicorn.run(app, host=host, port=port, timeout_graceful_shutdown=5)
