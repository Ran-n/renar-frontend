#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 02:08:19.954740
Revised: 2026/12/28 04:18:27.879402

Starts the app on a desktop of its own. Windows can hold several and shows one, so a window on another is drawn as any
other but can't come on the person's screen, into their taskbar or Alt+Tab, or take their keyboard.
`RENAR_SHOW_TEST_WINDOW=1` starts it on theirs instead, to look at it.
"""

import ctypes
import msvcrt
import os
import threading
from collections.abc import Callable, Mapping
from ctypes import wintypes
from functools import cache
from pathlib import Path

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_user32 = ctypes.WinDLL("user32", use_last_error=True)

_APP_WINDOW = "Window Class"  # what tao calls every window it makes
_WM_CLOSE = 0x0010
_GENERIC_ALL = 0x10000000
_USE_HANDLES = 0x100  # STARTF_USESTDHANDLES
_FLAGS = 0x08000000 | 0x0400  # CREATE_NO_WINDOW, CREATE_UNICODE_ENVIRONMENT
_STILL_RUNNING = 0x102  # WAIT_TIMEOUT
_ENUM_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_starting = threading.Lock()


class _StartupInfo(ctypes.Structure):
    """STARTUPINFOW."""

    _fields_ = [
        ("size", wintypes.DWORD),
        ("reserved", wintypes.LPWSTR),
        ("desktop", wintypes.LPWSTR),
        ("title", wintypes.LPWSTR),
        ("place", wintypes.DWORD * 7),
        ("flags", wintypes.DWORD),
        ("show", wintypes.WORD),
        ("reserved_size", wintypes.WORD),
        ("reserved_bytes", ctypes.c_void_p),
        ("stdin", wintypes.HANDLE),
        ("stdout", wintypes.HANDLE),
        ("stderr", wintypes.HANDLE),
    ]


class _ProcessInfo(ctypes.Structure):
    """PROCESS_INFORMATION."""

    _fields_ = [
        ("process", wintypes.HANDLE),
        ("thread", wintypes.HANDLE),
        ("pid", wintypes.DWORD),
        ("thread_id", wintypes.DWORD),
    ]


_user32.CreateDesktopW.restype = wintypes.HANDLE
_user32.CreateDesktopW.argtypes = [
    wintypes.LPCWSTR,
    ctypes.c_void_p,
    ctypes.c_void_p,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.c_void_p,
]
_user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
_user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]


def _is_shown() -> bool:
    return os.environ.get("RENAR_SHOW_TEST_WINDOW") == "1"


@cache
def _desktop() -> tuple[str, int]:
    """This run's desktop, its name and its handle. Windows takes it away with the last program on it."""
    name = f"renar-test-{os.getpid()}"
    handle = _user32.CreateDesktopW(name, None, None, 0, _GENERIC_ALL, None)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    return name, handle


class Program:
    """One program started there, with what it writes in the file `output`."""

    def __init__(self, path: Path, env: Mapping[str, str], output: Path) -> None:
        self._info = _ProcessInfo()
        with output.open("ab") as written, _starting:  # one at a time: another start would inherit this one's file
            handle = msvcrt.get_osfhandle(written.fileno())
            os.set_handle_inheritable(handle, True)
            start = _StartupInfo(flags=_USE_HANDLES, stdout=handle, stderr=handle)
            start.size = ctypes.sizeof(start)
            start.desktop = None if _is_shown() else _desktop()[0]
            self._create(path, env, start)
        _kernel32.CloseHandle(self._info.thread)
        self.handle, self.pid = self._info.process, self._info.pid

    def _create(self, path: Path, env: Mapping[str, str], start: _StartupInfo) -> None:
        said = "".join(f"{name}={env[name]}\0" for name in sorted(env, key=str.upper))
        block = ctypes.create_unicode_buffer(said + "\0")
        made = ctypes.byref(start), ctypes.byref(self._info)
        folder = str(path.parent)
        if not _kernel32.CreateProcessW(str(path), None, None, None, True, _FLAGS, block, folder, *made):
            raise ctypes.WinError(ctypes.get_last_error())

    def ended(self) -> int | None:
        """What it ended with; nothing while it runs."""
        if _kernel32.WaitForSingleObject(self.handle, 0) == _STILL_RUNNING:
            return None
        code = wintypes.DWORD()
        _kernel32.GetExitCodeProcess(self.handle, ctypes.byref(code))
        return code.value


def _windows_of(pid: int) -> list[int]:
    """The app's open windows on the desktop of the thread that asks. The window library has one more of its own, for
    its messages, which nobody can see or close."""
    found: list[int] = []

    def visit(hwnd: int, _data: int) -> bool:
        owner = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        kind = ctypes.create_unicode_buffer(64)
        _user32.GetClassNameW(hwnd, kind, len(kind))
        if owner.value == pid and _user32.IsWindowVisible(hwnd) and kind.value == _APP_WINDOW:
            found.append(hwnd)
        return True

    _user32.EnumWindows(_ENUM_PROC(visit), 0)
    return found


def _over_there(do: Callable[[], None]) -> None:
    """Run `do` on the tests' desktop: only a thread that is there reaches its windows."""

    def go() -> None:
        if _is_shown() or _user32.SetThreadDesktop(_desktop()[1]):
            do()

    thread = threading.Thread(target=go)
    thread.start()
    thread.join()


def is_on_screen(pid: int) -> bool:
    """Whether the person at the PC could see a window of the app they didn't ask for."""
    return not _is_shown() and bool(_windows_of(pid))


def press_close(pid: int) -> None:
    """What the X of the app's window does."""
    pressed: list[int] = []

    def press() -> None:
        for hwnd in _windows_of(pid):
            _user32.PostMessageW(hwnd, _WM_CLOSE, 0, 0)
            pressed.append(hwnd)

    _over_there(press)
    if not pressed:
        raise AssertionError("the app has no window to close")
