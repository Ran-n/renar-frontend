#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:39:40.045170
Revised: 2026/11/25 11:34:49.031012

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
from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

import flet as ft

from i18n import tr

_log = logging.getLogger(__name__)

_UPLOAD_URL_TTL_S = 600


class UploadInbox:
    """The uploads one picker started, each under a server-chosen name."""

    def __init__(self, page: ft.Page, folder: Path):
        self._page = page
        self._folder = folder
        self._expected: dict[str, Path] = {}

    def expect(self, client_name: str) -> ft.FilePickerUploadFile:
        """What to pass to `FilePicker.upload` for the picked `client_name`."""
        self.discard(client_name)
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


class FileIntake:
    """A file picker for one file. `on_file(data, name)` runs on a worker
    thread; `set_status(text, error=...)` gets every step in between."""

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

    async def pick(self, extensions: list[str]) -> bool:
        """Open the dialog; False when the user chose nothing."""
        files = await self._picker.pick_files(allow_multiple=False, allowed_extensions=extensions)
        if not files:
            return False
        picked = files[0]
        if picked.path:
            self._page.run_thread(self._deliver, Path(picked.path), picked.name)
        elif picked.size == 0:
            # Flet reports no finished upload for it (see docs/design-decisions.md)
            self._refuse_empty()
        else:
            await self._upload(picked.name)
        return True

    def _refuse_empty(self) -> None:
        self._set_status(tr(self._page)("That file is empty"), error=True)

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
            data = path.read_bytes()
        except OSError:
            _log.warning("could not read picked file %s", path, exc_info=True)
            self._set_status(_("Could not read that file"), error=True)
            return
        if not data:
            self._refuse_empty()
            return
        self._on_file(data, name)
