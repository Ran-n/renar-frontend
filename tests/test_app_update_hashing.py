#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 22:29:47.976162
Revised: 2026/12/01 00:50:52.990051

In-app updates: an APK is hashed and written in chunks, never held whole in memory.
"""

import hashlib
import io

import app_update_release


class _RecordingFile(io.BytesIO):
    def __init__(self, data: bytes):
        super().__init__(data)
        self.read_sizes: list[int] = []

    def read(self, size=-1):
        chunk = super().read(size)
        self.read_sizes.append(len(chunk))
        return chunk


class _FakeApk:
    """Only what _sha256_of uses: a path that opens its bytes."""

    def __init__(self, data: bytes):
        self.handle = _RecordingFile(data)

    def open(self, mode="rb"):
        return self.handle


def test_sha256_of_reads_the_file_in_chunks_of_at_most_one_chunk(monkeypatch):
    monkeypatch.setattr(app_update_release, "FILE_CHUNK", 1000)
    data = bytes(range(256)) * 40  # 10 240 bytes: several chunks
    apk = _FakeApk(data)
    assert app_update_release._sha256_of(apk) == hashlib.sha256(data).hexdigest()
    assert len(apk.handle.read_sizes) > 1
    assert max(apk.handle.read_sizes) <= 1000


def test_sha256_of_matches_hashlib_on_a_real_file(tmp_path):
    path = tmp_path / "release.apk"
    path.write_bytes(b"apk bytes" * 10_000)
    assert app_update_release._sha256_of(path) == hashlib.sha256(path.read_bytes()).hexdigest()
