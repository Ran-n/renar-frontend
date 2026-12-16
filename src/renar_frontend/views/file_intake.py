#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:39:40.045170
Revised: 2026/12/14 01:02:56.619525

Takes one file the user picks and hands its bytes to a view: read directly
on desktop and Android, uploaded to the Flet server first on web (browsers
can't hand over a path).

On web the bytes land in a folder every visitor of the server shares, so the
name a file is stored under is never the client's: it is drawn here at random
and remembered here. The upload event's own `file_name` comes from the
browser, so it is only ever compared against the uploads this picker started,
never used as a path: a forged "../main.py" names nothing and is ignored.

Files are read on a worker thread: an export can be many megabytes, and
reading it on the event loop would freeze the app meanwhile.
"""

import logging
import re
import time
from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

import flet as ft

from i18n import tr

_log = logging.getLogger(__name__)

_UPLOAD_URL_TTL_S = 600

# the names `UploadInbox.expect` draws: uuid4 hex, nothing a client chose
_STORED_NAME = re.compile(r"[0-9a-f]{32}")


def sweep_stale_uploads(folder: Path, *, max_age_s: float = _UPLOAD_URL_TTL_S, now: float | None = None) -> int:
    """Delete uploads that nobody is waiting for any more: an upload URL
    expires after `max_age_s`, and a picker that was closed mid-upload leaves
    its file behind. A file still being written has a recent modification
    time, so it is never swept. Returns how many files were removed."""
    cutoff = (time.time() if now is None else now) - max_age_s
    try:
        entries = list(folder.iterdir())
    except OSError:
        _log.warning("could not list %s to sweep stale uploads", folder, exc_info=True)
        return 0
    removed = 0
    for path in entries:
        if not _STORED_NAME.fullmatch(path.name) or not path.is_file():
            continue
        try:
            stale = path.stat().st_mtime < cutoff
        except OSError:
            _log.warning("could not check upload %s", path, exc_info=True)
            continue
        if stale:
            delete_upload(path)
            removed += 1
    if removed:
        _log.info("removed %d stale upload(s) from %s", removed, folder)
    return removed


def _sweep_logged(folder: Path) -> None:
    """The worker-thread body of a sweep: a failure is logged, never raised into the thread pool."""
    try:
        sweep_stale_uploads(folder)
    except Exception:
        _log.warning("could not sweep stale uploads in %s", folder, exc_info=True)


def sweep_in_background(page: ft.Page, folder: Path) -> None:
    """Sweep stale uploads on a worker thread: scanning the folder is disk I/O the UI loop must not wait for."""
    page.run_thread(_sweep_logged, folder)


class UploadInbox:
    """The uploads one picker started, each under a server-chosen name."""

    def __init__(self, page: ft.Page, folder: Path):
        self._page = page
        self._folder = folder
        self._expected: dict[str, Path] = {}

    def expect(self, client_name: str) -> ft.FilePickerUploadFile:
        """What to pass to `FilePicker.upload` for the picked `client_name`."""
        self.discard(client_name)
        sweep_in_background(self._page, self._folder)
        stored = uuid4().hex
        self._expected[client_name] = self._folder / stored
        url = self._page.get_upload_url(stored, _UPLOAD_URL_TTL_S)
        return ft.FilePickerUploadFile(upload_url=url, name=client_name)

    def take(self, client_name: str | None) -> Path | None:
        """Where a finished upload was stored; None when none was started
        under that name (or it was already taken)."""
        return self._expected.pop(client_name, None)

    def discard(self, client_name: str | None) -> None:
        """Forget an upload that failed, with whatever arrived of it."""
        path = self.take(client_name)
        if path is not None:
            delete_upload(path)


def delete_upload(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        _log.warning("could not delete uploaded temp file %s", path, exc_info=True)


# The largest upload the backend takes from the app: its import limit
# (renar-backend routers/imports.py MAX_UPLOAD_BYTES, 200 MiB). A bigger file
# is refused here before it is read, so a phone never runs out of memory
# loading a file the server would turn away anyway.
MAX_FILE_BYTES = 200 * 1024 * 1024


class FileIntake:
    """A file picker for one file. `on_file(data, name)` runs on a worker
    thread; `set_status(text, error=...)` gets every step in between."""

    # Size reason: over the limits until BACKLOG B67 splits it.
    def __init__(
        self,
        page: ft.Page,
        folder: Path,
        on_file: Callable[[bytes, str], None],
        set_status: Callable[..., None],
    ):
        self._page = page
        self._on_file = on_file
        self._set_status = set_status
        self._inbox = UploadInbox(page, folder)
        self._picker = ft.FilePicker(on_upload=self._on_upload)
        # uploads abandoned by an earlier visit (or run) are cleared as a picker
        # starts, the same sweep `expect` runs before each new upload
        sweep_in_background(page, folder)

    async def pick(self, extensions: list[str]) -> bool:
        """Open the dialog. False when the user chose nothing; True when a file was picked, or the dialog's own
        failure was shown here (the caller must not replace that line)."""
        try:
            files = await self._picker.pick_files(allow_multiple=False, allowed_extensions=extensions)
        except Exception:
            _log.warning("could not open the file picker", exc_info=True)
            self._set_status(tr(self._page)("Something went wrong"), error=True)
            return True
        if not files:
            return False
        picked = files[0]
        if picked.path:
            self._page.run_thread(self._deliver, Path(picked.path), picked.name)
        elif picked.size == 0:
            # Flet reports no finished upload for it (see docs/design-decisions.md)
            self._refuse_empty()
        elif picked.size > MAX_FILE_BYTES:
            self._refuse_too_large(picked.size)
        else:
            await self._upload(picked.name)
        return True

    def _refuse_empty(self) -> None:
        self._set_status(tr(self._page)("That file is empty"), error=True)

    def _refuse_too_large(self, size: int) -> None:
        _log.warning("refused a picked file of %d bytes (limit %d)", size, MAX_FILE_BYTES)
        text = tr(self._page)("That file is too large (over {mb} MB)").format(mb=MAX_FILE_BYTES // (1024 * 1024))
        self._set_status(text, error=True)

    async def _upload(self, name: str) -> None:
        _ = tr(self._page)
        self._set_status(_("Uploading…"))
        try:
            await self._picker.upload([self._inbox.expect(name)])
        except Exception:
            _log.warning("could not upload %s", name, exc_info=True)
            self._inbox.discard(name)
            self._set_status(_("Upload failed"), error=True)

    def _on_upload(self, e: ft.FilePickerUploadEvent) -> None:
        _ = tr(self._page)
        if e.error:
            # Flet's own English text: for the log, not for the screen
            _log.warning("upload failed: %s", e.error)
            self._inbox.discard(e.file_name)
            self._set_status(_("Upload failed"), error=True)
        elif e.progress == 1:
            self._page.run_thread(self._deliver_upload, e.file_name)

    def _deliver_upload(self, name: str) -> None:
        path = self._inbox.take(name)
        if path is None:
            _log.warning("ignored an upload event for a file this picker never asked for: %r", name)
            return
        try:
            self._deliver(path, name)
        finally:
            delete_upload(path)

    def _deliver(self, path: Path, name: str) -> None:
        _ = tr(self._page)
        try:
            size = path.stat().st_size
            if size > MAX_FILE_BYTES:
                self._refuse_too_large(size)
                return
            data = path.read_bytes()
        except OSError:
            _log.warning("could not read picked file %s", path, exc_info=True)
            self._set_status(_("Could not read that file"), error=True)
            return
        if not data:
            self._refuse_empty()
            return
        self._on_file(data, name)
