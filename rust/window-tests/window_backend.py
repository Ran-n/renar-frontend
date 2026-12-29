#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:27.369429
Revised: 2026/12/29 01:20:13.860966

Renar's server for the window tests: `renar-contract-server` of a renar-backend checkout, on an emptied scratch schema
of this PC's PostgreSQL, with made-up films, series and books behind it. Nothing here goes through the app's proxy.
"""

import logging
import os
import re
import shutil
import subprocess
import threading
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import Any

import httpx
from window_proxy import wait_until
from window_windows import Leash

_log = logging.getLogger("window_backend")
ROOT = Path(__file__).resolve().parents[2]
VARIABLE = "RENAR_BACKEND_DIR"
_CRATE = Path("rust/crates/tools/contract-server")
_READY = re.compile(r"answering on (http://\S+)")
_STOP_S = 30
_TELL = (
    f"The window tests need a renar-backend checkout that has {_CRATE.as_posix()}, and none was found. Put one beside "
    f"this repository as `renar-backend`, or name its folder in the environment variable {VARIABLE}."
)
PASSWORD = "made-up-pass-77"


class NoServer(Exception):
    """There is no test server; the text says what to do."""


def _origin() -> Path | None:
    """The repository this one was cloned from, when it is on this PC: the checks before a push run in such a clone."""
    command = ["git", "-C", str(ROOT), "config", "--get", "remote.origin.url"]
    address = subprocess.run(command, capture_output=True, text=True, check=False).stdout.strip()
    folder = Path(address)
    return folder if address and folder.is_dir() else None


def checkout() -> Path:
    """The renar-backend checkout to build the server from."""
    if named := os.environ.get(VARIABLE):
        places = [Path(named)]
    else:
        places = [repository.parent / "renar-backend" for repository in (ROOT, _origin()) if repository]
    for place in places:
        if (place / _CRATE).is_dir():
            return place
    raise NoServer(_TELL)


def build() -> Path:
    """The server's program, built from the checkout as it is now."""
    rust = checkout() / "rust"
    # this repository's own build settings aren't the server's
    env = {name: value for name, value in os.environ.items() if name not in {"CARGO_TARGET_DIR", "RENAR_API_URL"}}
    command = ["cargo", "build", "--quiet", "--locked", "-p", "renar-contract-server"]
    built = subprocess.run(command, cwd=rust, env=env, capture_output=True, text=True, encoding="utf-8", check=False)
    if built.returncode:
        raise NoServer(f"renar-contract-server didn't build in {rust}: mend it there first.\n{built.stderr[-3000:]}")
    return rust / "target" / "debug" / "renar-contract-server.exe"


