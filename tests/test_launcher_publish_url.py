#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 04:40:06.326688
Revised: 2026/12/23 21:56:19.312461

`--publish` sends the admin token and the Cloudflare Access secret only over https (plain http to this computer only).
Both paths are covered: `_publish_credentials` (the build's own call, and the development guide one-liner's) and
`_publish_apks` (which the one-liner calls directly with a hand-built target, so it cannot rely on `_build`'s check).
"""

import sys
from unittest.mock import MagicMock, patch

import httpx
import pytest

from renar_frontend import launcher as launcher_mod

_ALLOWED = [
    "https://api.renar.app",
    "https://API.renar.app/",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "http://localhost",
    "http://[::1]:8000",
]
_REFUSED = [
    "http://api.renar.app",
    "http://localhost.evil.com",
    "http://127.0.0.1.evil.com",
    "http://localhost@example.com",
    "http://evil.com/?host=localhost",
    "http://0.0.0.0:8000",
    "ftp://api.renar.app",
    "api.renar.app",
    "https://",
    "",
]


class _PastTheCheck(Exception):
    """Raised by the fake signing-key step: the URL check let the publish go on."""


def _reached(*_args):
    raise _PastTheCheck


@pytest.mark.parametrize("url", _ALLOWED)
def test_https_and_loopback_http_are_allowed(url):
    launcher_mod._check_publish_url(url)  # no exception


@pytest.mark.parametrize("url", _REFUSED)
def test_any_other_address_is_refused(url):
    with pytest.raises(SystemExit, match="is not an https:// address"):
        launcher_mod._check_publish_url(url)


def test_credentials_refuse_plain_http_before_the_keyring_is_read(monkeypatch):
    monkeypatch.setenv("RENAR_BUILD_API_URL", "http://api.renar.app")
    keyring = MagicMock()
    with patch.dict(sys.modules, {"keyring": keyring}), pytest.raises(SystemExit, match="not an https"):
        launcher_mod._publish_credentials("apk", ["--split-per-abi"])
    keyring.get_password.assert_not_called()


@pytest.mark.parametrize("url", _REFUSED[:3])
def test_publish_apks_refuses_before_any_request_or_key_use(tmp_path, monkeypatch, url):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RENAR_BUILD_API_URL", url)
    monkeypatch.setattr(launcher_mod, "decrypt_signing_key", _reached)
    seen: list[str] = []

    def handler(request):
        seen.append(str(request.url))
        return httpx.Response(201, json={})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(SystemExit, match="is not an https://"):
        launcher_mod._publish_apks(None, launcher_mod.PublishTarget("/panel", "tok"), client=client)
    assert seen == []


def test_publish_apks_refuses_plain_http_before_the_client_is_used(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RENAR_BUILD_API_URL", "http://api.renar.app")
    monkeypatch.setattr(launcher_mod, "decrypt_signing_key", _reached)
    client = MagicMock()
    with pytest.raises(SystemExit, match="is not an https://"):
        launcher_mod._publish_apks(None, launcher_mod.PublishTarget("/panel", "tok"), client=client)
    client.post.assert_not_called()
    client.close.assert_not_called()


@pytest.mark.parametrize("url", ["https://api.renar.app", "http://127.0.0.1:8000", "http://localhost:8000"])
def test_publish_apks_goes_on_for_allowed_addresses(tmp_path, monkeypatch, url):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RENAR_BUILD_API_URL", url)
    monkeypatch.setattr(launcher_mod, "decrypt_signing_key", _reached)
    with pytest.raises(_PastTheCheck):
        launcher_mod._publish_apks(None, launcher_mod.PublishTarget("/panel", "tok"), client=MagicMock())
