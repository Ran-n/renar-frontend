#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:39:40.657860
Revised: 2026/12/14 01:08:17.721139

Tests for views/file_intake.py: picking a file on every platform, and what a
forged upload event can't do.
"""

import asyncio
import logging
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest

from views import file_intake
from views.file_intake import FileIntake


class _Page:
    """Runs worker functions inline and records the stored upload names."""

    _renar_lang = "en"

    def __init__(self):
        self.asked_for: list[str] = []
        self.threaded: list = []

    def get_upload_url(self, name, ttl):
        self.asked_for.append(name)
        return f"http://server/upload?f={name}"

    def run_thread(self, fn, *args):
        self.threaded.append(fn)
        fn(*args)


class _Harness:
    def __init__(self, folder: Path):
        self.folder = folder
        self.page = _Page()
        self.got: list = []
        self.statuses: list = []
        self.picker = MagicMock()
        self.picker.upload = AsyncMock()
        with patch.object(ft, "FilePicker", return_value=self.picker) as cls:
            self.intake = FileIntake(
                self.page,
                folder,
                lambda data, name: self.got.append((data, name)),
                lambda text, error=False: self.statuses.append((text, error)),
            )
        self.event = cls.call_args.kwargs["on_upload"]

    def pick(self, **file):
        self.picker.pick_files = AsyncMock(return_value=[SimpleNamespace(**file)] if file else None)
        return asyncio.run(self.intake.pick(["zip"]))

    def start_upload(self, name="my file.zip") -> Path:
        self.pick(path=None, name=name, size=5)
        return self.folder / self.page.asked_for[-1]

    def finish(self, name):
        self.event(SimpleNamespace(error=None, progress=1.0, file_name=name))


@pytest.fixture
def h(tmp_path):
    folder = tmp_path / "uploads"
    folder.mkdir()
    return _Harness(folder)


class TestForgedUploadEvents:
    """Regression: the browser's `file_name` was joined to the upload folder,
    read, then deleted: any visitor could read and delete server files, or
    another visitor's upload."""

    @pytest.mark.parametrize("forged", ["../secret.env", "someone-elses.zip"])
    def test_an_event_for_a_file_never_asked_for_touches_nothing(self, h, forged, caplog):
        target = h.folder / forged
        target.write_bytes(b"secret")
        h.finish(forged)
        assert h.got == []
        assert target.resolve().read_bytes() == b"secret"
        assert "never asked for" in caplog.text

    def test_an_absolute_path_is_not_followed(self, h, tmp_path):
        target = tmp_path / "key.pem"
        target.write_bytes(b"secret")
        h.finish(str(target))
        assert h.got == []
        assert target.exists()

    def test_a_failed_event_for_an_unknown_file_deletes_nothing(self, h, tmp_path):
        target = tmp_path / "key.pem"
        target.write_bytes(b"secret")
        h.event(SimpleNamespace(error="boom", progress=None, file_name=str(target)))
        assert target.exists()

    def test_two_visitors_uploading_the_same_name_never_share_a_file(self, tmp_path):
        one, two = _Harness(tmp_path), _Harness(tmp_path)
        assert one.start_upload("export.zip") != two.start_upload("export.zip")

    def test_the_stored_name_never_carries_the_clients(self, h):
        assert h.start_upload("../../evil.zip").parent == h.folder
        assert "evil" not in h.page.asked_for[-1]


class TestWebUpload:
    def test_a_finished_upload_is_delivered_under_its_own_name_and_deleted(self, h):
        stored = h.start_upload("my file.zip")
        stored.write_bytes(b"bytes")
        h.finish("my file.zip")
        assert h.got == [(b"bytes", "my file.zip")]
        assert not stored.exists()
        assert h.statuses == [("Uploading…", False)]

    def test_a_repeated_finish_event_is_delivered_once(self, h):
        h.start_upload("a.zip").write_bytes(b"bytes")
        h.finish("a.zip")
        h.finish("a.zip")
        assert len(h.got) == 1

    def test_progress_events_do_nothing_yet(self, h):
        h.start_upload("a.zip").write_bytes(b"half")
        h.event(SimpleNamespace(error=None, progress=0.5, file_name="a.zip"))
        assert h.got == []

    def test_a_failed_upload_drops_what_arrived_and_logs_flets_text(self, h, caplog):
        stored = h.start_upload("a.zip")
        stored.write_bytes(b"half")
        h.event(SimpleNamespace(error="HTTP 413 Payload Too Large", progress=None, file_name="a.zip"))
        assert h.statuses[-1] == ("Upload failed", True)
        assert not stored.exists()
        assert "HTTP 413 Payload Too Large" in caplog.text

    def test_an_upload_that_never_arrived_says_so(self, h, caplog):
        h.start_upload("a.zip")
        h.finish("a.zip")
        assert h.statuses[-1] == ("Could not read that file", True)
        assert "could not read picked file" in caplog.text

    def test_an_upload_call_that_fails_says_so(self, h, caplog):
        h.picker.upload = AsyncMock(side_effect=RuntimeError("socket closed"))
        h.start_upload("a.zip")
        assert h.statuses[-1] == ("Upload failed", True)
        assert "could not upload a.zip" in caplog.text
        h.finish("a.zip")
        assert h.got == []

    def test_a_file_that_cannot_be_deleted_is_logged(self, h, caplog):
        h.start_upload("a.zip").write_bytes(b"bytes")
        with patch.object(Path, "unlink", side_effect=OSError("in use")):
            h.finish("a.zip")
        assert h.got == [(b"bytes", "a.zip")]
        assert "could not delete uploaded temp file" in caplog.text


