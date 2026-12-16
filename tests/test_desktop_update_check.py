#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:45:11.827251
Revised: 2026/12/13 22:26:02.579204

The desktop update decision (`update/check.py`) over fake forges and a fake HTTP client: two forges at once, one
failing, both failing with each reason, the pre-release rule, no build for this target, a release nobody signed, and a
proof that does not check out before any download.
"""

import pytest
from tests_support_desktop_update import (
    TARGET,
    VERSION,
    FakeForge,
    FakeHttp,
    release,
    served,
    signed_assets,
)

from update.check import Copy, Status, check
from update.http import HttpProblem
from update.release import Asset, Release
from update.source import SourceProblem

pytestmark = pytest.mark.usefixtures("trust_test_key")
CURRENT = "0.27.5"


def _check(forges, http, **kw):
    copy = Copy(kw.get("current", CURRENT), kw.get("target", TARGET), kw.get("prerelease", False))
    return check(http, copy, forges)


def _http_for(*releases: Release, files=None) -> FakeHttp:
    answers: dict[str, object] = {}
    for rel in releases:
        answers.update(served(rel, files if files is not None else signed_assets(version=rel.version)))
    return FakeHttp(answers)


def test_newer_signed_release_from_one_forge_is_offered():
    rel = release()
    result = _check([FakeForge("GitHub", rel)], _http_for(rel))
    assert result.status is Status.AVAILABLE
    assert result.offer.release.version == VERSION
    assert result.offer.zip.name == f"renar-{VERSION}-{TARGET}-portable.zip"
    assert result.version == VERSION


def test_a_failing_forge_is_ignored_while_the_other_answers():
    rel = release(source="GitLab")
    result = _check(
        [FakeForge("GitHub", SourceProblem("the connection failed")), FakeForge("GitLab", rel)], _http_for(rel)
    )
    assert result.status is Status.AVAILABLE
    assert result.reasons == ()


def test_both_forges_failing_reports_each_reason():
    forges = [
        FakeForge("GitHub", SourceProblem("the server answered 503")),
        FakeForge("GitLab", SourceProblem("timeout")),
    ]
    result = _check(forges, FakeHttp({}))
    assert result.status is Status.FAILED
    assert result.reasons == ("GitHub: the server answered 503", "GitLab: timeout")


def test_the_newest_of_two_forges_is_the_one_considered():
    older, newer = release("0.28.0"), release("0.28.2", source="GitLab")
    http = _http_for(older, newer)
    result = _check([FakeForge("GitHub", older), FakeForge("GitLab", newer)], http)
    assert result.version == "0.28.2"
    assert result.offer.release.version == "0.28.2"


def test_not_newer_is_up_to_date():
    rel = release(VERSION)
    result = _check([FakeForge("GitHub", rel)], FakeHttp({}), current=VERSION)
    assert result.status is Status.UP_TO_DATE
    assert result.offer is None


def test_a_prerelease_is_offered_only_to_a_prerelease_copy():
    rel = Release("0.28.1", True, release("0.28.1").assets, "GitHub")
    http = _http_for(rel)
    assert _check([FakeForge("GitHub", rel)], http).status is Status.UP_TO_DATE
    assert _check([FakeForge("GitHub", rel)], http, prerelease=True).status is Status.AVAILABLE


def test_no_build_for_this_target_is_no_build():
    rel = release(assets={"renar-0.28.0-linux-x64-portable.zip": b"x"})
    result = _check([FakeForge("GitHub", rel)], FakeHttp({}))
    assert result.status is Status.NO_BUILD
    assert result.version == VERSION


def test_a_missing_minisig_counts_as_no_build():
    files = signed_assets()
    del files[f"renar-{VERSION}-{TARGET}-portable.zip.minisig"]
    rel = release(assets=files)
    assert _check([FakeForge("GitHub", rel)], FakeHttp({})).status is Status.NO_BUILD


def test_a_release_nobody_signed_is_unsigned_and_never_offered():
    files = signed_assets()
    files[f"renar-{VERSION}-{TARGET}-portable.zip.minisig"] = files[
        f"renar-{VERSION}-{TARGET}-portable.zip.minisig"
    ].replace("trusted comment: renar-release-v2", "trusted comment: renar-release-v2 x")
    rel = release(assets=files)
    result = _check([FakeForge("GitHub", rel)], _http_for(rel, files=files))
    assert result.status is Status.UNSIGNED
    assert result.offer is None


def test_a_statement_for_another_file_is_refused_before_download():
    files = signed_assets(name=f"renar-{VERSION}-{TARGET}-portable.zip")
    other = signed_assets(name="renar-0.28.0-linux-x64-portable.zip")
    files[f"renar-{VERSION}-{TARGET}-portable.zip.minisig"] = other["renar-0.28.0-linux-x64-portable.zip.minisig"]
    rel = release(assets=files)
    assert _check([FakeForge("GitHub", rel)], _http_for(rel, files=files)).status is Status.UNSIGNED


def test_an_unreadable_b3_file_is_a_failure_not_an_offer():
    files = signed_assets()
    files[f"renar-{VERSION}-{TARGET}-portable.zip.b3"] = "not a hash\n"
    rel = release(assets=files)
    result = _check([FakeForge("GitHub", rel)], _http_for(rel, files=files))
    assert result.status is Status.FAILED
    assert "BLAKE3" in result.reasons[0]


def test_a_plain_http_zip_link_is_refused():
    rel = release(url_root="http://downloads.example.test")
    result = _check([FakeForge("GitHub", rel)], _http_for(rel))
    assert result.status is Status.FAILED
    assert result.reasons == ("GitHub: the server didn't use HTTPS",)


def test_a_failed_request_for_the_proof_is_a_failure():
    rel = release()
    http = FakeHttp({rel.assets[f"renar-{VERSION}-{TARGET}-portable.zip.b3"].url: HttpProblem("the connection failed")})
    result = _check([FakeForge("GitHub", rel)], http)
    assert result.status is Status.FAILED
    assert result.reasons == ("GitHub: the connection failed",)


def test_an_older_signed_release_is_offered_when_the_newest_is_unsigned():
    newest = release("0.29.0", source="GitHub", assets=signed_assets(version="0.28.0"))
    older = release("0.28.2", source="GitLab")
    result = _check([FakeForge("GitHub", newest), FakeForge("GitLab", older)], _http_for(older))
    assert result.status is Status.AVAILABLE
    assert result.version == "0.28.2"


def test_asset_objects_carry_the_announced_size():
    rel = release()
    zip_asset = rel.assets[f"renar-{VERSION}-{TARGET}-portable.zip"]
    assert isinstance(zip_asset, Asset)
    assert zip_asset.size == len(signed_assets()[f"renar-{VERSION}-{TARGET}-portable.zip"])


def test_one_forge_raising_anything_is_ignored_while_the_other_answers():
    rel = release(source="GitLab")

    class Broken(FakeForge):
        def latest(self, http):
            raise RuntimeError("a bug in one forge's answer")

    result = _check([Broken("GitHub", None), FakeForge("GitLab", rel)], _http_for(rel))
    assert result.status is Status.AVAILABLE
    assert result.reasons == ()
