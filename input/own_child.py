"""Act on exactly the game client the runner started: read its state, place its window or queue SDL input.

Usage: python own_child.py < request.json     (one JSON request on stdin, at most 64 KiB)
       python own_child.py --guard-env        (read-only inspect request from NWNTF_OWN_GUARD_JSON)
       python own_child.py --help
Request: {"mode": "inspect" | "virtual_sdl" | "place", "record": {pid, parentPid, executable, args,
  startedUnixMs, userDir}, optional expected_user_dir / expected_created_at_ns / expected_hwnd /
  expected_monitor; virtual_sdl: request_id, expected_client_size, action (move click drag wheel
  text key), x, y, to_x/to_y/steps, wheel_x/wheel_y, text, key; place: target_monitor,
  allow_primary_placement, horizontal_alignment, fit_to_work_area}.
virtual_sdl also needs NWNTF_INPUT_POLICY_FILE (see sdl_admission.py).
Output: one JSON line {"ok": true, "result": ...} or {"ok": false, "error", "submitted", "receipt"};
exit code 0 / 1. The user's cursor, keyboard and window focus are never used.
"""
import dataclasses
import json
import os
import sys

sys.dont_write_bytecode = True
import psutil  # noqa: E402

from nwn_windows import WindowsNwnProbe, cursor_position, foreground_window  # noqa: E402

GUARD_ENV = 'NWNTF_OWN_GUARD_JSON'
PROCESS_NAMES = ['nwmain.exe']


def inspect_identity(p, probe):
    record = p['record']; pid = int(record['pid'])
    created = probe._creation_time_ns(pid)
    snap = probe.inspect(pid, created, PROCESS_NAMES)
    process = psutil.Process(pid)
    if process.ppid() != record['parentPid'] or not os.path.samefile(snap.executable_path, record['executable']):
        raise ValueError('own_child_parent_or_executable_mismatch')
    if process.cmdline()[1:] != record['args']: raise ValueError('own_child_arguments_or_profile_mismatch')
    delta = record['startedUnixMs'] * 1000000 - created
    if not 0 <= delta <= 30000000000: raise ValueError('own_child_creation_vs_launch_mismatch')
    if p.get('expected_user_dir') and not os.path.samefile(record['userDir'], p['expected_user_dir']):
        raise ValueError('own_child_expected_profile_mismatch')
    for key, actual in [('expected_created_at_ns', str(created)), ('expected_hwnd', snap.window.hwnd),
                        ('expected_monitor', snap.window.monitor_device)]:
        if key in p and p[key] != actual: raise ValueError(key + '_mismatch')
    return snap


virtual_attempted = False


def main(p):
    global virtual_attempted
    record = p['record']; probe = WindowsNwnProbe(); snap = inspect_identity(p, probe)

    def dump(s):
        value = dataclasses.asdict(s)
        value.update(executable_path=str(s.executable_path), created_at_ns=str(s.created_at_ns),
                     started_at_utc=probe.started_at_utc(s.created_at_ns), parent_pid=record['parentPid'], user_dir=record['userDir'])
        return value
    before = dump(snap)
    if p['mode'] == 'inspect': return {'before': before, 'readOnly': True}
    if p['mode'] == 'virtual_sdl':
        from own_virtual_sdl import dispatch_virtual, virtual_guard
        focus_before, cursor_before = foreground_window(), cursor_position()
        with virtual_guard(p, snap):
            virtual_attempted = True
            receipt = dispatch_virtual(p, snap, lambda: inspect_identity(p, probe))
        after = inspect_identity(p, probe)
        return {'before': before, 'after': dump(after), 'input': receipt, 'actionSubmitted': True,
                'semanticResultVerified': False, 'focusBefore': focus_before, 'focusAfter': foreground_window(),
                'cursorBefore': cursor_before, 'cursorAfter': cursor_position(), 'scope': 'exact registered child only'}
    if p['mode'] != 'place': raise ValueError('unknown_native_mode')
    from own_placement import place_owned_window
    after, receipt = place_owned_window(p, snap, probe, inspect_identity)
    return {'before': before, 'after': dump(after), 'placement': receipt}


def run(argv, read_stdin):
    """(output object, exit code) for one request; never raises."""
    global virtual_attempted
    virtual_attempted = False
    p = None
    try:
        if argv == ['--guard-env']:
            raw = os.environ[GUARD_ENV]
            if len(raw) > 65536: raise ValueError('own_guard_payload_too_large')
            p = json.loads(raw)
            if p['mode'] != 'inspect': raise ValueError('force_guard_must_be_read_only')
        elif not argv: p = json.loads(read_stdin())
        else: raise ValueError('unknown_helper_argument')
        return {'ok': True, 'result': main(p)}, 0
    except Exception as e:
        default = False if isinstance(p, dict) and p.get('mode') == 'virtual_sdl' and not virtual_attempted else None
        return {'ok': False, 'error': str(e), 'submitted': getattr(e, 'submitted', default),
                'receipt': getattr(e, 'receipt', None)}, 1


if __name__ == '__main__':
    if sys.argv[1:] in (['--help'], ['-h']):
        print(__doc__.strip()); sys.exit(0)
    out, code = run(sys.argv[1:], lambda: sys.stdin.buffer.read(65537))
    print(json.dumps(out)); sys.exit(code)
