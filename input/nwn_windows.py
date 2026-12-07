"""Read-only Win32 observations of one game client process and its top-level window.

Nothing here moves the cursor, sends input, activates a window or changes focus.
The user's foreground window and cursor position are only read, to prove afterwards
that the injector did not change them.
"""
from __future__ import annotations

import ctypes
import datetime
import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

_WINDOWS_TO_UNIX_100NS = 116_444_736_000_000_000
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_MONITOR_DEFAULTTONULL = 0
_MONITORINFOF_PRIMARY = 1


class NwnWindowsUnavailable(RuntimeError):
    """Raised when exact native inspection is unavailable or fails closed."""


class NwnWindowsInputFailure(NwnWindowsUnavailable):
    """A bounded failure with an explicit dispatch ambiguity bit."""

    def __init__(self, code: str, *, submitted: bool) -> None:
        super().__init__(code)
        self.submitted = submitted


@dataclass(frozen=True, slots=True)
class WindowSnapshot:
    hwnd: int
    title_sha256: str
    visible: bool
    enabled: bool
    iconic: bool
    responding: bool
    window_bounds: tuple[int, int, int, int]
    client_size: tuple[int, int]
    monitor_device: str
    monitor_primary: bool


@dataclass(frozen=True, slots=True)
class ProcessSnapshot:
    pid: int
    created_at_ns: int
    process_name: str
    executable_path: Path
    window: WindowSnapshot


if os.name == "nt":
    from ctypes import wintypes

    class _FILETIME(ctypes.Structure):
        _fields_ = (("low", wintypes.DWORD), ("high", wintypes.DWORD))

    class _RECT(ctypes.Structure):
        _fields_ = (("left", wintypes.LONG), ("top", wintypes.LONG),
                    ("right", wintypes.LONG), ("bottom", wintypes.LONG))

    class _MONITORINFOEXW(ctypes.Structure):
        _fields_ = (("cbSize", wintypes.DWORD), ("rcMonitor", _RECT), ("rcWork", _RECT),
                    ("dwFlags", wintypes.DWORD), ("szDevice", wintypes.WCHAR * 32))

    class _POINT(ctypes.Structure):
        _fields_ = (("x", wintypes.LONG), ("y", wintypes.LONG))


def set_dpi_aware() -> str:
    """Makes this process per-monitor DPI aware like the game client (v2, else v1, else system aware), so window,
    client and monitor sizes are physical pixels. Call before any window API; an awareness set earlier is kept.
    Returns the awareness in force."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    v2 = ctypes.c_void_p(-4)   # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
    try:
        user32.SetProcessDpiAwarenessContext.argtypes = (ctypes.c_void_p,)
        user32.SetProcessDpiAwarenessContext(v2)
    except AttributeError:   # before Windows 10 1703
        try:
            ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
        except (OSError, AttributeError):
            user32.SetProcessDPIAware()
    try:
        user32.GetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        user32.AreDpiAwarenessContextsEqual.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
        user32.GetAwarenessFromDpiAwarenessContext.argtypes = (ctypes.c_void_p,)
        now = user32.GetThreadDpiAwarenessContext()
        if user32.AreDpiAwarenessContextsEqual(now, v2):
            return "per_monitor_v2"
        return {2: "per_monitor", 1: "system"}.get(user32.GetAwarenessFromDpiAwarenessContext(now), "unaware")
    except AttributeError:
        return "set_unqueried"


def foreground_window() -> int:
    """Handle of the user's current foreground window (read only)."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetForegroundWindow.argtypes = ()
    user32.GetForegroundWindow.restype = wintypes.HWND
    return int(user32.GetForegroundWindow() or 0)


