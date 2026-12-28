#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:31.073421
Revised: 2026/12/28 04:18:28.205177

What the window tests ask of Windows itself: that nothing outlives them, and the app's saved secrets.
The app's window is window_desktop.py's.
"""

import ctypes
import logging
import shutil
import time
from ctypes import wintypes
from pathlib import Path

import psutil

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)

_log = logging.getLogger("window_windows")
_TRIES, _PAUSE_S = 150, 0.2
_KILL_ON_JOB_CLOSE = 0x2000
_EXTENDED_LIMITS = 9
_NO_CRASH_BOXES = 0x0001 | 0x0002  # SEM_FAILCRITICALERRORS, SEM_NOGPFAULTERRORBOX
_GENERIC = 1

_kernel32.CreateJobObjectW.restype = wintypes.HANDLE
_kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
_kernel32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
_kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


class _JobLimits(ctypes.Structure):
    """JOBOBJECT_EXTENDED_LIMIT_INFORMATION, of which only the flags are used."""

    _fields_ = [
        ("times", ctypes.c_int64 * 2),
        ("flags", wintypes.DWORD),
        ("sizes", ctypes.c_size_t * 2),
        ("processes", wintypes.DWORD),
        ("affinity", ctypes.c_size_t),
        ("classes", wintypes.DWORD * 2),
        ("counters", ctypes.c_uint64 * 6),
        ("memory", ctypes.c_size_t * 4),
    ]


class _Credential(ctypes.Structure):
    """The start of CREDENTIALW."""

    _fields_ = [("flags", wintypes.DWORD), ("kind", wintypes.DWORD), ("target", wintypes.LPWSTR)]


_advapi32.CredEnumerateW.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.POINTER(ctypes.POINTER(ctypes.POINTER(_Credential))),
]
_advapi32.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
_advapi32.CredFree.argtypes = [ctypes.c_void_p]


class Leash:
    """Windows ends every program put on it, and all that those started, when it is dropped or when this program ends,
    however that happens."""

    def __init__(self) -> None:
        self._job = _kernel32.CreateJobObjectW(None, None)
        limits = _JobLimits(flags=_KILL_ON_JOB_CLOSE)
        size = ctypes.sizeof(limits)
        if not _kernel32.SetInformationJobObject(self._job, _EXTENDED_LIMITS, ctypes.byref(limits), size):
            raise ctypes.WinError(ctypes.get_last_error())
        # what is started from here on inherits it: a crash ends the program instead of asking the person at the PC
        _kernel32.SetErrorMode(_NO_CRASH_BOXES)

    def hold(self, process: int) -> None:
        """Put a process on it, by its handle, with everything it starts."""
        if not _kernel32.AssignProcessToJobObject(self._job, process):
            raise ctypes.WinError(ctypes.get_last_error())

    def drop(self) -> None:
        _kernel32.CloseHandle(self._job)


def _credentials(prefix: str) -> list[str]:
    count = wintypes.DWORD()
    found = ctypes.POINTER(ctypes.POINTER(_Credential))()
    if not _advapi32.CredEnumerateW(f"{prefix}*", 0, ctypes.byref(count), ctypes.byref(found)):
        return []  # Windows answers "not found" when there is none
    names = [found[at].contents.target for at in range(count.value)]
    _advapi32.CredFree(found)
    return names


def forget_credentials(run: str) -> None:
    """Take the sessions a run saved out of Credential Manager. `run` is the run's name, or the start of several's."""
    prefix = f"renar-test/{run}"
    for target in _credentials(prefix):
        if target.startswith(prefix):
            _advapi32.CredDeleteW(target, _GENERIC, 0)


def remove(folder: Path) -> None:
    """Delete a folder of a run that has ended. Windows lets go of an ended program's files a little later."""
    for _ in range(_TRIES):
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            return
        time.sleep(_PAUSE_S)
    _log.warning("%s couldn't be deleted whole; the next run tries again", folder)


def is_running(pid: int, since: float) -> bool:
    """Whether the process `pid` that was there at the time `since` still is."""
    try:
        return psutil.Process(pid).create_time() <= since
    except psutil.NoSuchProcess:
        return False
