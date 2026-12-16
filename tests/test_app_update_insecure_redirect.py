#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:21:11.794485
Revised: 2026/12/14 18:21:11.794485

A built copy's download that is redirected to a plain-http address is reported as NOT_HTTPS, not as a failure. The
app's own client refuses that hop first (api_client's request hook raises InsecureRedirectError), so the download must
turn that refusal into DownloadNotHttps itself; nothing is logged as a failed download with a traceback.
"""

import threading

import httpx
import pytest
from tests_support_update import APK, FakeApi, FakeClock, release, run_download

import api_client
from app_update import DownloadResult, State, Transport, UpdateController, UpdateTarget
from app_update_download import Downloader, DownloadNotHttps, DownloadSetup

pytestmark = pytest.mark.usefixtures("trust_test_key")


def _redirecting_transport(sent: list) -> httpx.MockTransport:
    def handler(request):
        sent.append(str(request.url))
        if request.url.host == "files.example.org":
            return httpx.Response(302, headers={"Location": "http://mirror.example.org/renar.apk"})
        return httpx.Response(200, content=APK)

    return httpx.MockTransport(handler)


def _built_copy_client_factory(transport):
    # the app's own client, as Transport gets it in a built copy: the request hook refuses plain http
    return lambda: api_client.new_http_client(transport=transport, follow_redirects=True)


def test_a_redirect_to_plain_http_in_a_built_copy_is_not_https(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(api_client, "build_channel", lambda: "windows")
    sent: list[str] = []
    ctl = UpdateController(
        FakeApi(base="https://files.example.org"),
        UpdateTarget(tmp_path, "0.22.0", "arm64-v8a"),
        Transport(client_factory=_built_copy_client_factory(_redirecting_transport(sent)), clock=FakeClock()),
    )
    ctl._release = release()
    ctl._state = State.AVAILABLE
    with caplog.at_level("ERROR", logger="renar_frontend.app_update"):
        assert run_download(ctl) is DownloadResult.NOT_HTTPS
    assert all(url.startswith("https://") for url in sent)
    assert "downloading update" not in caplog.text, "a refused link is not a failed download"
    assert not any(record.exc_info for record in caplog.records), "no traceback for a refused link"
    assert "mirror.example.org" not in caplog.text
    assert ctl.snapshot().state is State.AVAILABLE


def test_the_downloader_raises_download_not_https_for_the_refused_hop(tmp_path, monkeypatch):
    monkeypatch.setattr(api_client, "build_channel", lambda: "windows")
    sent: list[str] = []
    setup = DownloadSetup(_built_copy_client_factory(_redirecting_transport(sent)), "arm64-v8a", FakeClock())
    part = tmp_path / "renar.apk.part"
    with pytest.raises(DownloadNotHttps) as refused:
        Downloader(FakeApi(base="https://files.example.org"), setup).fetch(
            release(), part, threading.Event(), lambda _percent: None
        )
    assert "mirror.example.org" not in str(refused.value)
    assert all(url.startswith("https://") for url in sent)
