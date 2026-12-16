#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:45:12.422409
Revised: 2026/12/14 03:22:13.430952

The desktop download (`update/download.py`) over httpx's MockTransport: the finished zip is the signed one, a damaged
or unsigned file is deleted, 200 MiB is refused before (or as) bytes arrive, a plain-http redirect is refused, a
cancel and the 30-minute deadline stop it, and a stall (no data for 60 s) too.
"""

import itertools
import logging
import threading

import httpx
import pytest
from tests_support_desktop_update import TARGET, VERSION, ZIP_BYTES, release, signed_assets

from update import LOGGER_NAME, download_job
from update import download as dl
from update.check import Offer
from update.download import DownloadError, Reason, Transfer, fetch
from update.download_job import DownloadJob, DownloadPlan
from update.release import Asset

pytestmark = pytest.mark.usefixtures("trust_test_key")
ZIP = f"renar-{VERSION}-{TARGET}-portable.zip"


def _offer(body_files=None) -> Offer:
    files = body_files or signed_assets()
    rel = release(assets=files)
    zip_asset = rel.assets[ZIP]
    return Offer(rel, zip_asset, files[f"{ZIP}.b3"].split()[0], files[f"{ZIP}.minisig"])


def _transfer(handler, **options) -> Transfer:
    return Transfer(
        options.get("cancel") or threading.Event(),
        options.get("on_percent") or (lambda _p: None),
        options.get("clock") or (lambda: 0.0),
        lambda: httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True),
    )


def _serving(body: bytes, headers: dict | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body, headers=headers or {"content-length": str(len(body))})

    return handler


def _expect(reason: Reason, *fetch_args) -> None:
    """Run `fetch` with these arguments and check it refuses with `reason`, leaving no file behind."""
    dest = fetch_args[1]
    with pytest.raises(DownloadError) as info:
        fetch(*fetch_args)
    assert info.value.reason is reason
    assert not dest.exists()
    assert not dest.with_name(dest.name + ".part").exists()


def test_a_signed_download_is_kept_and_reports_progress(tmp_path):
    progress: list[int] = []
    dest = tmp_path / "updates" / "renar-update.zip"
    fetch(_offer(), dest, _transfer(_serving(ZIP_BYTES), on_percent=progress.append))
    assert dest.read_bytes() == ZIP_BYTES
    assert progress and progress[-1] == 99


def test_a_damaged_download_is_deleted(tmp_path):
    other = b"X" * len(ZIP_BYTES)
    _expect(Reason.DAMAGED, _offer(), tmp_path / "z.zip", _transfer(_serving(other)))


def test_a_download_that_is_not_the_signed_release_is_deleted(tmp_path):
    files = signed_assets()
    files[f"{ZIP}.minisig"] = signed_assets(data=b"other bytes")[f"{ZIP}.minisig"]
    _expect(Reason.UNSIGNED, _offer(files), tmp_path / "z.zip", _transfer(_serving(ZIP_BYTES)))


def test_a_size_announced_over_200_mib_is_refused_before_any_request(tmp_path):
    offer = _offer()
    too_big = dl.MAX_BYTES + 1
    offer = Offer(offer.release, Asset(ZIP, offer.zip.url, too_big), offer.blake3_hex, offer.minisig)
    calls: list[int] = []
    _expect(Reason.TOO_LARGE, offer, tmp_path / "z.zip", _transfer(lambda r: calls.append(1) or httpx.Response(200)))
    assert calls == []


def test_a_content_length_over_the_limit_stops_before_the_body(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "MAX_BYTES", 1000)
    _expect(Reason.TOO_LARGE, _offer(), tmp_path / "z.zip", _transfer(_serving(b"x" * 2000)))


def test_a_body_growing_past_the_limit_stops_the_download(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "MAX_BYTES", 1000)
    _expect(Reason.TOO_LARGE, _offer(), tmp_path / "z.zip", _transfer(_serving(b"x" * 2000, headers={})))


def test_a_redirect_to_plain_http_is_refused(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.scheme == "https":
            return httpx.Response(302, headers={"location": "http://mirror.example.test/z.zip"})
        return httpx.Response(200, content=ZIP_BYTES)

    _expect(Reason.NOT_HTTPS, _offer(), tmp_path / "z.zip", _transfer(handler))


def test_a_plain_http_link_is_refused_before_any_request(tmp_path):
    offer = _offer()
    http_zip = Asset(ZIP, "http://downloads.example.test/z.zip", offer.zip.size)
    offer = Offer(offer.release, http_zip, offer.blake3_hex, offer.minisig)
    calls: list[int] = []
    _expect(Reason.NOT_HTTPS, offer, tmp_path / "z.zip", _transfer(lambda r: calls.append(1) or httpx.Response(200)))
    assert calls == []


def test_a_cancel_stops_the_download_and_deletes_the_part(tmp_path):
    cancel = threading.Event()
    cancel.set()
    _expect(Reason.CANCELLED, _offer(), tmp_path / "z.zip", _transfer(_serving(ZIP_BYTES), cancel=cancel))


def test_the_deadline_stops_the_download(tmp_path):
    ticks = iter([0.0] + [dl.DEADLINE_S + 1.0] * 50)
    _expect(Reason.DEADLINE, _offer(), tmp_path / "z.zip", _transfer(_serving(ZIP_BYTES), clock=lambda: next(ticks)))


def test_a_stall_is_reported_as_stalled(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("no data for 60 s", request=request)

    _expect(Reason.STALLED, _offer(), tmp_path / "z.zip", _transfer(handler))


def test_a_server_error_is_a_failed_download(tmp_path):
    _expect(Reason.FAILED, _offer(), tmp_path / "z.zip", _transfer(lambda r: httpx.Response(503)))


def test_the_stall_limit_is_sixty_seconds_and_the_deadline_thirty_minutes():
    assert dl.STALL_S == 60.0
    assert dl.DEADLINE_S == 30 * 60.0
    assert dl.MAX_BYTES == 200 * 1024 * 1024


def test_the_download_sends_the_running_versions_user_agent(tmp_path):
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["user-agent"])
        return httpx.Response(200, content=ZIP_BYTES)

    client = dl.default_client("Renar/0.27.5")
    client._transport = httpx.MockTransport(handler)
    fetch(_offer(), tmp_path / "z.zip", Transfer(threading.Event(), lambda _p: None, lambda: 0.0, lambda: client))
    assert seen == ["Renar/0.27.5"]


def test_a_slow_first_byte_is_logged_once_and_the_pace_does_not_stop_anything(caplog):
    clock = iter([61.0, 61.0, 62.0])
    pace = dl._Pace(0.0, lambda: next(clock))
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        pace.arrived(10)
        pace.arrived(10)
    slow = [r for r in caplog.records if "first byte took" in r.getMessage()]
    assert len(slow) == 1
    assert pace.written == 20


def test_a_rate_under_20_kib_a_second_is_logged_once_after_ten_seconds(caplog):
    times = iter([0.0, 5.0, 12.0, 20.0])
    pace = dl._Pace(0.0, lambda: next(times))
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        pace.arrived(1_000)  # first byte at 0 s: not slow
        pace.arrived(1_000)  # 5 s in: too early to judge the rate
        pace.arrived(1_000)  # 12 s in, 3000 bytes: under 20 KiB/s, logged
        pace.arrived(1_000)  # still slow, logged already
    slow = [r for r in caplog.records if "KiB/s" in r.getMessage()]
    assert len(slow) == 1


def test_a_fast_transfer_logs_nothing(caplog):
    times = iter([0.0, 1.0, 2.0, 3.0])
    pace = dl._Pace(0.0, lambda: next(times))
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        for _ in range(3):
            pace.arrived(1024 * 1024)
    assert caplog.records == []


def test_a_slow_first_byte_is_logged_through_fetch_and_the_download_is_kept(tmp_path, caplog):
    ticks = itertools.count(0.0, 100.0)  # every clock read is 100 s after the last: the first byte is well past 60 s
    dest = tmp_path / "z.zip"
    transfer = _transfer(_serving(ZIP_BYTES), clock=lambda: next(ticks))
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        assert fetch(_offer(), dest, transfer) == dest
    assert dest.read_bytes() == ZIP_BYTES  # the download goes on and the signed file is kept
    assert any("first byte took" in record.getMessage() for record in caplog.records)


def test_a_download_that_cannot_be_kept_is_refused_without_an_error_log_of_its_own(tmp_path, caplog):
    dest = tmp_path / "z.zip"
    dest.mkdir()  # a folder in the zip's place: the finished download cannot be moved there
    with caplog.at_level(logging.ERROR, logger=LOGGER_NAME), pytest.raises(DownloadError) as info:
        fetch(_offer(), dest, _transfer(_serving(ZIP_BYTES)))
    assert info.value.reason is Reason.FAILED
    assert [record for record in caplog.records if record.levelno >= logging.ERROR] == []


def test_a_failed_keep_is_logged_once_at_error_by_the_job(tmp_path, monkeypatch, caplog):
    dest = tmp_path / "z.zip"
    dest.mkdir()
    served = httpx.MockTransport(_serving(ZIP_BYTES))
    monkeypatch.setattr(download_job, "default_client", lambda _agent: httpx.Client(transport=served))
    job = DownloadJob(DownloadPlan(_offer(), dest, "test-agent"), lambda: 0.0)
    done: list = []
    with caplog.at_level(logging.ERROR, logger=LOGGER_NAME):
        job.start(done.append)
        job.wait_stopped(10.0)
    assert done == [Reason.FAILED]
    errors = [record.getMessage() for record in caplog.records if record.levelno == logging.ERROR]
    assert len(errors) == 1 and "not downloaded" in errors[0]
