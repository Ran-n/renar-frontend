#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:45:11.523692
Revised: 2026/12/13 22:29:31.973506

Shared fakes for the desktop updater tests: a signed portable zip (signed with the throwaway test key of
tests_support_signing.py, which `trust_test_key` trusts), a release record for it, and an HTTP stand-in that answers
from a dict. No test reaches the network.
"""

import hashlib

import blake3
from tests_support_signing import TEST_KEY, TEST_SECRET

import update_signature
from update.release import Asset, Release

VERSION = "0.28.0"
TARGET = "windows-x64"
ZIP_NAME = f"renar-{VERSION}-{TARGET}-portable.zip"
ZIP_BYTES = b"PK\x03\x04" + b"renar-desktop-update-" * 3000


def signed_assets(data: bytes = ZIP_BYTES, name: str | None = None, version: str = VERSION) -> dict[str, bytes | str]:
    """The zip, its `.b3` text and its `.minisig` text, as a forge would publish them."""
    name = name or f"renar-{version}-{TARGET}-portable.zip"
    b3 = blake3.blake3(data).hexdigest()
    blake2b = hashlib.blake2b(data, digest_size=64).digest()
    comment = update_signature.trusted_comment(version, name, b3)
    minisig = update_signature.sign(TEST_SECRET, TEST_KEY, blake2b, comment)
    return {name: data, f"{name}.b3": f"{b3}  {name}\n", f"{name}.minisig": minisig}


def release(version: str = VERSION, **options) -> Release:
    """A release whose assets sit under `url_root`; options: source, prerelease, assets, url_root.

    The zip's size is announced.
    """
    files = options.get("assets") or signed_assets(version=version)
    root = options.get("url_root", "https://downloads.example.test")
    listed = {
        name: Asset(name, f"{root}/{version}/{name}", len(body) if isinstance(body, bytes) else None)
        for name, body in files.items()
    }
    return Release(version, options.get("prerelease", False), listed, options.get("source", "GitHub"))


class FakeHttp:
    """Answers each URL from `answers`: a value, or an exception to raise. Unknown URLs raise like a 404."""

    def __init__(self, answers: dict[str, object]):
        self.answers = answers
        self.asked: list[str] = []

    def _answer(self, url: str):
        self.asked.append(url)
        if url not in self.answers:
            from update.http import HttpProblem

            raise HttpProblem("the server answered 404")
        value = self.answers[url]
        if isinstance(value, Exception):
            raise value
        return value

    def get_json(self, url: str):
        return self._answer(url)

    def get_text(self, url: str) -> str:
        return self._answer(url)

    def get_bytes(self, url: str) -> bytes:
        return self._answer(url)


class FakeForge:
    """A release source that returns `result` (a Release) or raises SourceProblem(`result` as a string)."""

    def __init__(self, name: str, result):
        self.name = name
        self.result = result

    def latest(self, http) -> Release:
        from update.source import SourceProblem

        if isinstance(self.result, Exception):
            raise SourceProblem(str(self.result))
        return self.result


def served(rel: Release, files: dict[str, bytes | str]) -> dict[str, bytes | str]:
    """The answers an HTTP fake needs for `rel`: each asset's URL mapped to the bytes or text published under it."""
    return {asset.url: files[name] for name, asset in rel.assets.items() if name in files}
