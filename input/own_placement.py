"""Place the registered own client window on the monitor the request names, without activation.

The target monitor comes from the request (`target_monitor`, a display device name such as
\\\\.\\DISPLAY1). A target that is the primary monitor is admitted only with
`allow_primary_placement: true` in the request.
"""
import ctypes
import os

from nwn_windows import NwnWindowsInputFailure, NwnWindowsUnavailable

if os.name == 'nt':
    from ctypes import wintypes
    from nwn_windows import _MONITORINFOEXW, _RECT

_SWP_NOZORDER, _SWP_NOACTIVATE, _SWP_NOOWNERZORDER = 0x0004, 0x0010, 0x0200


class WindowsNwnPlacement:
    """Move one exact client HWND to one named monitor without activation or z-order change."""

    available = os.name == 'nt'

    def __init__(self):
        if not self.available:
            return
        W = wintypes
        u = self._user32 = ctypes.WinDLL('user32', use_last_error=True)
        self._monitor_callback_type = ctypes.WINFUNCTYPE(W.BOOL, W.HANDLE, W.HANDLE, ctypes.POINTER(_RECT), W.LPARAM)
        for function, args, result in [
                (u.EnumDisplayMonitors, (W.HANDLE, ctypes.POINTER(_RECT), self._monitor_callback_type, W.LPARAM), W.BOOL),
                (u.GetMonitorInfoW, (W.HANDLE, ctypes.c_void_p), W.BOOL),
                (u.GetWindowThreadProcessId, (W.HWND, ctypes.POINTER(W.DWORD)), W.DWORD),
                (u.SetWindowPos, (W.HWND, W.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.UINT), W.BOOL)]:
            function.argtypes = args
            function.restype = result

    def place(self, snapshot, monitor_device, horizontal_alignment='center', fit_to_work_area=False):
        if not self.available:
            raise NwnWindowsInputFailure('window_placement_platform_unavailable', submitted=False)
        owner = wintypes.DWORD()
        self._user32.GetWindowThreadProcessId(snapshot.window.hwnd, ctypes.byref(owner))
        if int(owner.value) != snapshot.pid:
            raise NwnWindowsInputFailure('ui_window_identity_mismatch', submitted=False)
        if horizontal_alignment not in ('left', 'center', 'right'):
            raise NwnWindowsInputFailure('horizontal_alignment_invalid', submitted=False)
        if type(fit_to_work_area) is not bool:
            raise NwnWindowsInputFailure('fit_to_work_area_invalid', submitted=False)
        left, top, right, bottom = target_monitor_info(self, monitor_device)['work_area']
        available_width, available_height = right - left, bottom - top
        width, height = snapshot.window.window_bounds[2:]
        client_width, client_height = snapshot.window.client_size
        frame_width, frame_height = width - client_width, height - client_height
        if min(width, height, client_width, client_height, available_width, available_height) <= 0 or min(frame_width, frame_height) < 0:
            raise NwnWindowsInputFailure('target_monitor_too_small', submitted=False)
        if fit_to_work_area:
            slot_width = available_width // 2 if horizontal_alignment != 'center' else available_width
            width, height = min(width, slot_width), min(height, available_height)
            if width - frame_width < 640 or height - frame_height < 480:
                raise NwnWindowsInputFailure('target_monitor_too_small', submitted=False)
        elif width > available_width or height > available_height:
            raise NwnWindowsInputFailure('target_monitor_too_small', submitted=False)
        x = {'left': left, 'right': right - width}.get(horizontal_alignment, left + (available_width - width) // 2)
        y = top + (available_height - height) // 2
        changes_window_size = (width, height) != snapshot.window.window_bounds[2:]
        if not self._user32.SetWindowPos(snapshot.window.hwnd, 0, x, y, width, height,
                                         _SWP_NOZORDER | _SWP_NOACTIVATE | _SWP_NOOWNERZORDER):
            raise NwnWindowsInputFailure('window_placement_failed', submitted=True)
        return {'transport': 'win32_exact_window_placement', 'uses_global_cursor': False, 'uses_global_mouse': False,
                'uses_global_keyboard': False, 'activates_window': False, 'changes_focus': False,
                'changes_window_placement': True, 'changes_window_size': changes_window_size, 'changes_z_order': False}


def target_monitor_info(placement, requested):
    matches, errors = [], []

    def visit(monitor, _dc, _rect, _data):
        try:
            info = _MONITORINFOEXW()
            info.cbSize = ctypes.sizeof(info)
            if not placement._user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
                raise NwnWindowsUnavailable('monitor_unavailable')
            if str(info.szDevice) == requested:
                matches.append({'primary': bool(info.dwFlags & 1), 'work_area': (
                    int(info.rcWork.left), int(info.rcWork.top), int(info.rcWork.right), int(info.rcWork.bottom))})
            return True
        except BaseException as exc:
            errors.append(exc)
            return False
    callback = placement._monitor_callback_type(visit)
    if not placement._user32.EnumDisplayMonitors(0, None, callback, 0) or errors:
        raise NwnWindowsInputFailure('monitor_enumeration_failed', submitted=False)
    if len(matches) != 1:
        raise NwnWindowsInputFailure('configured_monitor_unavailable', submitted=False)
    return matches[0]


def place_owned_window(p, snap, probe, inspect_identity, placement=None, monitor_info=None):
    target = p.get('target_monitor')
    allow_primary = p.get('allow_primary_placement', False)
    horizontal_alignment = p.get('horizontal_alignment', 'center')
    fit_to_work_area = p.get('fit_to_work_area', False)

    def reject(reason):
        raise NwnWindowsInputFailure(reason, submitted=False)
    if not isinstance(target, str) or not target: reject('only_configured_monitors_allowed')
    if type(allow_primary) is not bool: reject('own_child_primary_placement_policy_invalid')
    if horizontal_alignment not in ('left', 'center', 'right'): reject('horizontal_alignment_invalid')
    if type(fit_to_work_area) is not bool: reject('fit_to_work_area_invalid')
    if not snap.window.visible or not snap.window.enabled or snap.window.iconic or not snap.window.responding:
        reject('own_child_window_not_ready')
    placement = placement or WindowsNwnPlacement()
    info = (monitor_info or target_monitor_info)(placement, target)
    if info['primary'] and not allow_primary: reject('own_child_primary_placement_not_authorized')
    if inspect_identity(p, probe) != snap: reject('own_child_changed_before_placement')
    # place() enforces minimum client size, shrink-only fit and NOACTIVATE/NOZORDER.
    receipt = placement.place(snap, target, horizontal_alignment, fit_to_work_area)
    try:
        after = inspect_identity(dict(p, expected_monitor=target), probe)
        if after.window.hwnd != snap.window.hwnd or after.window.monitor_device != target or after.window.monitor_primary != info['primary']:
            raise ValueError('placement_after_identity_or_monitor_mismatch')
        resized = after.window.window_bounds[2:] != snap.window.window_bounds[2:]
        if receipt.get('changes_window_size') is not resized or (not fit_to_work_area and resized):
            raise ValueError('placement_after_size_mismatch')
        x, y, width, height = after.window.window_bounds
        left, top, right, bottom = info['work_area']
        if not (left <= x and top <= y and x + width <= right and y + height <= bottom):
            raise ValueError('placement_after_outside_work_area')
        if fit_to_work_area and (width > snap.window.window_bounds[2] or height > snap.window.window_bounds[3]
                                 or after.window.client_size[0] < 640 or after.window.client_size[1] < 480):
            raise ValueError('placement_after_fit_mismatch')
        final_info = (monitor_info or target_monitor_info)(placement, target)
        if final_info != info: raise ValueError('target_monitor_changed_during_placement')
    except Exception as exc:
        raise NwnWindowsInputFailure(str(exc), submitted=True) from exc
    return after, {**receipt, 'target_monitor': target, 'target_monitor_primary': info['primary'],
                   'target_work_area': info['work_area'], 'horizontal_alignment': horizontal_alignment,
                   'fit_to_work_area': fit_to_work_area, 'identity_rechecked_after': True}
