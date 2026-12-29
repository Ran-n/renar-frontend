#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:28.466573
Revised: 2026/12/29 21:51:38.715764

Stands between the app and its server, and writes down every request the app makes. Only the app goes through it: what
a test asks the server by itself goes straight there, so nothing it does counts as the app's.
"""

import http.client
import logging
import re
import socket
import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import NamedTuple
from urllib.parse import urlsplit

_log = logging.getLogger("window_proxy")
_PIECE = 65536
_NOT_PASSED_ON = {"connection", "transfer-encoding", "keep-alive"}


class Asked(NamedTuple):
    """One request of the app and the status it got."""

    method: str
    path: str
    status: int

    @property
    def went_well(self) -> bool:
        return 200 <= self.status < 300


class Canned(NamedTuple):
    """An answer the proxy gives by itself."""

    body: bytes
    kind: str = "application/json"


class Proxy:
    """One in front of one server, on a free port."""

    def __init__(self, server: str) -> None:
        self.server = urlsplit(server)
        self.asked: list[Asked] = []
        # what the test server can't do, by "METHOD /path"
        self.canned: dict[str, Canned] = {}
        # how long a write is held back before it reaches the server: a slow line
        self.slow_s = 0.0
        self.lines: set[http.client.HTTPConnection] = set()
        # the requests that have no whole answer yet, but for `/events`, which never ends
        self.under_way: set[object] = set()
        self._listener = _Listener(("127.0.0.1", 0), _Handler)
        self._listener.proxy = self
        self.address = f"http://127.0.0.1:{self._listener.server_address[1]}"
        threading.Thread(target=self._listener.serve_forever, daemon=True).start()

    def is_quiet(self) -> bool:
        """Whether the app waits for no answer."""
        return not self.under_way

    def taken(self) -> set[str]:
        """The app's writes that went well: one the server refused was never tried for real."""
        return {
            f"{one.method} {one.path}"
            for one in list(self.asked)
            if one.method not in {"GET", "OPTIONS"} and one.went_well
        }

    def seen(self, method: str, pattern: str, *, start: int = 0) -> bool:
        """Whether a request that went well has this method and a path that is `pattern`, `*` for one part of it."""
        whole = template(pattern)
        return any(one.went_well and one.method == method and whole.fullmatch(one.path) for one in self.asked[start:])

    def stop(self) -> None:
        self._listener.shutdown()
        self._listener.server_close()
        for line in list(self.lines):  # the server waits for `/events` to end before it does
            if line.sock:
                line.sock.shutdown(socket.SHUT_RDWR)


def template(pattern: str) -> re.Pattern[str]:
    """`/lists/*/items` as an expression."""
    return re.compile("[^/]+".join(map(re.escape, pattern.split("*"))))


class _Listener(ThreadingHTTPServer):
    daemon_threads = True
    proxy: Proxy


class _Handler(BaseHTTPRequestHandler):
    """One line from the app."""

    server: _Listener
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args: object) -> None:
        """Every request is in `Proxy.asked`."""

    def handle_one_request(self) -> None:
        try:
            super().handle_one_request()
        except (OSError, http.client.HTTPException) as exc:  # the app hung up, as it does when it closes
            _log.debug("a line ended: %s", exc)
            self.close_connection = True

    def _answer(self) -> None:
        path, under_way = urlsplit(self.path).path, self.server.proxy.under_way
        if path != "/events":
            under_way.add(self)
        try:
            self._answer_for(path)
        finally:
            under_way.discard(self)

    def _answer_for(self, path: str) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        if canned := self.server.proxy.canned.get(f"{self.command} {path}"):
            self.server.proxy.asked.append(Asked(self.command, path, 200))
            return self._tell(canned)
        if self.command != "GET" and self.server.proxy.slow_s:
            time.sleep(self.server.proxy.slow_s)
        self._pass_on(path, body)

    def _tell(self, canned: Canned) -> None:
        self.send_response(200)
        self.send_header("Content-Type", canned.kind)
        self.send_header("Content-Length", str(len(canned.body)))
        if origin := self.headers.get("Origin"):  # a browser shows the web version no answer without it
            self.send_header("Access-Control-Allow-Origin", origin)
        self.end_headers()
        self.wfile.write(canned.body)

    def _pass_on(self, path: str, body: bytes | None) -> None:
        line = http.client.HTTPConnection(self.server.proxy.server.hostname, self.server.proxy.server.port)
        self.server.proxy.lines.add(line)
        try:
            headers = {name: value for name, value in self.headers.items() if name.lower() not in _NOT_PASSED_ON}
            line.request(self.command, self.path, body, headers)
            answer = line.getresponse()
            self.server.proxy.asked.append(Asked(self.command, path, answer.status))
            self._stream(answer)
        finally:
            self.server.proxy.lines.discard(line)
            line.close()

    def _stream(self, answer: http.client.HTTPResponse) -> None:
        """Piece by piece as it comes: `/events` never ends."""
        self.send_response(answer.status)
        for name, value in answer.getheaders():
            if name.lower() not in _NOT_PASSED_ON:
                self.send_header(name, value)
        if answer.getheader("Content-Length") is None and answer.status != 204:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        while piece := answer.read1(_PIECE):
            self.wfile.write(piece)
            self.wfile.flush()

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _answer


def wait_until(is_so: Callable[[], bool], what: str, *, seconds: float = 30) -> None:
    """Wait for `is_so`; `what` says in the failure what never happened."""
    end = time.monotonic() + seconds
    while not is_so():
        if time.monotonic() > end:
            raise AssertionError(f"never happened within {seconds:.0f} s: {what}")
        time.sleep(0.03)
