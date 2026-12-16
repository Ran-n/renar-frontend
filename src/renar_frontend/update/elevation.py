#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 11:07:05.944680
Revised: 2026/12/13 22:24:07.488389

Starting programs with administrator rights (Windows only): the update helper for an all-users install, and an older
all-users copy's uninstaller.

Both go through the UAC prompt (verb "runas"). A refused prompt raises PermissionError; any other failure to start
raises OSError. On other systems both raise OSError, since an elevated run is a Windows thing.
"""

import ctypes
import subprocess
import sys
from pathlib import Path

_SE_ERR_ACCESSDENIED = 5  # ShellExecute's answer when the user refuses the administrator prompt
_SEE_MASK_NOCLOSEPROCESS = 0x40  # ShellExecuteEx hands back the started process's handle
_SW_HIDE = 0
_ERROR_CANCELLED = 1223  # GetLastError after the user refuses the UAC prompt
_WAIT_MS = 10 * 60 * 1000  # an elevated program that runs longer than this is reported, not waited for

if sys.platform == "win32":
    from ctypes import wintypes

    class _ShellExecuteInfo(ctypes.Structure):
        """SHELLEXECUTEINFOW, the struct ShellExecuteExW fills in (the icon and monitor union is one handle)."""

        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("fMask", wintypes.ULONG),
            ("hwnd", wintypes.HWND),
            ("lpVerb", wintypes.LPCWSTR),
            ("lpFile", wintypes.LPCWSTR),
            ("lpParameters", wintypes.LPCWSTR),
            ("lpDirectory", wintypes.LPCWSTR),
            ("nShow", ctypes.c_int),
            ("hInstApp", wintypes.HINSTANCE),
            ("lpIDList", ctypes.c_void_p),
            ("lpClass", wintypes.LPCWSTR),
            ("hkeyClass", wintypes.HKEY),
            ("dwHotKey", wintypes.DWORD),
            ("hIcon", wintypes.HANDLE),
            ("hProcess", wintypes.HANDLE),
        ]


def start_elevated(exe: Path, args: list[str], cwd: Path) -> None:
    """Start `exe` with administrator rights through the UAC prompt and return without waiting for it."""
    if sys.platform != "win32":
        raise OSError("an elevated replacement needs Windows")
    answer = ctypes.windll.shell32.ShellExecuteW(None, "runas", str(exe), subprocess.list2cmdline(args), str(cwd), 0)
    if answer == _SE_ERR_ACCESSDENIED:
        raise PermissionError("the administrator prompt was refused")
    if answer <= 32:
        raise OSError(f"could not start the elevated helper (ShellExecute answered {answer})")


def run_elevated_and_wait(program: str, arguments: str, folder: Path, *, verb: str = "runas") -> int:
    """Run `program` in `folder` and return its exit code. The verb "runas" shows the UAC prompt.

    PermissionError when the prompt is refused; OSError when the program cannot start, or runs longer than ten minutes.
    """
    if sys.platform != "win32":
        raise OSError("an elevated run needs Windows")
    info = _ShellExecuteInfo()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = _SEE_MASK_NOCLOSEPROCESS
    info.lpVerb, info.lpFile, info.lpParameters = verb, program, arguments
    info.lpDirectory, info.nShow = str(folder), _SW_HIDE
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)  # the error code is read from this call, not a later one
    if not shell32.ShellExecuteExW(ctypes.byref(info)):
        error = ctypes.get_last_error()
        if error == _ERROR_CANCELLED:
            raise PermissionError("the administrator prompt was refused")
        raise OSError(f"could not start {program} (Windows error {error})")
    if not info.hProcess:
        raise OSError(f"{program} started no process to wait for")
    return _wait_for_exit_code(info.hProcess, program)


def _wait_for_exit_code(process, program: str) -> int:
    """Wait for `process` (at most ten minutes), close its handle, and return its exit code."""
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.GetExitCodeProcess.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    try:
        if kernel32.WaitForSingleObject(process, _WAIT_MS) != 0:  # WAIT_OBJECT_0 is 0
            raise OSError(f"{program} did not finish within ten minutes")
        code = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(process, ctypes.byref(code)):
            raise OSError(f"could not read the exit code of {program}")
        return code.value
    finally:
        kernel32.CloseHandle(process)
