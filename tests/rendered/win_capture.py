#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 12:40:51.346516
Revised: 2026/12/10 12:41:08.354363

Windows window helpers for the rendered tests: find a window by its process, move it out of sight, and capture it.

The capture is `PrintWindow` with PW_RENDERFULLCONTENT, which draws the window's own pixels without the real mouse,
keyboard or screen. A window moved fully off the screen still renders, so a test never shows on the user's desktop.
"""

import ctypes
from ctypes import wintypes

from PIL import Image

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
_PW_RENDERFULLCONTENT = 2
_GWL_EXSTYLE = -20
_WS_EX_LAYERED = 0x00080000
_WS_EX_TOOLWINDOW = 0x00000080
_LWA_ALPHA = 0x00000002
_NEARLY_TRANSPARENT = 1  # of 255: alpha 0 stops DWM repainting the window, and 1 is not visible
_ENUM_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

# handles are pointers: declare their types so 64-bit values are not truncated
_gdi32.CreateCompatibleDC.restype = wintypes.HDC
_gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
_gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
_gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
_gdi32.SelectObject.restype = wintypes.HGDIOBJ
_gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
_gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
_gdi32.DeleteDC.argtypes = [wintypes.HDC]
_user32.GetDC.restype = wintypes.HDC
_user32.GetDC.argtypes = [wintypes.HWND]
_user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
_user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
_user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
_user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
_user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
_user32.SetLayeredWindowAttributes.argtypes = [wintypes.HWND, wintypes.COLORREF, ctypes.c_ubyte, wintypes.DWORD]
_gdi32.GetDIBits.argtypes = [
    wintypes.HDC,
    wintypes.HBITMAP,
    wintypes.UINT,
    wintypes.UINT,
    ctypes.c_void_p,
    ctypes.c_void_p,
    wintypes.UINT,
]


class _Rect(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class _Point(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _BitmapInfoHeader(ctypes.Structure):
    _fields_ = [
        ("biSize", ctypes.c_uint32),
        ("biWidth", ctypes.c_long),
        ("biHeight", ctypes.c_long),
        ("biPlanes", ctypes.c_uint16),
        ("biBitCount", ctypes.c_uint16),
        ("biCompression", ctypes.c_uint32),
        ("biSizeImage", ctypes.c_uint32),
        ("biXPelsPerMeter", ctypes.c_long),
        ("biYPelsPerMeter", ctypes.c_long),
        ("biClrUsed", ctypes.c_uint32),
        ("biClrImportant", ctypes.c_uint32),
    ]


def windows_of(pids: set[int]) -> list[int]:
    """Visible top-level windows owned by any of `pids`, in the order Windows lists them."""
    found: list[int] = []

    def visit(hwnd, _lparam) -> bool:
        owner = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value in pids and _user32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True

    _user32.EnumWindows(_ENUM_PROC(visit), 0)
    return found


def hide_window(hwnd: int) -> None:
    """Make the window invisible to the user without stopping it: nearly transparent, kept out of the taskbar.

    A window moved off screen or minimised stops being painted by Flutter, so PrintWindow would return a stale or blank
    frame. A layered window at alpha 1 of 255 is still composed and painted, and nothing shows.
    """
    style = _user32.GetWindowLongPtrW(hwnd, _GWL_EXSTYLE)
    _user32.SetWindowLongPtrW(hwnd, _GWL_EXSTYLE, style | _WS_EX_LAYERED | _WS_EX_TOOLWINDOW)
    if not _user32.SetLayeredWindowAttributes(hwnd, 0, _NEARLY_TRANSPARENT, _LWA_ALPHA):
        raise ctypes.WinError(ctypes.get_last_error())


def capture(hwnd: int) -> Image.Image:
    """The window's current pixels as an RGB image, its full size including the frame."""
    rect = _Rect()
    if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        raise ctypes.WinError(ctypes.get_last_error())
    width, height = rect.right - rect.left, rect.bottom - rect.top
    if width <= 0 or height <= 0:
        raise RuntimeError(f"the window has no size ({width}x{height}); it may be minimised")
    screen_dc = _user32.GetDC(None)
    memory_dc = _gdi32.CreateCompatibleDC(screen_dc)
    bitmap = _gdi32.CreateCompatibleBitmap(screen_dc, width, height)
    previous = _gdi32.SelectObject(memory_dc, bitmap)
    try:
        if not _user32.PrintWindow(hwnd, memory_dc, _PW_RENDERFULLCONTENT):
            raise ctypes.WinError(ctypes.get_last_error())
        return _read_bitmap(memory_dc, bitmap, width, height=height)
    finally:
        _gdi32.SelectObject(memory_dc, previous)
        _gdi32.DeleteObject(bitmap)
        _gdi32.DeleteDC(memory_dc)
        _user32.ReleaseDC(None, screen_dc)


def _read_bitmap(dc, bitmap, width: int, *, height: int) -> Image.Image:
    header = _BitmapInfoHeader()
    header.biSize = ctypes.sizeof(_BitmapInfoHeader)
    header.biWidth, header.biHeight = width, -height  # negative: rows from the top
    header.biPlanes, header.biBitCount = 1, 32
    pixels = ctypes.create_string_buffer(width * height * 4)
    _gdi32.GetDIBits(dc, bitmap, 0, height, pixels, ctypes.byref(header), 0)
    return Image.frombuffer("RGBA", (width, height), pixels, "raw", "BGRA", 0, 1).convert("RGB")


def client_box(hwnd: int) -> tuple[int, int, int, int]:
    """The client area's box inside the window's full image: the frame (title bar, border) is left out.

    The frame changes with focus and with the real mouse pointer (a hovered close button turns red), so the rendered
    tests compare the app's own drawing only.
    """
    window = _Rect()
    client = _Rect()
    origin = _Point(0, 0)
    _user32.GetWindowRect(hwnd, ctypes.byref(window))
    _user32.GetClientRect(hwnd, ctypes.byref(client))
    _user32.ClientToScreen(hwnd, ctypes.byref(origin))
    left, top = origin.x - window.left, origin.y - window.top
    return left, top, left + client.right, top + client.bottom