class TestDirectRead:
    def test_a_picked_path_is_read_on_a_worker_thread_and_kept(self, h, tmp_path):
        mine = tmp_path / "mine.zip"
        mine.write_bytes(b"mine")
        assert h.pick(path=str(mine), name="mine.zip") is True
        assert h.got == [(b"mine", "mine.zip")]
        assert [fn.__name__ for fn in h.page.threaded].count("_deliver") == 1
        assert mine.exists()

    def test_an_unreadable_path_says_so(self, h, tmp_path):
        h.pick(path=str(tmp_path / "gone.zip"), name="gone.zip")
        assert h.statuses == [("Could not read that file", True)]

    def test_choosing_nothing_reports_it_to_the_caller(self, h):
        assert h.pick() is False
        assert h.statuses == []


class TestEmptyFile:
    """Regression: Flet's client never reports an empty file as uploaded, so
    the screen said "Uploading…" for good."""

    def test_on_web_it_is_refused_before_the_upload(self, h):
        assert h.pick(path=None, name="a.zip", size=0) is True
        h.picker.upload.assert_not_called()
        assert h.statuses == [("That file is empty", True)]
        assert h.got == []

    def test_a_picked_path_too(self, h, tmp_path):
        (tmp_path / "a.zip").touch()
        h.pick(path=str(tmp_path / "a.zip"), name="a.zip", size=0)
        assert h.statuses == [("That file is empty", True)]
        assert h.got == []

    def test_a_path_whose_size_the_platform_does_not_tell_is_read(self, h, tmp_path):
        (tmp_path / "a.zip").write_bytes(b"bytes")
        h.pick(path=str(tmp_path / "a.zip"), name="a.zip", size=0)
        assert h.got == [(b"bytes", "a.zip")]

    def test_an_upload_that_arrived_empty_is_refused_and_deleted(self, h):
        stored = h.start_upload("a.zip")
        stored.touch()
        h.finish("a.zip")
        assert h.statuses[-1] == ("That file is empty", True)
        assert h.got == []
        assert not stored.exists()


class TestTooLargeFile:
    """A file over the backend's largest upload is refused before it is read
    or sent, so a phone never runs out of memory on it."""

    @pytest.fixture(autouse=True)
    def small_limit(self, monkeypatch):
        monkeypatch.setattr(file_intake, "MAX_FILE_BYTES", 4)

    def test_a_picked_path_is_refused_unread(self, h, tmp_path):
        (tmp_path / "big.zip").write_bytes(b"12345")
        h.pick(path=str(tmp_path / "big.zip"), name="big.zip", size=5)
        assert h.statuses == [("That file is too large (over 0 MB)", True)]
        assert h.got == []

    def test_on_web_it_is_refused_before_the_upload(self, h):
        assert h.pick(path=None, name="big.zip", size=5) is True
        h.picker.upload.assert_not_called()
        assert h.statuses == [("That file is too large (over 0 MB)", True)]

    def test_an_upload_that_arrived_too_large_is_refused_and_deleted(self, h):
        h.pick(path=None, name="big.zip", size=3)  # the browser told a smaller size, so it went up
        stored = h.folder / h.page.asked_for[-1]
        stored.write_bytes(b"12345")
        h.finish("big.zip")
        assert h.statuses[-1] == ("That file is too large (over 0 MB)", True)
        assert h.got == []
        assert not stored.exists()

    def test_a_file_at_the_limit_is_read(self, h, tmp_path):
        (tmp_path / "ok.zip").write_bytes(b"1234")
        h.pick(path=str(tmp_path / "ok.zip"), name="ok.zip", size=4)
        assert h.got == [(b"1234", "ok.zip")]


def test_another_file_can_be_picked_after_an_empty_one(h):
    h.pick(path=None, name="a.zip", size=0)
    h.start_upload("a.zip").write_bytes(b"bytes")
    h.finish("a.zip")
    assert h.got == [(b"bytes", "a.zip")]


class TestPickerFailure:
    def test_a_picker_that_cannot_open_says_so_once_and_is_logged(self, h, caplog):
        h.picker.pick_files = AsyncMock(side_effect=RuntimeError("no dialog"))
        with caplog.at_level(logging.WARNING):
            assert asyncio.run(h.intake.pick(["zip"])) is True
        assert h.statuses == [("Something went wrong", True)]
        assert sum("could not open the file picker" in r.getMessage() for r in caplog.records) == 1
