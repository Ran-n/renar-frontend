#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 05:17:52.944619
Revised: 2026/12/28 05:34:31.891483

Publishing on the forges: what is sent after an upload that was cut off, and what is never sent. No forge is asked.
"""

import json
from pathlib import Path

import forge_state
import publish_forges
import pytest
import release_files
import stamps
from forge_state import OnGitHub, sha256

VERSION = "0.31.0"
Commands = list[list[str]]


@pytest.fixture
def dist(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A whole release whose signatures hold, made up."""
    for name in [*publish_forges.android_names(VERSION), *publish_forges.windows_names(VERSION, tmp_path)]:
        (tmp_path / name).write_bytes(name.encode())
        release_files.write_checksum(tmp_path / name)
        (tmp_path / f"{name}.minisig").write_text("made-up", encoding="utf-8")
    monkeypatch.setattr(publish_forges.release_env, "check_server", lambda _path, _server: None)
    monkeypatch.setattr(publish_forges, "verify", lambda _files: None)
    monkeypatch.setattr(publish_forges, "notes", lambda _tag: "made-up")
    return tmp_path


def there(dist: Path, *, is_draft: bool = True) -> OnGitHub:
    """GitHub with every file of `dist`."""
    everything = publish_forges.complete(VERSION, dist)
    return OnGitHub(is_draft, {path.name: sha256(path) for path in everything})


def without(state: OnGitHub, part: str) -> OnGitHub:
    return OnGitHub(state.is_draft, {name: digest for name, digest in state.files.items() if part not in name})


def sent(command: list[str]) -> set[str]:
    return {Path(word).name for word in command if word.endswith((".apk", ".exe", ".zip", ".b3", ".minisig"))}


def on_github(monkeypatch: pytest.MonkeyPatch, state: OnGitHub) -> None:
    monkeypatch.setattr(publish_forges, "on_github", lambda _version: state)


def test_the_first_time_everything_but_the_workflow_s_files_goes_up(
    dist: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    drafted = {
        name: digest for name, digest in there(dist).files.items() if "windows" in name and "minisig" not in name
    }
    on_github(monkeypatch, OnGitHub(True, drafted))
    asked: Commands = []
    publish_forges.github(VERSION, dist, asked.append)
    upload, publish = asked
    assert len(sent(upload)) == 15 - 4
    assert "--draft=false" in publish


def test_after_a_cut_only_what_is_missing_or_broken_goes_up(dist: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    state = without(there(dist), "universal.apk.minisig")
    state.files["renar-0.31.0-x86_64.apk"] = None  # cut off halfway
    state.files["renar-0.31.0-arm64-v8a.apk"] = "sha256:of-an-older-build"
    on_github(monkeypatch, state)
    asked: Commands = []
    publish_forges.github(VERSION, dist, asked.append)
    assert sent(asked[0]) == {
        "renar-0.31.0-universal.apk.minisig",
        "renar-0.31.0-x86_64.apk",
        "renar-0.31.0-arm64-v8a.apk",
    }
    assert "--clobber" in asked[0]


def test_a_draft_that_still_lacks_files_is_not_published(dist: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    on_github(monkeypatch, without(there(dist), "x86_64.apk"))
    asked: Commands = []
    monkeypatch.setattr(publish_forges, "run", asked.append)
    with pytest.raises(SystemExit, match="run this step again"):
        publish_forges.github(VERSION, dist, publish_forges.run)
    assert len(asked) == 1


def test_a_whole_draft_is_only_published(dist: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    on_github(monkeypatch, there(dist))
    asked: Commands = []
    publish_forges.github(VERSION, dist, asked.append)
    assert [command[2] for command in asked] == ["edit"]


@pytest.mark.parametrize(
    ("name", "why"),
    [("renar-0.31.0-windows-x86_64-setup.exe", "fetch and sign again"), ("renar-0.30.0-x86_64.apk", "aren't of this")],
)
def test_a_draft_with_a_file_nobody_signed_stops(
    name: str, why: str, dist: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = there(dist)
    state.files[name] = "sha256:other"
    on_github(monkeypatch, state)
    with pytest.raises(SystemExit, match=why):
        publish_forges.github(VERSION, dist, pytest.fail)


def test_a_published_release_is_never_changed(dist: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    public = there(dist, is_draft=False)
    on_github(monkeypatch, public)
    publish_forges.github(VERSION, dist, pytest.fail)
    on_github(monkeypatch, without(public, "x86_64.apk"))
    with pytest.raises(SystemExit, match="public without these"):
        publish_forges.github(VERSION, dist, pytest.fail)


def test_gitlab_gets_the_release_once_and_then_what_it_lacks(dist: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    on_github(monkeypatch, there(dist, is_draft=False))
    monkeypatch.setattr(publish_forges, "on_gitlab", lambda _version: None)
    asked: Commands = []
    publish_forges.gitlab(VERSION, dist, asked.append)
    assert [command[2] for command in asked] == ["create", "upload"]
    assert len(sent(asked[1])) == 15
    left = "renar-0.31.0-x86_64.apk.minisig"
    monkeypatch.setattr(publish_forges, "on_gitlab", lambda _version: there(dist).files.keys() - {left})
    asked.clear()
    publish_forges.gitlab(VERSION, dist, asked.append)
    assert [(command[2], sent(command)) for command in asked] == [("upload", {left})]


def test_gitlab_waits_for_github(dist: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    on_github(monkeypatch, there(dist))
    with pytest.raises(SystemExit, match="GitHub first"):
        publish_forges.gitlab(VERSION, dist, pytest.fail)


def test_a_signature_that_doesn_t_hold_or_another_server_stops_every_step(
    dist: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_asked: object) -> None:
        raise SystemExit("refused")

    on_github(monkeypatch, there(dist))
    monkeypatch.setattr(publish_forges, "verify", refuse)
    for step in (publish_forges.github, publish_forges.gitlab):
        with pytest.raises(SystemExit, match="refused"):
            step(VERSION, dist, pytest.fail)
    monkeypatch.setattr(publish_forges, "verify", lambda _files: None)
    monkeypatch.setattr(publish_forges.release_env, "check_server", refuse)
    with pytest.raises(SystemExit, match="refused"):
        publish_forges.proven(VERSION, dist)


def test_every_file_that_can_be_looked_into_is_asked_for_its_server(
    dist: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    looked: dict[str, str] = {}
    monkeypatch.setattr(
        publish_forges.release_env, "check_server", lambda path, server: looked.update({path.name: server})
    )
    publish_forges.proven(VERSION, dist)
    assert set(looked.values()) == {stamps.PRODUCTION}
    assert set(looked) == {*publish_forges.android_names(VERSION), "renar-0.31.0-windows-x86_64-portable.zip"}


def test_the_forges_answers_are_read() -> None:
    assets = [
        {"name": "a.apk", "state": "uploaded", "digest": "sha256:1"},
        {"name": "b.apk", "state": "starter", "digest": None},
    ]
    told = forge_state.read_github(json.dumps({"isDraft": True, "assets": assets}))
    assert told == OnGitHub(True, {"a.apk": "sha256:1", "b.apk": None})
    links = {"assets": {"count": 5, "sources": [], "links": [{"name": "a.apk", "external": False}]}}
    assert forge_state.read_gitlab(json.dumps(links)) == {"a.apk"}