class Backend:
    """One server, on a free port, with its files and its output in `folder`."""

    def __init__(self, program: Path, folder: Path, leash: Leash) -> None:
        folder.mkdir(parents=True)
        copy = shutil.copy2(program, folder / "server.exe")  # a running program can't be built again
        self._output = folder / "server.txt"
        env = os.environ | {"TEMP": str(folder), "TMP": str(folder)}
        with self._output.open("wb") as written:
            self._process = subprocess.Popen(
                [str(copy), "--port", "0"],
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=written,
                stderr=written,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        leash.hold(int(self._process._handle))
        self._letters = threading.Lock()
        self.address = ""
        try:
            wait_until(self._answers, "the test server's start", seconds=60)
        except AssertionError as exc:
            self.stop()
            raise NoServer(f"The test server didn't start; it needs PostgreSQL on this PC.\n{self._said()}") from exc
        self.line = httpx.Client(base_url=self.address, timeout=30)

    def _said(self) -> str:
        return self._output.read_text(encoding="utf-8", errors="replace")[-3000:]

    def _answers(self) -> bool:
        if self._process.poll() is not None:
            raise AssertionError("it ended")
        ready = _READY.search(self._said())
        self.address = ready[1] if ready else ""
        return bool(ready)

    def stop(self) -> None:
        """Have it take its schema away and end. One that doesn't is ended; the backend's own tests sweep schemas."""
        if self.address and self._process.poll() is None:
            try:
                httpx.post(f"{self.address}/_contract/stop", timeout=_STOP_S)
                self._process.wait(_STOP_S)
            except (httpx.HTTPError, subprocess.TimeoutExpired) as exc:
                _log.warning("a test server had to be ended: %s", exc)
        if self._process.poll() is None:
            self._process.kill()
            self._process.wait()

    def hook(self, path: str, body: Any = None, **query: Any) -> dict[str, Any]:
        """Bring about what no request can (`/_itest/*`, `/_contract/*`)."""
        method = "GET" if "code" in path else "POST"
        answer = self.line.request(method, path, params=query, json=body)
        if answer.status_code == 404:
            raise NoServer(f"This renar-backend checkout is too old for the window tests: it has no {path}.")
        answer.raise_for_status()
        return answer.json()

    def authenticator_code(self, name: str) -> str:
        """What the authenticator app shows now. A code counts once, so the server is made to forget the last one."""
        self.hook(f"/_itest/reset_authenticator_step/{name}")
        return self.hook(f"/_itest/authenticator_code/{name}")["code"]

    def code_of(self, send: Callable[[], None]) -> str:
        """The code in the letter that `send` has the server write. Only the last letter's is known, so areas take
        turns."""
        with self._letters:
            before = self.hook("/_contract/mail_code")["code"]
            send()
            wait_until(lambda: self.hook("/_contract/mail_code")["code"] not in {None, before}, "a letter with a code")
            return self.hook("/_contract/mail_code")["code"]

    def sign_up(self, name: str) -> Account:
        """A confirmed account that has seen the welcome, as somebody else's app would make it."""
        self.register(name)
        self.hook(f"/_itest/confirm_email/{name}")
        account = self.sign_in(name)
        account.send("PATCH", "/auth/profile", {"has_seen_welcome": True, "language": "en"})
        return account

    def register(self, name: str) -> None:
        """An account whose address nobody confirmed."""
        form = {
            "username": name,
            "email": f"{name}@example.org",
            "password": PASSWORD,
            "language": "en",
            "accepts_terms": True,
        }
        with self._letters:
            self.line.post("/auth/register", json=form).raise_for_status()

    def sign_in(self, name: str, password: str = PASSWORD) -> Account:
        return Account(self, name, password)


class Account:
    """Somebody's session on the server, apart from the app's: it says what the server really holds."""

    def __init__(self, backend: Backend, name: str, password: str) -> None:
        self.backend, self.name = backend, name
        self._headers: dict[str, str] = {}
        self.sign_in(password)

    def sign_in(self, password: str) -> None:
        """A new session, with a code too where the account has an authenticator."""
        line = self.backend.line
        answer = line.post("/auth/login", data={"username": self.name, "password": password})
        if answer.status_code == 401 and "challenge" in answer.json():
            step = {"challenge": answer.json()["challenge"], "code": self.backend.authenticator_code(self.name)}
            answer = line.post("/auth/login/code", json=step)
        answer.raise_for_status()
        self._headers = {"Authorization": f"Bearer {answer.json()['access_token']}"}

    def is_signed_out(self) -> bool:
        return self.backend.line.get("/auth/me", headers=self._headers).status_code == 401

    def ask(self, path: str, **query: Any) -> Any:
        answer = self.backend.line.get(path, params=query, headers=self._headers)
        answer.raise_for_status()
        return answer.json()

    def send(self, method: str, path: str, body: Any = None, **query: Any) -> Any:
        answer = self.backend.line.request(method, path, json=body, params=query, headers=self._headers)
        if answer.is_error:
            raise AssertionError(f"{method} {path}: {answer.status_code} {answer.text}")
        with suppress(ValueError):
            return answer.json()

    @property
    def me(self) -> dict[str, Any]:
        return self.ask("/auth/me")
