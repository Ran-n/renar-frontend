#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 21:00:00.000000
Revised: 2026/12/08 20:55:31.396968

The download link must be https: a release whose absolute link is plain http
is never offered, and a download refuses to send any request to a plain-http
address, including the next hop of a redirect. The refusal reaches the
Profile line or the download message, and is logged.
"""

import httpx
import pytest
from tests_support_update import APK, FakeApi, FakeClock, make, release, run_download

from renar_frontend.app_update import DownloadResult, Notice, State, Transport, UpdateController, UpdateTarget
from renar_frontend.app_update_download import DownloadNotHttps, refuse_plain_http
from renar_frontend.app_update_release import ReleaseRefusal, refusal_of, usable_release
from renar_frontend.views.update_actions import download_failure_text, notice_text

# every release here is signed with the test key, which the tests trust
pytestmark = pytest.mark.usefixtures("trust_test_key")


def with_link(url):
    rel = release()
    rel["download_url"] = url
    return rel


class TestReleaseLink:
    @pytest.mark.parametrize("url", ["/app-releases/7/download", "https://files.example.org/renar.apk"])
    def test_a_relative_or_https_link_is_allowed(self, url):
        assert refusal_of(with_link(url)) is None

    @pytest.mark.parametrize("url", ["http://files.example.org/renar.apk", "HTTP://files.example.org/x", "ftp://x/y"])
    def test_an_absolute_link_that_is_not_https_is_refused(self, url):
        assert refusal_of(with_link(url)) is ReleaseRefusal.NOT_HTTPS

    def test_an_https_scheme_in_capitals_is_still_https(self):
        assert refusal_of(with_link("HTTPS://files.example.org/renar.apk")) is None

    def test_a_non_text_link_is_malformed(self):
        assert refusal_of(with_link(7)) is ReleaseRefusal.MALFORMED

    def test_usable_release_logs_the_refused_link(self, caplog):
        rel = with_link("http://files.example.org/renar.apk")
        with caplog.at_level("ERROR", logger="renar_frontend.app_update_release"):
            assert usable_release(rel, "0.22.0") is None
        assert "release 0.23.0 not offered: not_https" in caplog.text

    def test_a_check_that_finds_a_plain_http_link_offers_nothing_and_says_why(self, tmp_path):
        ctl = make(tmp_path, FakeApi(with_link("http://files.example.org/renar.apk")))
        assert ctl.check_now() is None
        snap = ctl.snapshot()
        assert snap.state is State.IDLE
        assert snap.notice is Notice.RELEASE_NOT_HTTPS


class TestRequestGuard:
    def test_an_https_request_passes(self):
        assert refuse_plain_http(httpx.Request("GET", "https://files.example.org/renar.apk")) is None

    def test_a_plain_http_request_is_refused_without_its_address(self):
        request = httpx.Request("GET", "http://files.example.org/renar.apk?token=secret")
        with pytest.raises(DownloadNotHttps) as refused:
            refuse_plain_http(request)
        assert "secret" not in str(refused.value)
        assert "files.example.org" not in str(refused.value)


class TestDownloadRefusal:
    def test_a_download_to_a_plain_http_address_sends_nothing(self, tmp_path):
        sent = []

        def handler(request):
            sent.append(request)
            return httpx.Response(200, content=APK)

        ctl = make(tmp_path, FakeApi(base="http://backend"), handler=handler)
        ctl._release = release()
        ctl._state = State.AVAILABLE
        assert run_download(ctl) is DownloadResult.NOT_HTTPS
        assert sent == []
        assert ctl.snapshot().state is State.AVAILABLE

    def test_a_redirect_to_plain_http_is_refused_before_that_hop_is_sent(self, tmp_path, caplog):
        sent = []

        def handler(request):
            sent.append(str(request.url))
            if request.url.host == "files.example.org":
                return httpx.Response(302, headers={"Location": "http://mirror.example.org/renar.apk"})
            return httpx.Response(200, content=APK)

        transport = httpx.MockTransport(handler)
        ctl = UpdateController(
            FakeApi(base="https://files.example.org"),
            UpdateTarget(tmp_path, "0.22.0", "arm64-v8a"),
            # as the app's own client does: follow redirects, so the next hop is what must be refused
            Transport(
                client_factory=lambda: httpx.Client(transport=transport, follow_redirects=True), clock=FakeClock()
            ),
        )
        ctl._release = release()
        ctl._state = State.AVAILABLE
        with caplog.at_level("ERROR", logger="renar_frontend.app_update"):
            assert run_download(ctl) is DownloadResult.NOT_HTTPS
        assert all(url.startswith("https://") for url in sent)
        assert "mirror.example.org" not in caplog.text
        assert ctl.snapshot().state is State.AVAILABLE

    def test_a_download_over_https_is_not_refused(self, tmp_path):
        ctl = make(tmp_path, FakeApi(), handler=lambda request: httpx.Response(200, content=APK))
        ctl._release = release()
        ctl._state = State.AVAILABLE
        assert run_download(ctl) is DownloadResult.OK


class TestMessages:
    def test_the_download_message_says_the_address_is_not_https(self):
        assert "https" in download_failure_text(DownloadResult.NOT_HTTPS, lambda s: s)

    def test_the_profile_line_says_the_address_is_not_https(self):
        assert "https" in notice_text(Notice.RELEASE_NOT_HTTPS, lambda s: s)


@pytest.mark.parametrize("url", ["files/renar.apk", "renar.apk", "//files.example.org/renar.apk"])
def test_a_link_that_is_neither_absolute_nor_a_backend_path_is_malformed(url):
    assert refusal_of(with_link(url)) is ReleaseRefusal.MALFORMED


def test_a_backend_path_with_its_leading_slash_is_still_usable():
    assert refusal_of(with_link("/app-releases/7/download")) is None
