#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:08:40.380094
Revised: 2026/12/10 09:47:43.410872

The forges an update is read from: GitHub and GitLab, one class each behind `ReleaseSource`. Each answers the newest
release of the project as its own JSON, which `parse` turns into a `Release`. The backend is not asked."""

from abc import ABC, abstractmethod
from typing import Any

from update.http import Http, HttpProblem
from update.release import Asset, Release, version_of_tag

REPO_OWNER = "Ran-n"
REPO_NAME = "renar-frontend"


class SourceProblem(Exception):
    """A forge that couldn't give the newest release, with the reason in words."""


class ReleaseSource(ABC):
    name: str
    url: str

    def latest(self, http: Http) -> Release:
        """The newest release this forge reports; SourceProblem when it can't be read."""
        try:
            data = http.get_json(self.url)
        except HttpProblem as exc:
            raise SourceProblem(str(exc)) from exc
        try:
            return self.parse(data)
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise SourceProblem("the server's answer is not a release") from exc

    @abstractmethod
    def parse(self, data: Any) -> Release:
        """The `Release` of a forge answer; KeyError, TypeError or ValueError when the answer lacks a field."""


class GitHubSource(ReleaseSource):
    name = "GitHub"
    url = f"https://api.github.com/repos/{REPO_OWNER}/{REPO_NAME}/releases/latest"

    def parse(self, data: Any) -> Release:
        assets = {a["name"]: Asset(a["name"], a["browser_download_url"], a.get("size")) for a in data["assets"]}
        return Release(version_of_tag(data["tag_name"]), bool(data.get("prerelease")), assets, self.name)


class GitLabSource(ReleaseSource):
    name = "GitLab"
    url = f"https://gitlab.com/api/v4/projects/{REPO_OWNER}%2F{REPO_NAME}/releases/permalink/latest"

    def parse(self, data: Any) -> Release:
        links = data["assets"]["links"]
        assets = {link["name"]: Asset(link["name"], link.get("direct_asset_url") or link["url"]) for link in links}
        return Release(version_of_tag(data["tag_name"]), bool(data.get("upcoming_release")), assets, self.name)


FORGES: tuple[ReleaseSource, ...] = (GitHubSource(), GitLabSource())
