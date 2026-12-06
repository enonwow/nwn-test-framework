"""Check the machine and nwntf.json before a test run (read-only; starts no game).

Usage: python tools/doctor.py [--config <nwntf.json>]
Items: config, game exe, exe qualified for input injection, script compiler, Python, Pillow, psutil,
Windows PowerShell 5.1, ffmpeg (film only), test monitor.
Output: one "DOCTOR PASS|FAIL|WARN <item>: <detail>" line per item, then
"DOCTOR PASS|FAIL pass=<n> warn=<n> fail=<n>". WARN does not fail the check.
Exit code: 0 = no FAIL, 1 = at least one FAIL, 2 = usage error.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402


def monitors():
    """[(device name, is primary)] of the attached displays (Windows only)."""
    import ctypes
    from ctypes import wintypes

    class RECT(ctypes.Structure):
        _fields_ = [('left', wintypes.LONG), ('top', wintypes.LONG), ('right', wintypes.LONG), ('bottom', wintypes.LONG)]

    class MONITORINFOEXW(ctypes.Structure):
        _fields_ = [('cbSize', wintypes.DWORD), ('rcMonitor', RECT), ('rcWork', RECT),
                    ('dwFlags', wintypes.DWORD), ('szDevice', wintypes.WCHAR * 32)]

    user32 = ctypes.WinDLL('user32', use_last_error=True)
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(RECT), wintypes.LPARAM)
    user32.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.POINTER(RECT), proc, wintypes.LPARAM]
    user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFOEXW)]
    found = []

    def each(hmon, _hdc, _rect, _data):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            found.append((info.szDevice, bool(info.dwFlags & 1)))
        return True

    user32.EnumDisplayMonitors(None, None, proc(each), 0)
    return found


def answers(cmd, timeout=30):
    """(ok, first output line) of a command that should print something and end."""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, errors='replace', timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    text = (proc.stdout + proc.stderr).strip()
    return bool(text), (text.splitlines() or ['no output'])[0][:100]


def check_monitor(name):
    try:
        found = monitors()
    except (OSError, AttributeError) as exc:
        return 'FAIL', f'cannot list displays: {exc}'
    names = ', '.join(n for n, _ in found) or 'none'
    match = [p for n, p in found if (name == 'primary' and p) or n == name]
    if not match:
        return 'FAIL', f"test_monitor '{name}' not found; displays: {names}"
    if match[0]:
        return 'WARN', (f"test_monitor '{name}' is the primary display: the user's real mouse over the test window "
                        'also reaches the game; set a second display such as \\\\.\\DISPLAY2')
    return 'PASS', f"test_monitor '{name}' found; displays: {names}"


def items(config_path=None):
    """[(verdict, item, detail)]."""
    out = []
    try:
        cfg = config.load(config_path)
        out.append(('PASS', 'config', str(Path(config_path) if config_path else config.default_path())))
    except config.ConfigError as exc:
        cfg = None
        out.append(('FAIL', 'config', str(exc).replace(f'; {config.HINT}', '').replace(f' ({config.HINT})', '')))
    if cfg:
        exe = config.game_exe(cfg)
        if exe.is_file():
            out.append(('PASS', 'game_exe', str(exe)))
            sha = config.exe_sha256(exe)
            if sha in cfg['qualified_exe_sha256']:
                out.append(('PASS', 'exe_qualified', sha))
            else:
                out.append(('WARN', 'exe_qualified', f'{sha} not in qualified_exe_sha256: input injection disabled '
                                                     'until python tools/qualify.py'))
        else:
            out.append(('FAIL', 'game_exe', f'not found: {exe} (config key nwn_root)'))
        comp = cfg['script_compiler']
        if not (Path(comp).is_file() or shutil.which(comp)):
            out.append(('FAIL', 'script_compiler', f'not found: {comp}'))
        else:
            ok, line = answers([comp, '--help'])
            out.append(('PASS' if ok else 'FAIL', 'script_compiler', f'{comp}: {line}'))
    v = sys.version_info
    out.append(('PASS' if v >= (3, 8) else 'FAIL', 'python', f'{v.major}.{v.minor}.{v.micro} (want 3.8 or newer)'))
    for mod, use in (('PIL', 'Pillow: click_marks and shot tools'), ('psutil', 'psutil: process checks')):
        out.append(('PASS' if importlib.util.find_spec(mod) else 'WARN', mod, use))
    ps = Path(os.environ.get('SystemRoot', 'C:/Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    if ps.is_file():
        ok, line = answers([str(ps), '-NoProfile', '-NonInteractive', '-Command', '$PSVersionTable.PSVersion.ToString()'])
        out.append(('PASS' if ok and line.startswith('5.1') else 'FAIL', 'powershell', f'version {line} (want 5.1)'))
    else:
        out.append(('FAIL', 'powershell', f'not found: {ps}'))
    ff = shutil.which('ffmpeg')
    out.append(('PASS', 'ffmpeg', ff) if ff else ('WARN', 'ffmpeg', 'not on PATH (needed only for film)'))
    if cfg:
        verdict, detail = check_monitor(cfg['test_monitor'])
        out.append((verdict, 'test_monitor', detail))
    return out


def main(argv):
    args = argv[1:]
    if '--help' in args or '-h' in args:
        print(__doc__.strip())
        return 0
    try:
        path = config.config_arg(args)
    except config.ConfigError as exc:
        print(f'DOCTOR FAIL usage: {exc}')
        return 2
    if args:
        print('DOCTOR FAIL usage: unknown arguments (see --help)')
        return 2
    found = items(path)
    for verdict, item, detail in found:
        print(f'DOCTOR {verdict} {item}: {detail}')
    n = {k: sum(1 for v, _, _ in found if v == k) for k in ('PASS', 'WARN', 'FAIL')}
    print(f'DOCTOR {"FAIL" if n["FAIL"] else "PASS"} pass={n["PASS"]} warn={n["WARN"]} fail={n["FAIL"]}')
    return 1 if n['FAIL'] else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
