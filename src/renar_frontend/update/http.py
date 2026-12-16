#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:08:35.128892
Revised: 2026/12/14 03:22:08.256916

The one HTTP client the desktop updater uses for forge answers and small files (HTTPS only, nothing sent but
the URL, `Accept` and `User-Agent: Renar/<version>`). Downloads of the release itself live in `download.py`."""

import json
import logging
import time
from collections.abc import Callable
from typing import Any

import httpx

from api_client import InsecureRedirectError, new_http_client
from update import LOGGER_NAME

_log = logging.getLogger(LOGGER_NAME)

CONNECT_TIMEOUT_S = 10.0
READ_TIMEOUT_S = 30.0
# The whole answer, in clock seconds: a body trickling in under the read timeout still ends here.
ANSWER_DEADLINE_S = 120.0
# The largest answer read: a JSON release listing or a .b3 / .minisig file, never a binary.
MAX_ANSWER_BYTES = 256 * 1024


class HttpProblem(Exception):
    """A request that failed, with the reason in words the status line shows."""


def require_https(url: str) -> None:
    """Refuse any address that isn't https before a request is sent."""
    if not url.startswith("https://"):
        raise HttpProblem("the server didn't use HTTPS")


def _refuse_plain_http(request: httpx.Request) -> None:
    if request.url.scheme != "https":
        raise HttpProblem("the server didn't use HTTPS")


def _client(version: str) -> httpx.Client:
    return new_http_client(
        timeout=httpx.Timeout(CONNECT_TIMEOUT_S, read=READ_TIMEOUT_S),
        follow_redirects=True,
        headers={"Accept": "application/json, text/plain", "User-Agent": f"Renar/{version}"},
    )


class Http:
    """Fetches JSON and small text files over HTTPS. `client_factory` builds the httpx client (tests pass a fake)."""

    def __init__(self, version: str, client_factory: Callable[[], httpx.Client] | None = None):
        self._client_factory = client_factory or (lambda: _client(version))

    def get_json(self, url: str) -> Any:
        try:
            return json.loads(self.get_bytes(url))
        except ValueError as exc:
            raise HttpProblem("the server's answer is not JSON") from exc

    def get_text(self, url: str) -> str:
        try:
            return self.get_bytes(url).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HttpProblem("the server's answer is not text") from exc

    def get_bytes(self, url: str) -> bytes:
        """The body of `url`, at most MAX_ANSWER_BYTES; HttpProblem for anything that fails."""
        require_https(url)
        deadline = time.monotonic() + ANSWER_DEADLINE_S
        try:
            with self._client_factory() as client:
                client.event_hooks["request"].append(_refuse_plain_http)
                with client.stream("GET", url) as response:
                    response.raise_for_status()
                    return _read_limited(response, deadline)
        except InsecureRedirectError as exc:
            raise HttpProblem("the server didn't use HTTPS") from exc
        except httpx.HTTPStatusError as exc:
            raise HttpProblem(f"the server answered {exc.response.status_code}") from exc
        except httpx.TimeoutException as exc:
            raise HttpProblem("the server took too long to answer") from exc
        except httpx.TransportError as exc:
            _log.debug("update check request failed: %s", exc)  # the check's summary WARNING names it
            raise HttpProblem("the connection failed") from exc


def _read_limited(response: httpx.Response, deadline: float, clock: Callable[[], float] = time.monotonic) -> bytes:
    """The body of a response, refusing one over MAX_ANSWER_BYTES or one still arriving after `deadline`."""
    body = bytearray()
    for chunk in response.iter_bytes():
        body.extend(chunk)
        if len(body) > MAX_ANSWER_BYTES:
            raise HttpProblem("the server's answer is too large")
        if clock() > deadline:
            raise HttpProblem("the server took too long to answer")
    return bytes(body)
