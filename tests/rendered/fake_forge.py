#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 11:08:59.841444
Revised: 2026/12/13 22:29:27.192051

Fake release forges and download host for the rendered desktop tests.

Runs inside the app under test. An `httpx.MockTransport` answers the app's real GitHub and GitLab release addresses
(`update.source`) and the asset addresses of a signed release built by tests_support_desktop_update.py. The driver
changes the answers between captures through `app_commands`. No socket is opened: nothing leaves the process.
"""

import threading

import httpx
from tests_support_desktop_update import release, served, signed_assets

from update.source import GitHubSource, GitLabSource

GATE_TIMEOUT_S = 60.0  # a held download is released by the driver long before this
PAYLOAD_BYTES = 300 * 1024  # bigger than the download's 64 KiB chunks, so a held transfer shows progress
HELD_AT = 128 * 1024  # the held transfer has delivered two chunks, a known percent of the payload


def _payload() -> bytes:
    filler = b"renar-desktop-update-"
    return (b"PK\x03\x04" + filler * (PAYLOAD_BYTES // len(filler) + 1))[:PAYLOAD_BYTES]


class _HeldBody(httpx.SyncByteStream):
    """The first HELD_AT bytes at once, the rest only after `gate` is set: the download sits at a known percent."""

    def __init__(self, body: bytes, gate: threading.Event):
        self._body = body
        self._gate = gate

    def __iter__(self):
        yield self._body[:HELD_AT]
        self._gate.wait(GATE_TIMEOUT_S)
        yield self._body[HELD_AT:]


class FakeForges:
    """What the forges answer now: the newest release (`offer`), or a server error from both forges (`down`)."""

    def __init__(self, running: str):
        self.running = running
        self.down = False
        self.offer = running
        self._files: dict[str, bytes | str] = {}
        self._assets: list = []
        self._hold = False
        self._gate = threading.Event()
        self.old_copy = None  # an older all-users copy the registry names, when a test sets one

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def set_offer(self, version: str) -> None:
        """Offer `version` (the running one means up to date); its signed assets are served from now on."""
        self.offer = version
        self._assets = []
        self._files = {}
        if version != self.running:
            files = signed_assets(data=_payload(), version=version)
            rel = release(version, assets=files)
            self._assets = list(rel.assets.values())
            self._files = served(rel, files)

    def set_down(self, down: bool) -> None:
        self.down = down

    def hold_download(self, hold: bool) -> None:
        """Hold the zip half way (`hold`) or let it through in full; releasing a held download finishes it."""
        self._hold = hold
        self._gate = threading.Event()

    def release_download(self) -> None:
        self._gate.set()

    def handle(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url in (GitHubSource.url, GitLabSource.url):
            return self._latest(url)
        if url in self._files:
            return self._file(url)
        return httpx.Response(404, json={"message": "not served by the fake forge"})

    def _latest(self, url: str) -> httpx.Response:
        if self.down:
            return httpx.Response(500, json={"message": "fake forge is down"})
        if url == GitHubSource.url:
            return httpx.Response(200, json=self._github())
        return httpx.Response(200, json=self._gitlab())

    def _github(self) -> dict:
        assets = [{"name": a.name, "browser_download_url": a.url, "size": a.size} for a in self._assets]
        return {"tag_name": f"v{self.offer}", "prerelease": False, "assets": assets}

    def _gitlab(self) -> dict:
        links = [{"name": a.name, "url": a.url, "direct_asset_url": a.url} for a in self._assets]
        return {"tag_name": f"v{self.offer}", "upcoming_release": False, "assets": {"links": links}}

    def _file(self, url: str) -> httpx.Response:
        body = self._files[url]
        data = body.encode("utf-8") if isinstance(body, str) else body
        length = {
            "Content-Length": str(len(data))
        }  # a real forge announces the size; the download shows progress by it
        if url.endswith(".zip") and self._hold:
            return httpx.Response(200, headers=length, stream=_HeldBody(data, self._gate))
        return httpx.Response(200, headers=length, content=data)
