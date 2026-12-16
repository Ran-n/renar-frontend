#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/29 17:15:00.000000
Revised: 2026/12/14 01:05:35.519886

Tests for image_disk_cache.py — init, _key, cached_path, and warm (including
the _fetch closure that is submitted to the thread pool).

Uses a real tmp directory (pytest's tmp_path fixture) for cache-hit/miss
tests; patches the module-level _executor and _client to run _fetch
synchronously so atomic-rename and inflight logic can be verified without
real network calls.  Module-level state (_cache_dir, _inflight) is reset
around every test via an autouse fixture.
"""

import os
from concurrent.futures import Future
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import image_disk_cache as idc


def _stub_submit(queued: list):
    """Stand-in for executor.submit: records the job, returns a pending Future like the real one."""

    def submit(fn, *args):
        queued.append(fn)
        return Future()

    return submit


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
            mock_exec.submit.side_effect = _stub_submit(submitted)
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
            mock_exec.submit.side_effect = _stub_submit(captured)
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
            mock_exec.submit.side_effect = _stub_submit(captured)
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
            mock_exec.submit.side_effect = _stub_submit(captured)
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
            mock_exec.submit.side_effect = _stub_submit(submitted)
            idc.warm(url)
        assert submitted == []


def _answer(status: int, content: bytes, content_type: str) -> MagicMock:
    return MagicMock(status_code=status, content=content, headers={"content-type": content_type})


class TestWhatIsKept:
    URL = "https://x.com/img.jpg"

    def _save(self, tmp_path, answer):
        with patch("image_disk_cache._client") as client:
            client.get.return_value = answer
            idc._fetch_and_save(self.URL, tmp_path / idc._key(self.URL))
        return sorted(p.name for p in tmp_path.iterdir())

    def test_an_image_is_kept(self, tmp_path):
        assert self._save(tmp_path, _answer(200, b"img", "image/jpeg")) == [idc._key(self.URL)]

    def test_a_sign_in_page_answered_as_200_is_not(self, tmp_path, caplog):
        with caplog.at_level("INFO"):
            assert self._save(tmp_path, _answer(200, b"<html>", "text/html")) == []
        assert "not caching" in caplog.text

    def test_an_error_answer_is_logged(self, tmp_path, caplog):
        with caplog.at_level("INFO"):
            assert self._save(tmp_path, _answer(503, b"", "text/plain")) == []
        assert "HTTP 503" in caplog.text

    def test_a_failed_write_leaves_no_temp_file(self, tmp_path):
        with patch("image_disk_cache.os.replace", side_effect=PermissionError), pytest.raises(PermissionError):
            idc._save(tmp_path / "a.jpg", b"img")
        assert list(tmp_path.iterdir()) == []


class TestPrune:
    # Size reason: over the limits until BACKLOG B63 splits it.
    def _file(self, folder, name: str, age: float, size: int = 10):
        path = folder / name
        path.write_bytes(b"x" * size)
        stamp = path.stat().st_mtime - age
        os.utime(path, (stamp, stamp))
        return path

    def test_the_oldest_images_go_first_when_the_cache_is_full(self, tmp_path, monkeypatch):
        monkeypatch.setattr(idc, "_MAX_CACHE_BYTES", 25)
        for age, name in enumerate(("new.jpg", "mid.jpg", "old.jpg")):
            self._file(tmp_path, name, age * 100.0)
        idc._prune(tmp_path)
        assert sorted(p.name for p in tmp_path.iterdir()) == ["mid.jpg", "new.jpg"]

    def test_only_old_temp_files_are_leftovers(self, tmp_path):
        self._file(tmp_path, ".a.jpg.1.tmp", 5.0)
        self._file(tmp_path, ".b.jpg.2.tmp", idc._LEFTOVER_AGE_S + 60)
        idc._prune(tmp_path)
        assert [p.name for p in tmp_path.iterdir()] == [".a.jpg.1.tmp"]

    def test_start_prunes_off_the_calling_thread(self, tmp_path):
        with patch("image_disk_cache._executor") as executor:
            idc.init(str(tmp_path))
        executor.submit.assert_called_once_with(idc._prune, tmp_path / "posters")

    def test_an_unreadable_folder_is_logged(self, tmp_path, caplog):
        idc._prune(tmp_path / "missing")
        assert "could not prune" in caplog.text


class TestPruneGoesOn:
    """Regression: one file renamed or locked meanwhile ended the pruning."""

    @staticmethod
    def _files(folder, *names):
        for name in names:
            (folder / name).write_bytes(b"x" * 10)

    def test_a_file_gone_meanwhile_is_skipped_silently(self, tmp_path, monkeypatch, caplog):
        self._files(tmp_path, "a.jpg", "b.jpg")
        monkeypatch.setattr(idc, "_MAX_CACHE_BYTES", 0)
        real = Path.iterdir
        monkeypatch.setattr(Path, "iterdir", lambda self: [tmp_path / "gone.tmp", *real(self)])
        idc._prune(tmp_path)
        assert list(real(tmp_path)) == []
        assert caplog.text == ""

    @pytest.mark.parametrize(("method", "said"), [("stat", "could not read"), ("unlink", "could not delete")])
    def test_a_file_that_refuses_is_logged_and_the_rest_pruned(self, tmp_path, monkeypatch, caplog, method, said):
        self._files(tmp_path, "a.jpg", "b.jpg", "c.jpg")
        monkeypatch.setattr(idc, "_MAX_CACHE_BYTES", 0)
        real = getattr(Path, method)

        def refuses(self, *args, **kwargs):
            if self.name == "a.jpg":
                raise PermissionError("locked")
            return real(self, *args, **kwargs)

        monkeypatch.setattr(Path, method, refuses)
        idc._prune(tmp_path)
        monkeypatch.undo()
        assert [p.name for p in tmp_path.iterdir()] == ["a.jpg"]
        assert said in caplog.text


def test_the_shared_client_is_built_once_with_the_shared_tls_context(monkeypatch):
    import image_disk_cache
    from api_client import _tls_context

    monkeypatch.setattr(image_disk_cache, "_client", None)
    built = []

    def fake_new_http_client(**kwargs):
        built.append(kwargs)
        return MagicMock(name="client")

    monkeypatch.setattr(image_disk_cache, "new_http_client", fake_new_http_client)
    first = image_disk_cache._http()
    assert image_disk_cache._http() is first
    assert len(built) == 1
    assert built[0]["verify"] is _tls_context()
