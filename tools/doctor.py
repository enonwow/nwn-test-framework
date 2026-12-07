"""Check the machine and nwntf.json before a test run (read-only; starts no game).

Usage: python tools/doctor.py [--config <nwntf.json>]
Items: config, game exe, exe qualified for input injection, script compiler, Python, Pillow, psutil,
`python` on PATH with psutil and Pillow, Windows PowerShell 5.1, ffmpeg (film only), test monitor
(WARN: primary display, display scale not 100%, smaller than 1280x960).
With a "server" block: server.<key> lines (commands found, folders and files there, logs readable).
Output: one "DOCTOR PASS|FAIL|WARN <item>: <detail>" line per item, then
"DOCTOR PASS|FAIL pass=<n> warn=<n> fail=<n>". WARN does not fail the check.
Exit code: 0 = no FAIL, 1 = at least one FAIL, 2 = usage error.
"""
import importlib.util
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402


def monitors():
    """[(device name, is primary, width px, height px, scale %)] of the attached displays (Windows only)."""
    import ctypes
    from ctypes import wintypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)   # this process only: real pixels and the real scale
    except (OSError, AttributeError):
        pass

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
            dx, dy, r = wintypes.UINT(96), wintypes.UINT(96), info.rcMonitor
            try:
                ctypes.windll.shcore.GetDpiForMonitor(hmon, 0, ctypes.byref(dx), ctypes.byref(dy))   # 0 = effective DPI
            except (OSError, AttributeError):
                pass
            found.append((info.szDevice, bool(info.dwFlags & 1), r.right - r.left, r.bottom - r.top, round(dx.value * 100 / 96)))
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
    """[(verdict, detail)]: the monitor line, then WARN lines for its scale and size."""
    try:
        found = monitors()
    except (OSError, AttributeError) as exc:
        return [('FAIL', f'cannot list displays: {exc}')]
    names = ', '.join(m[0] for m in found) or 'none'
    match = [m for m in found if (name == 'primary' and m[1]) or m[0] == name]
    if not match:
        return [('FAIL', f"test_monitor '{name}' not found; displays: {names}")]
    _, primary, width, height, scale = match[0]
    out = [('WARN', f"test_monitor '{name}' is the primary display: the user's real mouse over the test window "
                    'also reaches the game; set a second display such as \\\\.\\DISPLAY2') if primary
           else ('PASS', f"test_monitor '{name}' found; displays: {names}")]
    if scale != 100:
        out.append(('WARN', f'display scale {scale}% (not 100%): untested; runner and injector are per-monitor DPI '
                            'aware, but no real run has confirmed positions, shots and clicks at this scale'))
    if width < 1280 or height < 960:
        out.append(('WARN', f'{width}x{height} px is smaller than the default client window 1280x960: pass -Width/-Height'))
    return out


def check_path_python():
    """The CLI runner calls `python` from PATH: it needs psutil and Pillow too."""
    exe = shutil.which('python')
    if not exe:
        return 'WARN', 'no python on PATH: runner/run.ps1 calls python for clicks and input (set NWNTF_PYTHON or fix PATH)'
    ok, line = answers([exe, '-c', 'import psutil, PIL; print("ok")'])
    return ('PASS', exe) if ok and line == 'ok' else ('WARN', f'{exe} lacks psutil or Pillow: {line}')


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
        home = Path(cfg['nwn_home'])
        out.append(('PASS', 'nwn_home', str(home)) if home.is_dir() else
                   ('FAIL', 'nwn_home', f'not a folder: {home} (config key nwn_home)'))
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
    verdict, detail = check_path_python()
    out.append((verdict, 'path_python', detail))
    ps = Path(os.environ.get('SystemRoot', 'C:/Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    if ps.is_file():
        ok, line = answers([str(ps), '-NoProfile', '-NonInteractive', '-Command', '$PSVersionTable.PSVersion.ToString()'])
        out.append(('PASS' if ok and line.startswith('5.1') else 'FAIL', 'powershell', f'version {line} (want 5.1)'))
    else:
        out.append(('FAIL', 'powershell', f'not found: {ps}'))
    ff = shutil.which('ffmpeg')
    out.append(('PASS', 'ffmpeg', ff) if ff else ('WARN', 'ffmpeg', 'not on PATH (needed only for film)'))
    if cfg:
        out += [(verdict, 'test_monitor', detail) for verdict, detail in check_monitor(cfg['test_monitor'])]
    if cfg and 'server' in cfg:
        out += check_server(cfg['server'])
    return out


CMD_BUILTINS = {'copy', 'move', 'del', 'erase', 'ren', 'rename', 'mkdir', 'md', 'rmdir', 'rd', 'echo', 'type', 'call',
                'cd', 'pushd', 'popd', 'if', 'for', 'set', 'exit'}


def check_server(srv):
    """[(verdict, item, detail)] for the "server" block: commands resolvable, folders and files there, logs readable.
    Runs none of the commands (doctor is read only)."""
    out = []
    for key in ('host_command', 'status', 'start', 'stop', 'deploy'):
        if key in srv:
            words = shlex.split(srv[key], posix=False)
            first = words[0].strip('"') if words else ''
            if first.lower() in CMD_BUILTINS:   # runs inside cmd.exe /c, no file to find
                out.append(('PASS', f'server.{key}', f'{first} is a cmd.exe built-in'))
                continue
            ok = bool(first) and (Path(first).is_file() or shutil.which(first))
            out.append(('PASS' if ok else 'FAIL', f'server.{key}', f'{first} {"found" if ok else "not found"}'))
    if 'start' in srv and 'status' not in srv:
        out.append(('WARN', 'server.status', 'start without status: the runner cannot see a running server and '
                                             'starts one on every run'))
    for key in ('module_dir', 'database_dir'):
        if key in srv:
            ok = Path(srv[key]).is_dir()
            out.append(('PASS' if ok else 'FAIL', f'server.{key}', f'{srv[key]}{"" if ok else " is not a folder"}'))
    for key in ('character', 'cdkey'):
        if key in srv:
            ok = Path(srv[key]).is_file()
            out.append(('PASS' if ok else 'FAIL', f'server.{key}', f'{srv[key]}{"" if ok else " not found"}'))
    for log in srv['logs']:
        try:
            with open(log, 'rb') as f:
                f.read(1)
            out.append(('PASS', 'server.logs', f'{log} readable'))
        except OSError as exc:   # a log the server makes at its first start
            out.append(('WARN', 'server.logs', f'{log} not readable now ({exc.__class__.__name__}); fine before the first start'))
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
