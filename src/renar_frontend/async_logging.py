#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/15 22:05:01.750270
Revised: 2026/11/15 22:08:51.455084

Logging that never makes the caller wait.

A log call formats its message and writes it out on the thread that made it.
For an error logged with its traceback that means reading the source files of
every frame from disk, and the UI's event loop logs too: one such call held it
for 2.1 s on a cold disk, with the whole app frozen meanwhile.

`configure()` stands in for `logging.basicConfig()`: the root logger gets a
handler that only puts the record on a queue, and one background thread
formats and writes the records in order.
"""

import atexit
import logging
import logging.handlers
import queue


class _EnqueueOnly(logging.handlers.QueueHandler):
    """Queue the record as it is.

    The stock handler formats the record first, so that it can be pickled for
    another process. That formatting is the slow part, and this queue never
    leaves the process, so it is left to the listener thread.
    """

    def prepare(self, record: logging.LogRecord) -> logging.LogRecord:
        return record


_listener: logging.handlers.QueueListener | None = None


def configure(
    level: int,
    fmt: str,
    *,
    root: logging.Logger | None = None,
    output: logging.Handler | None = None,
) -> bool:
    """Send the root logger's output to stderr through a background thread.

    Like `logging.basicConfig()`, does nothing when the root logger already
    has handlers (a test runner's, or an earlier call) and returns False.
    `root` and `output` default to the real root logger and a stderr handler.
    """
    global _listener
    root = root or logging.getLogger()
    if root.handlers:
        return False
    output = output or logging.StreamHandler()
    output.setFormatter(logging.Formatter(fmt))
    records: queue.SimpleQueue = queue.SimpleQueue()
    _listener = logging.handlers.QueueListener(records, output, respect_handler_level=True)
    _listener.start()
    root.addHandler(_EnqueueOnly(records))
    root.setLevel(level)
    # write out what is still queued when the app quits, whichever way it does
    atexit.register(shutdown)
    return True


def shutdown() -> None:
    """Write out every queued record and stop the background thread. Idempotent."""
    global _listener
    if _listener is None:
        return
    listener, _listener = _listener, None
    listener.stop()
