#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 17:01:47.653291
Revised: 2026/12/14 18:21:15.657145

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
import threading
from pathlib import Path

import flet as ft
import uvicorn
from dotenv import find_dotenv, load_dotenv
from starlette.middleware.base import BaseHTTPMiddleware

# Must run before importing anti_abuse below: that module reads
# RENAR_INTERNAL_SECRET (and other RENAR_* settings) from os.environ at
# import time, so loading .env after the import would freeze it on a
# missing/stale value instead of what's actually configured.
load_dotenv(find_dotenv(usecwd=True))

# main.py uses flat imports (`from api_client import ApiClient`), same as
# under `flet run` — mirror that by putting this file's own directory on
# sys.path, same trick tests/conftest.py uses.
_PACKAGE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_PACKAGE_DIR))

import async_logging  # noqa: E402 until BACKLOG B67 splits it
from anti_abuse import AbuseGuardMiddleware, load_shared_state  # noqa: E402 until BACKLOG B67 splits it
from local_port import configured_port  # noqa: E402 until BACKLOG B67 splits it

_log = logging.getLogger(__name__)


class CrossOriginIsolationMiddleware(BaseHTTPMiddleware):
    """Flutter's skwasm (multithreaded CanvasKit, WebRenderer.AUTO's default
    pick; see web_renderer in run()) needs SharedArrayBuffer, which browsers only expose to a
    cross-origin-isolated page. Without these headers the engine just never
    finishes booting — no console error, the loading spinner spins forever
    (caught driving this headlessly with Playwright for
    tests/integration/test_ui_e2e.py; the same silent hang would hit any
    real browser tab). `credentialless` (not `require-corp`) so an image without a
    CORP header, sent without credentials, keeps loading unaffected."""

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        response.headers["Cross-Origin-Embedder-Policy"] = "credentialless"
        return response


# How long a closed tab's Flet session is kept, for a reconnect after a network drop, before Flet evicts it with its
# page and controls. Flet's own default is an hour, during which every closed tab kept its controls in memory (see
# design-decisions.md, "Web server memory per visitor"). An operator's FLET_SESSION_TIMEOUT wins.
DISCONNECTED_SESSION_SECONDS = 300


def run() -> None:
    # deferred: main.py sets up logging/env/branding on import
    import branding
    import prewarm
    import session_exit
    import web_disconnect
    from main import VIEW_MODULES
    from main import main as flet_main

    web_disconnect.install()
    session_exit.track_page_tasks()  # a deleted session cancels the tasks it still runs (see session_exit)
    if not os.environ.get("FLET_SESSION_TIMEOUT"):  # empty, as .env.example ships it, counts as unset
        os.environ["FLET_SESSION_TIMEOUT"] = str(DISCONNECTED_SESSION_SECONDS)  # read by FletApp when it is made
    port = int(configured_port())
    host = os.environ.get("FLET_SERVER_IP", "0.0.0.0")

    app = ft.run(
        flet_main,
        # Absolute, not "assets"/"uploads": those are resolved against the
        # process's cwd, which isn't guaranteed to be this package's own
        # directory (e.g. tests/integration/conftest.py launches web.exe
        # with cwd=repo root). views/ui.py's UPLOAD_DIR is already absolute
        # for the same reason — a relative upload_dir here silently uploads
        # files to <cwd>/uploads while UPLOAD_DIR reads from
        # <package>/uploads, so every upload (Import, background image,
        # avatar) raises FileNotFoundError on read. Found via
        # tests/integration/test_e2e_import.py.
        assets_dir=str(_PACKAGE_DIR / "assets"),
        upload_dir=str(_PACKAGE_DIR / "uploads"),
        export_asgi_app=True,
        # Not AUTO: in Chrome and Edge that is skwasm, whose drawing thread
        # and main thread use the same font data, and now and then the page
        # locks up for good in FreeType's hinter (see design-decisions.md).
        web_renderer=ft.WebRenderer.CANVAS_KIT,
    )
    # The backend's ban list is fetched here, before the server takes a request: the middleware is built on the
    # event loop at the first request, and a slow or unreachable backend must not stall it (see anti_abuse).
    app.add_middleware(AbuseGuardMiddleware, state=load_shared_state())
    app.add_middleware(CrossOriginIsolationMiddleware)

    # From the start, not once somebody opens the app: a web server has no
    # cold boot to keep short, and the first visitor would wait instead.
    threading.Thread(
        target=prewarm.load_screens, args=(VIEW_MODULES, branding.FRAME_SETS), name="prewarm", daemon=True
    ).start()

    _log.info("Starting guarded Flet web server on %s:%s", host, port)
    # Flet keeps a persistent websocket open per connected browser tab.
    # Without a graceful-shutdown timeout, uvicorn waits indefinitely on
    # Ctrl+C for those sockets to close themselves (they won't, if a tab
    # is just left open), so "INFO: Shutting down" hangs forever instead
    # of exiting.
    uvicorn.run(app, host=host, port=port, timeout_graceful_shutdown=5, **_uvicorn_logging())


def _uvicorn_logging() -> dict:
    """Uvicorn's logging arguments: none of its own handlers while the app's
    log is written on its own thread.

    Uvicorn's default config gives its loggers handlers that write on the event
    loop serving every visitor; a traceback from a closed tab held it for
    seconds. With ``log_config=None`` its records go up to the root logger,
    whose only handler queues them for async_logging's thread, so they come
    out in the app's format and order. Without that thread (``configure()``
    found handlers already) uvicorn keeps its own logging."""
    return {"log_config": None} if async_logging.is_running() else {}
