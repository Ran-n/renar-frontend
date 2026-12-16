#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 12:40:49.500392
Revised: 2026/12/10 12:41:10.091562

A stand-in Renar backend for the rendered desktop tests: the few answers the Profile screen needs to show a signed-in
account. It runs in the driver's process on 127.0.0.1 on a free port, and serves throwaway data only.

Every other path answers 404, which the app already treats as "no data for this part of the screen".
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FAKE_USER = {
    "id": 1,
    "username": "viewer",
    "email": "viewer@example.test",
    "is_premium": False,
    "authenticator_enabled": False,
    "language": "en",
    "show_original_titles": False,
    "home_hero_enabled": True,
}
SERVER_INFO = {"status": "ok", "version": "0.28.2"}
EMPTY_STATS = {"total_items": 0, "total_watch_minutes": 0}
EMPTY_SOCIAL = {"id": 1, "username": "viewer", "followers": 0, "following": 0}
ROUTES = {
    "/": SERVER_INFO,
    "/auth/me": FAKE_USER,
    "/stats": EMPTY_STATS,
    "/users/1": EMPTY_SOCIAL,
}


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # the http.server hook name
        if self.path == "/events":  # the live-events stream: open and silent
            self._send_bytes(200, b"", "text/event-stream")
        elif self.path in ROUTES:
            self._send_bytes(200, json.dumps(ROUTES[self.path]).encode("utf-8"), "application/json")
        else:
            body = json.dumps({"detail": "not served by the rendered tests' fake backend"})
            self._send_bytes(404, body.encode("utf-8"), "application/json")

    def _send_bytes(self, status: int, data: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):  # the base class names the parameter "format"
        return  # the driver's log holds the app's output; keep the test output quiet


class FakeBackend:
    """Starts on a free port when `start` is called; `url` is what the app is told to use."""

    def __init__(self):
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, name="rendered-fake-backend", daemon=True)

    @property
    def url(self) -> str:
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        if self._thread.is_alive():  # shutdown() waits for serve_forever, which only runs once started
            self._server.shutdown()
            self._thread.join(timeout=5)
        self._server.server_close()
