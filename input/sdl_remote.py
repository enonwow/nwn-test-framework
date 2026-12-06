"""Remote calls of the qualified client's own SDL_GetWindowID / SDL_PushEvent in the registered child.

No executable patch, injected library or executable allocation: one data-only buffer per event,
a thread started at the exported function, a hard deadline per action and no retry.
"""
import ctypes as C
import struct
import time

from sdl_events import EVENT_SIZE
from sdl_pe import WINDOW_EXPORT, pe_exports


class RemoteSdl:
    def __init__(self, snap, data):
        from ctypes import wintypes as W
        if C.sizeof(C.c_void_p) != 8:
            raise ValueError('virtual_sdl_host_requires_x64')
        self.W = W
        self.k = C.WinDLL('kernel32', use_last_error=True)
        self.h = None
        self.pending = []
        self.deadline = time.monotonic() + 2.5
        rw = [W.HANDLE, C.c_void_p, C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t)]
        ft = C.POINTER(W.FILETIME)
        signatures = {
            'OpenProcess': ([W.DWORD, W.BOOL, W.DWORD], W.HANDLE),
            'CloseHandle': ([W.HANDLE], W.BOOL),
            'K32EnumProcessModules': ([W.HANDLE, C.POINTER(W.HMODULE), W.DWORD, C.POINTER(W.DWORD)], W.BOOL),
            'ReadProcessMemory': (rw, W.BOOL),
            'WriteProcessMemory': (rw, W.BOOL),
            'VirtualAllocEx': ([W.HANDLE, C.c_void_p, C.c_size_t, W.DWORD, W.DWORD], C.c_void_p),
            'VirtualFreeEx': ([W.HANDLE, C.c_void_p, C.c_size_t, W.DWORD], W.BOOL),
            'CreateRemoteThread': ([W.HANDLE, C.c_void_p, C.c_size_t, C.c_void_p, C.c_void_p, W.DWORD, C.c_void_p], W.HANDLE),
            'WaitForSingleObject': ([W.HANDLE, W.DWORD], W.DWORD),
            'GetExitCodeThread': ([W.HANDLE, C.POINTER(W.DWORD)], W.BOOL),
            'GetProcessTimes': ([W.HANDLE, ft, ft, ft, ft], W.BOOL),
        }
        for name, (args, result) in signatures.items():
            f = getattr(self.k, name); f.argtypes = args; f.restype = result
        exports = pe_exports(data)
        self.h = self.k.OpenProcess(0x43a, False, snap.pid)  # query / create thread / VM operation / read / write
        if not self.h:
            raise OSError('virtual_sdl_open_process')
        try:
            times = [W.FILETIME() for _ in range(4)]
            if not self.k.GetProcessTimes(self.h, *(C.byref(t) for t in times)):
                raise OSError('virtual_sdl_process_times')
            ticks = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
            if (ticks - 116444736000000000) * 100 != snap.created_at_ns:
                raise ValueError('virtual_sdl_process_reused')
            modules = (W.HMODULE * 512)(); needed = W.DWORD()
            if not self.k.K32EnumProcessModules(self.h, modules, C.sizeof(modules), C.byref(needed)) or needed.value > C.sizeof(modules):
                raise OSError('virtual_sdl_module_query')
            base = modules[0]
            self.functions = {}
            for name, (rva, offset) in exports.items():
                if name == WINDOW_EXPORT:
                    self.window_pointer = struct.unpack('<Q', self.read(base + rva, 8))[0]
                else:
                    address = base + rva
                    if self.read(address, 16) != data[offset:offset + 16]:
                        raise ValueError('virtual_sdl_function_bytes_changed')
                    self.functions[name] = address
            if not self.window_pointer:
                raise ValueError('virtual_sdl_window_missing')
        except BaseException:
            self.close(); raise

    def read(self, address, size):
        buf = C.create_string_buffer(size); done = C.c_size_t()
        if not self.k.ReadProcessMemory(self.h, address, buf, size, C.byref(done)) or done.value != size:
            raise OSError('virtual_sdl_read_failed')
        return buf.raw

    def call(self, name, arg, buffer=None):
        remaining = int((self.deadline - time.monotonic()) * 1000)
        if remaining <= 0:
            raise TimeoutError('virtual_sdl_action_deadline_no_retry')
        if name not in self.functions:
            raise ValueError('virtual_sdl_function_not_allowlisted')
        allocation = None
        if buffer is not None:
            if name != 'SDL_PushEvent' or len(buffer) != EVENT_SIZE:
                raise ValueError('virtual_sdl_bad_event_buffer')
            allocation = self.k.VirtualAllocEx(self.h, None, EVENT_SIZE, 0x3000, 0x04)  # data only, never executable
            if not allocation:
                raise OSError('virtual_sdl_allocation_failed')
            done = C.c_size_t(); source = C.create_string_buffer(buffer)
            if not self.k.WriteProcessMemory(self.h, allocation, source, EVENT_SIZE, C.byref(done)) or done.value != EVENT_SIZE:
                self.k.VirtualFreeEx(self.h, allocation, 0, 0x8000)
                raise OSError('virtual_sdl_event_write_failed')
            arg = allocation
        thread = self.k.CreateRemoteThread(self.h, None, 0, self.functions[name], arg, 0, None)
        if not thread:
            if allocation: self.k.VirtualFreeEx(self.h, allocation, 0, 0x8000)
            raise OSError('virtual_sdl_thread_failed')
        settled = False
        try:
            if self.k.WaitForSingleObject(thread, min(500, remaining)) != 0:
                if allocation: self.pending.append(allocation)
                raise TimeoutError('virtual_sdl_call_pending_no_retry')
            settled = True; code = self.W.DWORD()
            if not self.k.GetExitCodeThread(thread, C.byref(code)):
                raise OSError('virtual_sdl_result_failed')
            return code.value
        finally:
            self.k.CloseHandle(thread)
            if settled and allocation: self.k.VirtualFreeEx(self.h, allocation, 0, 0x8000)

    def close(self):
        if self.h: self.k.CloseHandle(self.h); self.h = None
