#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 11:27:41.334995
Revised: 2026/12/13 22:26:02.428211

The desktop updater end to end: a fake forge offers a signed test zip, the check verifies its proof, the
real download job streams the zip (over an httpx mock transport), and the verified file is READY. A tampered zip is
refused and never becomes READY. No test reaches the network.
"""

import threading

import httpx
import pytest
from tests_support_desktop_update import TARGET, ZIP_NAME, FakeForge, FakeHttp, release, served, signed_assets

from update import download_job
from update.controller import DesktopUpdater, Phase, Setup
from update.download import Reason
from update.store import CHOICES_FILENAME, ChoiceStore

pytestmark = pytest.mark.usefixtures("trust_test_key")


def _updater(tmp_path, files: dict, forge_release) -> DesktopUpdater:
    setup = Setup(
        target=TARGET,
        current="0.27.5",
        cache_dir=tmp_path / "cache",
        install_dir=tmp_path / "Renar",
        http=FakeHttp(served(forge_release, files)),
        store=ChoiceStore(tmp_path / "cache" / "updates" / CHOICES_FILENAME),
        clock=lambda: 1_000.0,
        forges=(FakeForge("GitHub", forge_release),),
    )
    return DesktopUpdater(setup, install=lambda *a: None)


def _serve_zip_from(monkeypatch, zip_url_to_bytes: dict[str, bytes]) -> None:
    """Make the download job's HTTP client answer the zip's URL with `zip_url_to_bytes` (and nothing else)."""

    def handler(request: httpx.Request) -> httpx.Response:
        body = zip_url_to_bytes[str(request.url)]
        return httpx.Response(200, content=body, headers={"content-length": str(len(body))})

    def client(user_agent: str = "") -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)

    monkeypatch.setattr(download_job, "default_client", client)


def _download(updater: DesktopUpdater) -> Reason | None:
    done = threading.Event()
    result: list = []

    def on_done(reason):
        result.append(reason)
        done.set()

    assert updater.start_download(on_done=on_done) is True
    assert done.wait(10)
    return result[0]


def test_a_signed_zip_from_a_fake_forge_is_offered_downloaded_verified_and_ready(tmp_path, monkeypatch):
    files = signed_assets()
    forge_release = release(assets=files)
    zip_url = forge_release.assets[ZIP_NAME].url
    _serve_zip_from(monkeypatch, {zip_url: files[ZIP_NAME]})
    updater = _updater(tmp_path, files, forge_release)

    assert updater.check_now().status.value == "available"
    assert updater.snapshot().phase is Phase.AVAILABLE
    assert _download(updater) is None

    snap = updater.snapshot()
    assert snap.phase is Phase.READY
    kept = tmp_path / "cache" / "updates" / f"renar-update-{ZIP_NAME}"
    assert kept.read_bytes() == files[ZIP_NAME]


def test_a_tampered_zip_from_the_same_forge_is_refused_and_never_ready(tmp_path, monkeypatch):
    files = signed_assets()
    forge_release = release(assets=files)
    zip_url = forge_release.assets[ZIP_NAME].url
    _serve_zip_from(monkeypatch, {zip_url: files[ZIP_NAME] + b"tampered"})
    updater = _updater(tmp_path, files, forge_release)

    updater.check_now()
    reason = _download(updater)

    assert reason in (Reason.DAMAGED, Reason.UNSIGNED)
    assert updater.snapshot().phase is Phase.AVAILABLE
    assert not (tmp_path / "cache" / "updates" / f"renar-update-{ZIP_NAME}").exists()
