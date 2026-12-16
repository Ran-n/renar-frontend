#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:08:41.121238
Revised: 2026/12/14 01:02:58.640915

The updater's remembered choices: automatic checks on or off, and the version the user skipped.

A JSON file in the app's updates folder. A file that can't be read gives the defaults (and a WARNING); a file that can't
be written is logged as an ERROR and the choice holds until the app closes.
"""

import json
import logging
import os
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from update import LOGGER_NAME

_log = logging.getLogger(LOGGER_NAME)

CHOICES_FILENAME = "choices.json"


@dataclass(frozen=True)
class Choices:
    auto: bool = True  # "Check for updates automatically"
    skipped: str | None = None  # the version "Skip this version" named
    server: str | None = None  # the newest backend version a server answer named, across runs (ServerWatch)


class ChoiceStore:
    def __init__(self, path: Path):
        self._path = path

    def load(self) -> Choices:
        if not self._path.is_file():
            return Choices()
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            server = data.get("server")
            return Choices(
                auto=bool(data.get("auto", True)),
                skipped=data.get("skipped"),
                server=server if isinstance(server, str) else None,
            )
        except (OSError, ValueError, AttributeError):
            _log.warning("update choices in %s are unreadable; using the defaults", self._path, exc_info=True)
            return Choices()

    def save(self, choices: Choices) -> None:
        """Write the file whole: a temp file beside it, renamed over it, so a crash mid-write keeps the old choices."""
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            temp = self._path.with_name(f".{self._path.name}.{uuid.uuid4().hex}.tmp")
            try:
                temp.write_text(json.dumps(asdict(choices)), encoding="utf-8")
                os.replace(temp, self._path)
            finally:
                temp.unlink(missing_ok=True)
        except OSError:
            _log.error("could not save the update choices to %s", self._path, exc_info=True)
