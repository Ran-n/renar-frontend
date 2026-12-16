#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 02:30:00.000000
Revised: 2026/12/14 01:48:24.981092

The Android updater's cleanup of old downloads (`app_update.UpdateController.cleanup`) decides what to keep and deletes
the rest under the controller's lock, so a download started at the same time keeps its `.part` file.
"""

from pathlib import Path

import httpx

from app_update import Transport, UpdateController, UpdateTarget


class _FakeApi:
    def app_release_download_url(self, rel):
        return ""


def _controller(tmp_path) -> UpdateController:
    transport = httpx.MockTransport(lambda request: httpx.Response(500))
    return UpdateController(
        _FakeApi(),
        UpdateTarget(tmp_path, "0.22.0", "arm64-v8a"),
        Transport(client_factory=lambda: httpx.Client(transport=transport), clock=lambda: 0.0),
    )


def test_the_cleanup_deletes_only_under_the_lock(tmp_path, monkeypatch):
    ctl = _controller(tmp_path)
    updates = tmp_path / "updates"
    updates.mkdir()
    stale = updates / "renar-0.21.0-arm64-v8a.apk.part"
    stale.write_bytes(b"partial")
    ctl._checked_ok = True
    ctl._release = None
    locked_at_each_delete: list[bool] = []
    real_unlink = Path.unlink

    def recording(self, *args, **kwargs):
        locked_at_each_delete.append(ctl._lock.locked())
        real_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", recording)
    ctl.cleanup()
    assert not stale.exists()
    assert locked_at_each_delete == [True]


def test_the_cleanup_keeps_the_release_in_use_and_its_part(tmp_path):
    ctl = _controller(tmp_path)
    updates = tmp_path / "updates"
    updates.mkdir()
    in_use = updates / "renar-0.22.1-arm64-v8a.apk.part"
    in_use.write_bytes(b"partial")
    stale = updates / "renar-0.21.0-arm64-v8a.apk.part"
    stale.write_bytes(b"partial")
    ctl._checked_ok = True
    ctl._release = {"version": "0.22.1"}
    ctl.cleanup()
    assert in_use.exists()
    assert not stale.exists()
