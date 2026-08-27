#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 10:00:02.065658

Covers the remaining performance-backlog gap: cast/crew photos
(views/title/people_row.py) and avatars/profile backgrounds
(branding.avatar/background) now go through the same disk-cache-first path
views/ui.py's poster_image() already used — a cache hit swaps in the local
file path, a miss warms the cache in the background without blocking the
current render.
"""

from api_client import ApiClient


def test_people_row_uses_cached_path_on_hit(monkeypatch):
    from views.title import people_row

    calls = {"warm": []}
    monkeypatch.setattr(people_row, "cached_path", lambda src: "/tmp/cached.jpg")
    monkeypatch.setattr(people_row, "warm", lambda src: calls["warm"].append(src))

    api = ApiClient(base_url="http://test")
    people_row.build_people_row([{"name": "Actor", "profile_url": "/t/p/w185/x.jpg"}], api)

    assert calls["warm"] == []  # cache hit must not also trigger a warm fetch


def test_people_row_warms_on_cache_miss(monkeypatch):
    from views.title import people_row

    calls = {"warm": []}
    monkeypatch.setattr(people_row, "cached_path", lambda src: None)
    monkeypatch.setattr(people_row, "warm", lambda src: calls["warm"].append(src))

    api = ApiClient(base_url="http://test")
    people_row.build_people_row([{"name": "Actor", "profile_url": "/t/p/w185/x.jpg"}], api)

    assert len(calls["warm"]) == 1


def test_avatar_uses_cached_path_on_hit(monkeypatch):
    import image_disk_cache
    from branding import avatar

    calls = {"warm": []}
    monkeypatch.setattr(image_disk_cache, "cached_path", lambda src: "/tmp/cached.jpg")
    monkeypatch.setattr(image_disk_cache, "warm", lambda src: calls["warm"].append(src))

    api = ApiClient(base_url="http://test")
    avatar({"username": "alice", "avatar": "/images/abc123"}, radius=20, api=api)

    assert calls["warm"] == []


def test_avatar_warms_on_cache_miss(monkeypatch):
    import image_disk_cache
    from branding import avatar

    calls = {"warm": []}
    monkeypatch.setattr(image_disk_cache, "cached_path", lambda src: None)
    monkeypatch.setattr(image_disk_cache, "warm", lambda src: calls["warm"].append(src))

    api = ApiClient(base_url="http://test")
    avatar({"username": "alice", "avatar": "/images/abc123"}, radius=20, api=api)

    assert len(calls["warm"]) == 1
