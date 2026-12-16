#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 22:50:15.871628
Revised: 2026/12/13 22:50:30.492609

The desktop updater's failure paths, below the views: an install refused when the app closes is
recorded for the next start; a cleanup error after the swap still restarts the app and deletes the zip; a download that
cannot be checked or kept is a discarded failure; an encoded body is not size-checked against its encoded length; and
the Windows waits carry their ctypes signatures. The views and start-up guards are in
test_desktop_update_failure_views.py.
"""

import gzip
import sys
import threading
import zipfile
from pathlib import Path
from types import SimpleNamespace

import blake3
import httpx
import pytest
from tests_support_desktop_update import (
    TARGET,
    VERSION,
    ZIP_BYTES,
    FakeForge,
    FakeHttp,
    release,
    served,
    signed_assets,
)

from update import download as dl
from update import download_job, elevation, helper, install
from update.check import Offer
from update.controller import DesktopUpdater, Phase, Setup
from update.download import Reason, Transfer, fetch
from update.install import EXIT_OK, Replacement, replace_installed
from update.store import CHOICES_FILENAME, ChoiceStore

pytestmark = pytest.mark.usefixtures("trust_test_key")
ZIP = f"renar-{VERSION}-{TARGET}-portable.zip"


def _updater(tmp_path, install_fn=None) -> DesktopUpdater:
    rel = release()
    files = signed_assets()
    setup = Setup(
        target=TARGET,
        current="0.27.5",
        cache_dir=tmp_path / "cache",
        install_dir=tmp_path / "Renar",
        http=FakeHttp(served(rel, files)),
        store=ChoiceStore(tmp_path / "cache" / "updates" / CHOICES_FILENAME),
        clock=lambda: 1_000.0,
        forges=(FakeForge("GitHub", rel),),
    )
    return DesktopUpdater(setup, install=install_fn or (lambda *a: None))


def _fetch_ok(offer, dest, transfer):
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(b"zip")
    return dest


def _ready_updater(tmp_path, monkeypatch, install_fn) -> DesktopUpdater:
    """An updater whose verified download is ready for the restart."""
    monkeypatch.setattr(download_job, "fetch", _fetch_ok)
    updater = _updater(tmp_path, install_fn)
    updater.check_now()
    done = threading.Event()
    assert updater.start_download(on_done=lambda _reason: done.set()) is True
    assert done.wait(5)
    assert updater.snapshot().phase is Phase.READY
    return updater


def _offer() -> Offer:
    files = signed_assets()
    rel = release(assets=files)
    return Offer(rel, rel.assets[ZIP], files[f"{ZIP}.b3"].split()[0], files[f"{ZIP}.minisig"])


def _transfer(handler) -> Transfer:
    return Transfer(
        threading.Event(),
        lambda _p: None,
        lambda: 0.0,
        lambda: httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True),
    )


# an install refused when the app closes is recorded for the next start


@pytest.mark.parametrize("error", [PermissionError("refused"), OSError("cannot start")])
def test_a_restart_that_fails_at_close_is_named_by_the_next_start(tmp_path, monkeypatch, error):
    def refuse(*_args):
        raise error

    updater = _ready_updater(tmp_path, monkeypatch, refuse)
    updater.request_install_on_close()
    updater.on_app_exit()
    assert updater.snapshot().phase is Phase.READY  # the helper never started
    assert _updater(tmp_path).snapshot().not_installed == "0.28.0"


def test_a_restart_that_starts_at_close_records_nothing(tmp_path, monkeypatch):
    started: list = []
    updater = _ready_updater(tmp_path, monkeypatch, lambda *args: started.append(args))
    updater.request_install_on_close()
    updater.on_app_exit()
    assert len(started) == 1
    assert _updater(tmp_path).snapshot().not_installed is None


# a cleanup error after the swap does not stop the restart or the zip's deletion


def _good_job(tmp_path: Path) -> Replacement:
    zip_path = tmp_path / "updates" / f"renar-update-{ZIP}"
    zip_path.parent.mkdir(parents=True)
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr("renar.exe", b"new exe")
    install_dir = tmp_path / "Renar"
    install_dir.mkdir()
    (install_dir / "renar.exe").write_bytes(b"old exe")
    digest = blake3.blake3(zip_path.read_bytes()).hexdigest()
    return Replacement(install_dir, zip_path, digest, "renar.exe", zip_path.name)


def test_a_cleanup_error_after_the_swap_still_reports_the_install(tmp_path, monkeypatch):
    monkeypatch.setattr(install.registration, "record_installed", lambda *a, **k: False)

    def broken(*_args):
        raise OSError("the leftovers folder is locked")

    monkeypatch.setattr(install, "remove_leftovers", broken)
    job = _good_job(tmp_path)
    assert replace_installed(job) == EXIT_OK
    assert (job.install_dir / "renar.exe").read_bytes() == b"new exe"


def test_a_locked_download_does_not_stop_the_restart(tmp_path, monkeypatch):
    restarts: list = []
    monkeypatch.setattr(helper, "_restart", restarts.append)
    locked = tmp_path / "locked-download"
    locked.mkdir()  # unlink() on a folder fails: the same OSError a locked file raises
    exe = tmp_path / "Renar" / "renar.exe"
    helper._finish(exe, EXIT_OK, locked)
    assert restarts == [exe]


# a download that cannot be checked or kept is discarded, as a failure


def test_an_os_error_while_checking_the_download_is_a_failure_and_leaves_no_file(tmp_path, monkeypatch):
    def unreadable(_path, _offer):
        raise OSError("the disk went away")

    monkeypatch.setattr(dl, "verify_file", unreadable)
    dest = tmp_path / "updates" / f"renar-update-{ZIP}"
    with pytest.raises(dl.DownloadError) as info:
        fetch(_offer(), dest, _transfer(lambda request: httpx.Response(200, content=ZIP_BYTES)))
    assert info.value.reason is Reason.FAILED
    assert not dest.exists()
    assert not dest.with_name(dest.name + ".part").exists()


# an encoded body is compared with its decoded length, not the encoded one


def test_a_gzip_encoded_download_is_not_refused_for_its_encoded_length(tmp_path):
    encoded = gzip.compress(ZIP_BYTES)
    headers = {"content-encoding": "gzip", "content-length": str(len(encoded))}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=encoded, headers=headers)

    dest = tmp_path / "updates" / f"renar-update-{ZIP}"
    assert fetch(_offer(), dest, _transfer(handler)) == dest
    assert dest.read_bytes() == ZIP_BYTES


# the Windows waits carry their ctypes signatures


@pytest.mark.skipif(sys.platform != "win32", reason="the waits are Windows calls")
def test_the_exit_code_wait_declares_its_kernel32_signatures(monkeypatch):
    from ctypes import wintypes

    class _Function:
        def __init__(self, result):
            self.result, self.argtypes, self.restype = result, None, None

        def __call__(self, *_args):
            return self.result

    kernel = SimpleNamespace(
        WaitForSingleObject=_Function(0), GetExitCodeProcess=_Function(1), CloseHandle=_Function(1)
    )
    monkeypatch.setattr(elevation.ctypes, "WinDLL", lambda *_a, **_k: kernel)
    assert elevation._wait_for_exit_code(1234, "cmd.exe") == 0
    assert kernel.WaitForSingleObject.argtypes == [wintypes.HANDLE, wintypes.DWORD]
    assert kernel.GetExitCodeProcess.argtypes[0] is wintypes.HANDLE
    assert kernel.CloseHandle.argtypes == [wintypes.HANDLE]
