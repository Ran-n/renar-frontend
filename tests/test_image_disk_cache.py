#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/29 17:15:00.000000
Revised: 2026/08/29 17:16:29.084908

Tests for image_disk_cache.py — init, _key, cached_path, and warm (including
the _fetch closure that is submitted to the thread pool).

Uses a real tmp directory (pytest's tmp_path fixture) for cache-hit/miss
tests; patches the module-level _executor and _client to run _fetch
synchronously so atomic-rename and inflight logic can be verified without
real network calls.  Module-level state (_cache_dir, _inflight) is reset
around every test via an autouse fixture.
"""

from unittest.mock import MagicMock, patch

import pytest

import image_disk_cache as idc


@pytest.fixture(autouse=True)
def _reset_module_state():
    orig_dir = idc._cache_dir
    orig_inflight = set(idc._inflight)
    idc._cache_dir = None
    idc._inflight.clear()
    yield
    idc._cache_dir = orig_dir
    idc._inflight.clear()
    idc._inflight.update(orig_inflight)


class TestInit:
    def test_creates_posters_subdirectory(self, tmp_path):
        idc.init(str(tmp_path))
        assert (tmp_path / "posters").is_dir()
        assert idc._cache_dir == tmp_path / "posters"

    def test_none_is_noop(self):
        idc.init(None)
        assert idc._cache_dir is None

    def test_empty_string_is_noop(self):
        idc.init("")
        assert idc._cache_dir is None

    def test_existing_subdir_is_reused(self, tmp_path):
        (tmp_path / "posters").mkdir()
        idc.init(str(tmp_path))
        assert idc._cache_dir is not None


class TestKey:
    def test_jpg_extension_preserved(self):
        assert idc._key("https://x.com/img.jpg").endswith(".jpg")

    def test_jpeg_normalised_to_jpeg(self):
        assert idc._key("https://x.com/img.jpeg").endswith(".jpeg")

    def test_png_extension_preserved(self):
        assert idc._key("https://x.com/img.png").endswith(".png")

    def test_webp_extension_preserved(self):
        assert idc._key("https://x.com/img.webp").endswith(".webp")

    def test_unknown_extension_defaults_to_jpg(self):
        assert idc._key("https://x.com/img.bmp").endswith(".jpg")

    def test_no_extension_defaults_to_jpg(self):
        assert idc._key("https://x.com/img").endswith(".jpg")

    def test_same_url_same_key(self):
        url = "https://x.com/img.jpg"
        assert idc._key(url) == idc._key(url)

    def test_different_urls_different_keys(self):
        assert idc._key("https://x.com/a.jpg") != idc._key("https://x.com/b.jpg")

    def test_key_is_hex_hash_plus_suffix(self):
        k = idc._key("https://x.com/img.png")
        name, ext = k.rsplit(".", 1)
        assert all(c in "0123456789abcdef" for c in name)
        assert ext == "png"


class TestCachedPath:
    def test_returns_none_when_cache_dir_unset(self):
        assert idc.cached_path("https://x.com/img.jpg") is None

    def test_returns_none_for_cache_miss(self, tmp_path):
        idc._cache_dir = tmp_path / "posters"
        idc._cache_dir.mkdir()
        assert idc.cached_path("https://x.com/img.jpg") is None

    def test_returns_path_for_cache_hit(self, tmp_path):
        idc._cache_dir = tmp_path / "posters"
        idc._cache_dir.mkdir()
        url = "https://x.com/img.jpg"
        key = idc._key(url)
        (idc._cache_dir / key).write_bytes(b"\xff\xd8\xff")
        result = idc.cached_path(url)
        assert result is not None
        assert result.name == key
        assert result.is_file()


class TestWarm:
    def test_noop_when_cache_dir_unset(self):
        with patch("image_disk_cache._executor") as mock_exec:
            idc.warm("https://x.com/img.jpg")
            mock_exec.submit.assert_not_called()

    def test_noop_when_already_cached(self, tmp_path):
        idc._cache_dir = tmp_path / "posters"
        idc._cache_dir.mkdir()
        url = "https://x.com/img.jpg"
        (idc._cache_dir / idc._key(url)).write_bytes(b"data")
        with patch("image_disk_cache._executor") as mock_exec:
            idc.warm(url)
            mock_exec.submit.assert_not_called()

    def test_noop_when_already_inflight(self, tmp_path):
        idc._cache_dir = tmp_path / "posters"
        idc._cache_dir.mkdir()
        url = "https://x.com/img.jpg"
        idc._inflight.add(url)
        with patch("image_disk_cache._executor") as mock_exec:
            idc.warm(url)
            mock_exec.submit.assert_not_called()

    def test_submits_to_executor_on_cache_miss(self, tmp_path):
        idc._cache_dir = tmp_path / "posters"
        idc._cache_dir.mkdir()
        url = "https://x.com/img.jpg"
        submitted = []
        with patch("image_disk_cache._executor") as mock_exec:
            mock_exec.submit.side_effect = lambda fn: submitted.append(fn)
            idc.warm(url)
        assert len(submitted) == 1
        assert url in idc._inflight

    def test_fetch_writes_file_on_200_and_clears_inflight(self, tmp_path):
        idc._cache_dir = tmp_path / "posters"
        idc._cache_dir.mkdir()
        url = "https://x.com/img.jpg"
        payload = b"\xff\xd8\xff\xe0JPEG"

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.content = payload

        captured = []
        with patch("image_disk_cache._executor") as mock_exec, patch("image_disk_cache._client") as mock_client:
            mock_exec.submit.side_effect = lambda fn: captured.append(fn)
            mock_client.get.return_value = mock_resp
            idc.warm(url)
            captured[0]()

        expected = idc._cache_dir / idc._key(url)
        assert expected.exists()
        assert expected.read_bytes() == payload
        assert url not in idc._inflight

    def test_fetch_non_200_leaves_no_file_and_clears_inflight(self, tmp_path):
        idc._cache_dir = tmp_path / "posters"
        idc._cache_dir.mkdir()
        url = "https://x.com/img.jpg"

        mock_resp = MagicMock()
        mock_resp.status_code = 404

        captured = []
        with patch("image_disk_cache._executor") as mock_exec, patch("image_disk_cache._client") as mock_client:
            mock_exec.submit.side_effect = lambda fn: captured.append(fn)
            mock_client.get.return_value = mock_resp
            idc.warm(url)
            captured[0]()

        assert not (idc._cache_dir / idc._key(url)).exists()
        assert url not in idc._inflight

    def test_fetch_network_exception_clears_inflight(self, tmp_path):
        idc._cache_dir = tmp_path / "posters"
        idc._cache_dir.mkdir()
        url = "https://x.com/img.jpg"

        captured = []
        with patch("image_disk_cache._executor") as mock_exec, patch("image_disk_cache._client") as mock_client:
            mock_exec.submit.side_effect = lambda fn: captured.append(fn)
            mock_client.get.side_effect = ConnectionError("network down")
            idc.warm(url)
            captured[0]()

        assert url not in idc._inflight

    def test_second_warm_call_for_same_url_while_inflight_is_noop(self, tmp_path):
        idc._cache_dir = tmp_path / "posters"
        idc._cache_dir.mkdir()
        url = "https://x.com/img.jpg"
        idc._inflight.add(url)
        submitted = []
        with patch("image_disk_cache._executor") as mock_exec:
            mock_exec.submit.side_effect = lambda fn: submitted.append(fn)
            idc.warm(url)
        assert submitted == []