def cursor_position() -> tuple[int, int]:
    """The user's cursor position in screen pixels (read only)."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetCursorPos.argtypes = (ctypes.POINTER(_POINT),)
    user32.GetCursorPos.restype = wintypes.BOOL
    point = _POINT()
    if not user32.GetCursorPos(ctypes.byref(point)):
        raise NwnWindowsUnavailable("own_click_cursor_unavailable")
    return (point.x, point.y)


class WindowsNwnProbe:
    """Read exact client PID/start/window state through Win32 handles."""

    available = os.name == "nt"

    def __init__(self) -> None:
        if not self.available:
            return
        self.dpi_awareness = set_dpi_aware()   # first window API of the injector: sizes in physical pixels
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._declare_functions()

    def _declare_functions(self) -> None:
        """Declare every Win32 signature before any 64-bit handle crosses ctypes."""
        k, u, W = self._kernel32, self._user32, wintypes
        self._enum_callback_type = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
        ft = ctypes.POINTER(_FILETIME)
        signatures = [
            (k.OpenProcess, (W.DWORD, W.BOOL, W.DWORD), W.HANDLE),
            (k.CloseHandle, (W.HANDLE,), W.BOOL),
            (k.GetProcessTimes, (W.HANDLE, ft, ft, ft, ft), W.BOOL),
            (k.QueryFullProcessImageNameW, (W.HANDLE, W.DWORD, W.LPWSTR, ctypes.POINTER(W.DWORD)), W.BOOL),
            (u.EnumWindows, (self._enum_callback_type, W.LPARAM), W.BOOL),
            (u.GetWindowThreadProcessId, (W.HWND, ctypes.POINTER(W.DWORD)), W.DWORD),
            (u.GetWindowTextLengthW, (W.HWND,), ctypes.c_int),
            (u.GetWindowTextW, (W.HWND, W.LPWSTR, ctypes.c_int), ctypes.c_int),
            (u.GetWindowRect, (W.HWND, ctypes.POINTER(_RECT)), W.BOOL),
            (u.GetClientRect, (W.HWND, ctypes.POINTER(_RECT)), W.BOOL),
            (u.MonitorFromWindow, (W.HWND, W.DWORD), W.HANDLE),
            (u.GetMonitorInfoW, (W.HANDLE, ctypes.c_void_p), W.BOOL),
        ]
        for name in ("IsWindowVisible", "IsWindowEnabled", "IsIconic", "IsHungAppWindow"):
            signatures.append((getattr(u, name), (W.HWND,), W.BOOL))
        for function, args, result in signatures:
            function.argtypes = args
            function.restype = result

    def inspect(self, pid: int, created_at_ns: int, process_names: Iterable[str]) -> ProcessSnapshot:
        if not self.available:
            raise NwnWindowsUnavailable("platform_unavailable")
        if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
            raise NwnWindowsUnavailable("invalid_process_identity")
        if isinstance(created_at_ns, bool) or not isinstance(created_at_ns, int) or created_at_ns <= 0:
            raise NwnWindowsUnavailable("invalid_process_identity")
        actual_created = self._creation_time_ns(pid)
        if actual_created != created_at_ns:
            raise NwnWindowsUnavailable("stale_process_identity")
        executable_path = self._process_path(pid)
        allowed = {self._normalize_name(item) for item in process_names}
        if self._normalize_name(executable_path.name) not in allowed:
            raise NwnWindowsUnavailable("unexpected_process")
        windows = self._top_windows(pid)
        if len(windows) != 1:
            raise NwnWindowsUnavailable("expected_one_client_window")
        return ProcessSnapshot(pid, actual_created, executable_path.name, executable_path, windows[0])

    @staticmethod
    def started_at_utc(created_at_ns: int) -> str:
        """Format a Win32 100 ns creation instant without a float conversion."""
        seconds, nanoseconds = divmod(created_at_ns, 1_000_000_000)
        moment = datetime.datetime.fromtimestamp(seconds, tz=datetime.timezone.utc)
        return moment.strftime("%Y-%m-%dT%H:%M:%S") + f".{nanoseconds // 100:07d}Z"

    @staticmethod
    def _normalize_name(value: str) -> str:
        lowered = Path(value).name.casefold()
        return lowered[:-4] if lowered.endswith(".exe") else lowered

    def _open_process(self, pid: int) -> object:
        handle = self._kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            raise NwnWindowsUnavailable("process_unavailable")
        return handle

    def _creation_time_ns(self, pid: int) -> int:
        handle = self._open_process(pid)
        try:
            times = [_FILETIME() for _ in range(4)]
            if not self._kernel32.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
                raise NwnWindowsUnavailable("process_time_unavailable")
            ticks = (int(times[0].high) << 32) | int(times[0].low)
            if ticks <= _WINDOWS_TO_UNIX_100NS:
                raise NwnWindowsUnavailable("process_time_invalid")
            return (ticks - _WINDOWS_TO_UNIX_100NS) * 100
        finally:
            self._kernel32.CloseHandle(handle)

    def _process_path(self, pid: int) -> Path:
        handle = self._open_process(pid)
        try:
            capacity = 32_768
            buffer = ctypes.create_unicode_buffer(capacity)
            size = wintypes.DWORD(capacity)
            if not self._kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                raise NwnWindowsUnavailable("process_name_unavailable")
            path = Path(buffer.value)
            if not path.is_absolute():
                raise NwnWindowsUnavailable("process_path_invalid")
            return path
        finally:
            self._kernel32.CloseHandle(handle)

    def _top_windows(self, pid: int) -> list[WindowSnapshot]:
        windows: list[WindowSnapshot] = []
        callback_errors: list[BaseException] = []

        def visit(hwnd: int, _unused: int) -> bool:
            try:
                owner = wintypes.DWORD()
                self._user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
                if int(owner.value) != pid or not self._user32.IsWindowVisible(hwnd):
                    return True
                windows.append(self._window_snapshot(int(hwnd)))
                return True
            except BaseException as exc:
                callback_errors.append(exc)
                return False

        enumerated = self._user32.EnumWindows(self._enum_callback_type(visit), 0)
        if callback_errors:
            error = callback_errors[0]
            if isinstance(error, NwnWindowsUnavailable):
                raise error
            raise NwnWindowsUnavailable("window_enumeration_failed") from error
        if not enumerated:
            raise NwnWindowsUnavailable("window_enumeration_failed")
        return windows

    def _window_snapshot(self, hwnd: int) -> WindowSnapshot:
        u = self._user32
        length = min(max(int(u.GetWindowTextLengthW(hwnd)), 0), 4096)
        title = ctypes.create_unicode_buffer(length + 1)
        if length:
            u.GetWindowTextW(hwnd, title, length + 1)
        window_rect, client_rect = _RECT(), _RECT()
        if not u.GetWindowRect(hwnd, ctypes.byref(window_rect)):
            raise NwnWindowsUnavailable("window_bounds_unavailable")
        if not u.GetClientRect(hwnd, ctypes.byref(client_rect)):
            raise NwnWindowsUnavailable("client_bounds_unavailable")
        monitor = u.MonitorFromWindow(hwnd, _MONITOR_DEFAULTTONULL)
        if not monitor:
            raise NwnWindowsUnavailable("monitor_unavailable")
        info = _MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(_MONITORINFOEXW)
        if not u.GetMonitorInfoW(monitor, ctypes.byref(info)):
            raise NwnWindowsUnavailable("monitor_unavailable")
        return WindowSnapshot(
            hwnd=hwnd,
            title_sha256=hashlib.sha256(title.value.encode("utf-8")).hexdigest(),
            visible=bool(u.IsWindowVisible(hwnd)),
            enabled=bool(u.IsWindowEnabled(hwnd)),
            iconic=bool(u.IsIconic(hwnd)),
            responding=not bool(u.IsHungAppWindow(hwnd)),
            window_bounds=(int(window_rect.left), int(window_rect.top),
                           int(window_rect.right - window_rect.left), int(window_rect.bottom - window_rect.top)),
            client_size=(int(client_rect.right - client_rect.left), int(client_rect.bottom - client_rect.top)),
            monitor_device=str(info.szDevice),
            monitor_primary=bool(info.dwFlags & _MONITORINFOF_PRIMARY),
        )
