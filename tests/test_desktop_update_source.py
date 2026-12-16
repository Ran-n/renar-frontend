#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:45:13.085155
Revised: 2026/12/13 22:26:02.710194

What the forges say and how it is read: the GitHub and GitLab answers become a `Release` (the GitLab project is
public, so its feed is read anonymously), an unreadable answer or a failed request is a SourceProblem with its reason,
the pre-release and newer-version rules, the build target stamp, and the target's asset names. The HTTP client refuses
plain http and sends only the basics.
"""

import sys
import types

import pytest
from tests_support_desktop_update import FakeHttp

from update import target
from update.http import Http, HttpProblem, require_https
from update.release import offered, version_of_tag
from update.source import GitHubSource, GitLabSource, SourceProblem

GITHUB_ANSWER = {
    "tag_name": "v0.28.0",
    "prerelease": False,
    "assets": [{"name": "renar-0.28.0-windows-x64-portable.zip", "browser_download_url": "https://h/z", "size": 42}],
}
GITLAB_ANSWER = {
    "tag_name": "v0.28.0",
    "upcoming_release": False,
    "assets": {"links": [{"name": "renar-0.28.0-windows-x64-portable.zip", "direct_asset_url": "https://g/z"}]},
}


def test_github_answer_becomes_a_release_with_sizes_and_a_v_stripped():
    rel = GitHubSource().parse(GITHUB_ANSWER)
    assert (rel.version, rel.prerelease, rel.source) == ("0.28.0", False, "GitHub")
    asset = rel.assets["renar-0.28.0-windows-x64-portable.zip"]
    assert (asset.url, asset.size) == ("https://h/z", 42)


def test_gitlab_answer_uses_the_direct_asset_link():
    rel = GitLabSource().parse(GITLAB_ANSWER)
    assert rel.source == "GitLab"
    assert rel.assets["renar-0.28.0-windows-x64-portable.zip"].url == "https://g/z"
    assert rel.assets["renar-0.28.0-windows-x64-portable.zip"].size is None


def test_both_forges_point_at_the_public_project():
    assert GitHubSource.url == "https://api.github.com/repos/Ran-n/renar-frontend/releases/latest"
    assert GitLabSource.url == "https://gitlab.com/api/v4/projects/Ran-n%2Frenar-frontend/releases/permalink/latest"


def test_an_answer_without_a_tag_is_a_source_problem():
    http = FakeHttp({GitHubSource.url: {"assets": []}})
    with pytest.raises(SourceProblem, match="not a release"):
        GitHubSource().latest(http)


def test_a_failed_request_is_a_source_problem_with_its_reason():
    http = FakeHttp({GitLabSource.url: HttpProblem("the server took too long to answer")})
    with pytest.raises(SourceProblem, match="took too long"):
        GitLabSource().latest(http)


def test_offered_needs_newer_and_respects_the_prerelease_rule():
    rel = GitHubSource().parse(GITHUB_ANSWER)
    assert offered(rel, "0.27.5", running_prerelease=False)
    assert not offered(rel, "0.28.0", running_prerelease=False)
    pre = type(rel)("0.28.1", True, rel.assets, "GitHub")
    assert not offered(pre, "0.27.5", running_prerelease=False)
    assert offered(pre, "0.27.5", running_prerelease=True)


def test_version_of_tag_strips_one_leading_v():
    assert version_of_tag("v0.28.0") == "0.28.0"
    assert version_of_tag("0.28.0") == "0.28.0"


def test_the_stamp_maps_desktop_flet_targets_and_machines():
    assert target.target_for_build("windows", "AMD64") == "windows-x64"
    assert target.target_for_build("linux", "aarch64") == "linux-arm64"
    assert target.target_for_build("macos", "arm64") == "macos-arm64"


def test_android_and_web_builds_stamp_no_desktop_target():
    assert target.target_for_build("apk", "arm64") == ""
    assert target.target_for_build("web", "x86_64") == ""
    assert target.target_for_build("windows", "riscv64") == ""


def test_a_missing_host_target_uses_the_build_machine(monkeypatch):
    monkeypatch.setattr(target.platform, "system", lambda: "Darwin")
    assert target.target_for_build(None, "x86_64") == "macos-x64"


def test_the_portable_zip_name_carries_the_version_and_target():
    assert target.portable_name("0.28.0", "windows-x64") == "renar-0.28.0-windows-x64-portable.zip"


def _stamp(monkeypatch, value):
    module = types.ModuleType("_build_channel")
    module.target = value
    monkeypatch.setitem(sys.modules, "_build_channel", module)


def test_build_target_reads_a_release_target_and_falls_back_to_source(monkeypatch):
    _stamp(monkeypatch, "windows-x64")
    assert target.build_target() == "windows-x64"
    _stamp(monkeypatch, "")
    assert target.build_target() == target.SOURCE
    _stamp(monkeypatch, "beos-x64")
    assert target.build_target() == target.SOURCE


def test_no_stamp_at_all_is_a_build_from_source(monkeypatch):
    monkeypatch.setitem(sys.modules, "_build_channel", None)
    assert target.build_target() == target.SOURCE


def test_plain_http_is_refused_before_a_request():
    with pytest.raises(HttpProblem, match="didn't use HTTPS"):
        require_https("http://api.example.test/x")
    require_https("https://api.example.test/x")


def test_the_http_client_fetches_json_over_https_and_refuses_a_redirect_to_http():
    import httpx

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.scheme == "https" and request.url.path == "/ok":
            return httpx.Response(200, json={"tag_name": "v1"})
        return httpx.Response(302, headers={"location": "http://x.example.test/"})

    http = Http("0.27.5", lambda: httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True))
    assert http.get_json("https://x.example.test/ok") == {"tag_name": "v1"}
    with pytest.raises(HttpProblem, match="didn't use HTTPS"):
        http.get_json("https://x.example.test/redirect")


def test_an_oversized_answer_is_refused():
    import httpx

    from update import http as http_module

    big = b"x" * (http_module.MAX_ANSWER_BYTES + 1)
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=big)))
    with pytest.raises(HttpProblem, match="too large"):
        Http("0.27.5", lambda: client).get_bytes("https://x.example.test/big")


def test_a_built_copy_refuses_a_redirect_to_plain_http_as_a_failed_request(monkeypatch):
    import httpx

    import api_client

    monkeypatch.setattr(api_client, "build_channel", lambda: "windows")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.scheme == "https":
            return httpx.Response(302, headers={"location": "http://x.example.test/"})
        return httpx.Response(200, json={})

    http = Http(
        "0.27.5", lambda: api_client.new_http_client(transport=httpx.MockTransport(handler), follow_redirects=True)
    )
    with pytest.raises(HttpProblem, match="didn't use HTTPS"):
        http.get_json("https://x.example.test/redirect")
