"""MCP server (stdio): the framework's command line tools as MCP tools. No logic of its own.

It works on a clone of the repository (the folder with nwntf.json): its own folder, or the folder named by the
environment variable NWNTF_HOME when it is started from somewhere else (the Claude Code plugin does that).
Without the plugin: claude mcp add nwntf -- python <clone>/mcp_server/nwntf_mcp.py
Needs the "mcp" Python package (1.x or 2.x). Tools: doctor, build_test_module, run_start, run_status,
run_frames, run_frame, capabilities. A run is started in the background and polled with run_status,
because a game run takes minutes. Run names are folder names under runs_dir of the configuration. Run state is
in files (a restart of this server keeps it): the runner's <run>/runner.log and result.txt, <run>.mcp.json / .mcp.log.
"""
import io
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Literal

import psutil

# the clone that holds nwntf.json, profiles and runs; a server started from a plugin folder is pointed at it
ROOT = Path(os.environ.get('NWNTF_HOME') or Path(__file__).resolve().parents[1]).resolve()
if __name__ == '__main__' and (sys.version_info < (3, 10) or sys.maxsize <= 2 ** 32):   # before list[str] annotations
    sys.exit('nwntf MCP server: needs 64-bit Python 3.10 or newer, this is %d.%d (%s)' % (*sys.version_info[:2], sys.executable))
try:
    try:
        from mcp.server.mcpserver import Image, MCPServer
        from mcp.server.mcpserver.exceptions import ToolError
    except ImportError:   # mcp 1.x
        from mcp.server.fastmcp import FastMCP as MCPServer, Image
        from mcp.server.fastmcp.exceptions import ToolError
except ImportError:
    if __name__ == '__main__':
        sys.exit(f'nwntf MCP server: the "mcp" package is missing for {sys.executable}: pip install -r requirements.txt')
    raise

NAME = re.compile(r'[\w.-]+')
EXIT = re.compile(r'RUNNER EXIT (-?\d+)')   # the runner's own last line of <run folder>/runner.log
KILL_MARGIN_S = 300   # past -Timeout: client close and log copies; server mode adds 3600 (largest ready_timeout)
# runner/run.ps1 switches extra_args may carry: value kind (None = flag). Not: -Out -Profile -Mod -Module -ShotPattern
# and the tool's own arguments. Relative paths are resolved against the clone (ROOT).
EXTRA = {'-hak': 'paths', '-sdlplan': 'paths', '-baseline': 'paths', '-linkhak': 'names', '-tlk': 'names', '-language': 'names',
         '-width': 'int', '-height': 'int', '-x': 'int', '-y': 'int', '-frames': 'int', '-record': 'int',
         '-every': 'int', '-diag': None}
_JOBS = {}   # run name -> job handle; closing it (this server ends) ends that runner and its client
RESERVED = ('mods', 'qualify')   # runs_dir subfolders of build_test_module and tools/qualify.py
server = MCPServer('nwn-test-framework')


def _name(value, what='name'):
    if not NAME.fullmatch(value or '') or set(value) == {'.'}:
        raise ToolError(f'{what} must be a plain folder or file name (letters, digits, _ . -): {value!r}')
    return value


def _run_name(value):
    if _name(value, 'run name').lower() in RESERVED:
        raise ToolError(f'run name {value!r} is reserved: runs_dir\\{value} holds built modules or qualify runs')
    return value


def _abs(value, what):
    """The server's cwd is the clone, not the caller's folder: a relative path would point elsewhere."""
    if not Path(value or '').is_absolute():
        raise ToolError(f'{what} must be an absolute path (the server runs in {ROOT}): {value!r}')
    return value


def _home():
    if not (ROOT / 'nwntf.json').is_file():
        raise ToolError(f'no nwntf.json in {ROOT}: clone the framework repository, copy nwntf.example.json to nwntf.json '
                        'there and set the environment variable NWNTF_HOME to that folder (then restart the client)')
    return ROOT


def _runs():
    _home()
    p = subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / 'config.py')], capture_output=True, text=True,
                       errors='replace', cwd=ROOT, stdin=subprocess.DEVNULL)
    if p.returncode:
        raise ToolError((p.stdout + p.stderr).strip() or 'configuration not readable (run doctor)')
    return Path(json.loads(p.stdout)['runs_dir'])


def _cli(*args):
    """One framework tool; returns its output and exit code as text."""
    _home()
    cmd = [sys.executable, '-B', *map(str, args)]
    p = subprocess.run(cmd, capture_output=True, text=True, errors='replace', cwd=ROOT, stdin=subprocess.DEVNULL)
    return f'{(p.stdout + p.stderr).strip()}\nexit {p.returncode}'


def _inside(path, base):
    """path, refused unless it resolves to a place under base (names are checked already; this is the last guard)."""
    if Path(base).resolve() not in Path(path).resolve().parents:
        raise ToolError(f'refused: {path} is not under {base}')
    return path


def _frames(name):
    runs = _runs()
    return sorted(f.name for f in _inside(runs / _name(name), runs).glob('*.png'))


def _extra(args):
    """extra_args checked against EXTRA; relative paths made absolute against the clone."""
    out, i = [], 0
    while i < len(args):
        key, kind = args[i], EXTRA.get(str(args[i]).lower(), False)
        if kind is False:
            raise ToolError(f'extra_args: {key!r} is not allowed; allowed: {", ".join(EXTRA)} (name, mod, profile, '
                            'scale, timeout, clicks and server are arguments of run_start)')
        out.append(key); i += 1
        if kind is None:
            continue
        value = args[i] if i < len(args) else ''
        ok = {'int': r'-?\d{1,6}', 'names': r'[\w.-]+(,[\w.-]+)*'}.get(kind, r'[^,]+(,[^,]+)*')
        if not re.fullmatch(ok, value):
            raise ToolError(f'extra_args: {key} needs a value ({kind}), got {value!r}')
        if kind == 'paths':
            value = ','.join(str((ROOT / v).resolve()) for v in value.split(','))
        out.append(value); i += 1
    return out


def _job(proc):
    """Puts the runner into a kill-on-close job: it and the client it starts end with this server or on _end.
    shortcut: assigned right after start; the runner needs seconds before it starts anything, so nothing escapes."""
    if os.name != 'nt':
        return None
    import ctypes
    from ctypes import wintypes as W
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateJobObjectW.restype, k.CreateJobObjectW.argtypes = W.HANDLE, [ctypes.c_void_p, W.LPCWSTR]
    k.SetInformationJobObject.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD]
    k.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]   # by handle: the pid of a new process cannot be stale
    job = k.CreateJobObjectW(None, None)
    limits = ctypes.create_string_buffer(144)   # JOBOBJECT_EXTENDED_LIMIT_INFORMATION (x64)
    limits[16:20] = (0x2000).to_bytes(4, 'little')   # LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not (job and k.SetInformationJobObject(job, 9, limits, 144) and k.AssignProcessToJobObject(job, int(proc._handle))):
        proc.kill()
        raise ToolError(f'could not put the runner into a job (error {ctypes.get_last_error()}); it was stopped')
    return job


def _watch(proc, job, limit, console):
    """Waits for the runner; ends it and its job when it outlives limit seconds (its -Timeout + KILL_MARGIN_S).
    By handles, not pids: no other process can be hit."""
    try:
        code = proc.wait(limit)
    except subprocess.TimeoutExpired:
        print(f'\nMCP: runner still alive after {limit} s; ended with its job (no RUNNER EXIT line)', file=console, flush=True)
        if job:
            import ctypes
            ctypes.windll.kernel32.TerminateJobObject(ctypes.c_void_p(job), 1)
        proc.kill()
        code = proc.wait()
    console.write(f'\nMCP: runner process ended, exit {code}\n')
    console.close()


def _state(runs, name):
    """(state, runner exit code or None, runner.log lines); state FINISHED, RUNNING, DEAD or UNKNOWN."""
    log, record = runs / name / 'runner.log', runs / f'{name}.mcp.json'
    lines = _tail(log, 10 ** 6)
    if exit_line := EXIT.fullmatch(next((ln.strip() for ln in reversed(lines) if ln.strip()), '')):
        return 'FINISHED', int(exit_line[1]), lines
    if not record.is_file():
        return ('DEAD' if lines else 'UNKNOWN'), None, lines
    try:   # the recorded runner still runs: same pid AND same start time (a pid can be reused)
        rec = json.loads(record.read_text(encoding='utf-8'))
        alive = abs(psutil.Process(rec['pid']).create_time() - rec['created']) < 0.01
    except (psutil.Error, KeyError, TypeError, ValueError):
        alive = False
    return ('RUNNING' if alive else 'DEAD'), None, lines


def _tail(path, n):
    return path.read_text(encoding='utf-8-sig', errors='replace').splitlines()[-n:] if path.is_file() else []


@server.tool()
def doctor() -> str:
    """Check the setup (configuration, game, script compiler, monitor). Run this first; fix every FAIL line."""
    return _cli(ROOT / 'tools' / 'doctor.py')


@server.tool()
def build_test_module(module: str, bots: list[str], entry: str, name: str) -> str:
    """Build a test copy of a module with bot scripts hooked on client enter. module: absolute path of the source .mod
    (never modified). bots: absolute paths of the bot .nss files. entry: resref of the bot script that starts the test.
    name: file name of the copy; it is written to <runs_dir>/mods/<name>.mod (the path is in the MAKE PASS line)."""
    cmd = [ROOT / 'tools' / 'make_test_mod.py', '--module', _abs(module, 'module'), '--entry', entry,
           '--out', _runs() / 'mods' / f'{_name(name)}.mod']
    for bot in bots:
        cmd += ['--bot', _abs(bot, 'bot')]
    return _cli(*cmd)


@server.tool()
def run_start(name: str, mod: str, clicks: Literal['', 'dry', 'sdl'] = '', scale: str = '1.0', timeout: int = 300,
              profile: str = '', server: bool = False, extra_args: list[str] = []) -> str:
    """Start one game run in the background and return at once; poll run_status(name) until it is finished.
    name: run name (its folder under runs_dir is emptied first; not 'mods' or 'qualify').
    mod: absolute path of the test .mod from build_test_module.
    clicks: '' (bot steps by script only), 'dry' or 'sdl' (real input into the client's own event queue).
    profile: runner profile under profiles_dir; default = the run name (parallel runs need different profiles).
    server: True = join the server of nwntf.json's "server" block (NWNX, database, persistent world) instead of
    loading the module single player; the runner starts it when it is down (mod deployed first) and stops only that.
    extra_args: further runner/run.ps1 switches, only -Hak -SdlPlan -Baseline -LinkHak -Tlk -Language -Width -Height -X -Y
    -Frames -Record -Every -Diag, e.g. ['-Hak', 'a.hak', '-Width', '1920']; relative paths are taken
    from the clone folder. Runner and client are ended when this server stops, at timeout + 300 s (server: + 3600 s)."""
    runs = _runs()
    out = _inside(runs / _run_name(name), runs)
    if not Path(_abs(mod, 'mod')).is_file():
        raise ToolError(f'mod not found: {mod} (build_test_module writes it)')
    profile = _name(profile or name, 'profile')
    args = _extra(extra_args)
    if _state(runs, name)[0] == 'RUNNING':
        return f'RUN BUSY {name}: still running (see run_status)'
    if out.is_dir() and any(out.iterdir()) and not (out / '.nwntf-run').is_file():   # the runner's rule (Clear-RunFolder)
        raise ToolError(f'{out} is not empty and has no .nwntf-run marker: nothing deleted (use another run name)')
    for old in (out / 'runner.log', out / 'result.txt', runs / f'{name}.mcp.json'):   # an old exit line is not this run's
        old.unlink(missing_ok=True)
    cmd = ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ROOT / 'runner' / 'run.ps1'),
           '-Profile', profile, '-Module', Path(mod).stem, '-Mod', mod, '-Out', str(out),
           '-Scale', scale, *(['-Timeout', str(timeout)] if timeout != 300 else []),   # given = also the first-code wait
           *(['-Clicks', clicks] if clicks else []), *(['-Server'] if server else []), *args]
    runs.mkdir(parents=True, exist_ok=True)
    console = open(runs / f'{name}.mcp.log', 'w', encoding='utf-8')
    proc = subprocess.Popen(cmd, stdout=console, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=ROOT,
                            env=dict(os.environ, NWNTF_PYTHON=sys.executable))   # the runner's Python helpers use it
    try:
        _JOBS[name], record = _job(proc), {'pid': proc.pid, 'created': psutil.Process(proc.pid).create_time()}
    except BaseException:
        console.close(); raise
    (runs / f'{name}.mcp.json').write_text(json.dumps(record), encoding='utf-8')
    threading.Thread(target=_watch, args=(proc, _JOBS[name], timeout + KILL_MARGIN_S + 3600 * server, console), daemon=True).start()
    return f'RUN STARTED {name} profile {profile} (poll run_status; the runner stops by itself after {timeout} s)'


@server.tool()
def run_status(name: str) -> str:
    """State of a run, from files. RUN UNKNOWN; RUN RUNNING: the last runner lines; RUN DEAD: the runner is gone
    without its exit line (the lines say why; start the run again); RUN FINISHED: runner lines, result.txt, frames and
    VERDICT PASS|FAIL: PASS = last runner.log line RUNNER EXIT 0 and result.txt line 1 RESULT PASS (nothing recomputed)."""
    runs = _runs()
    out = _inside(runs / _name(name), runs)
    state, code, lines = _state(runs, name)
    console = runs / f'{name}.mcp.log'
    if state == 'UNKNOWN':
        return f'RUN UNKNOWN {name}: no such run (run_start first)'
    if state == 'RUNNING':
        return '\n'.join(['RUN RUNNING', *(lines[-6:] or _tail(console, 6))])
    if state == 'DEAD':
        return '\n'.join([f'RUN DEAD {name}: the runner process is gone and {out / "runner.log"} has no RUNNER EXIT line '
                          '(the runner failed before it wrote one, was killed, or the MCP server that started it stopped '
                          'and its job ended the runner). Read the lines below and ' + str(console) + ', fix the cause, '
                          'then run_start the same name again.', *lines[-10:], *_tail(console, 10)])
    result = _tail(out / 'result.txt', 10 ** 6)
    ok = code == 0 and bool(result) and result[0].startswith('RESULT PASS')
    return '\n'.join(['RUN FINISHED', *lines[-25:], 'result.txt:', *(result[:60] or ['(missing)']),
                      'frames: ' + ', '.join(_frames(name)), f"VERDICT {'PASS' if ok else 'FAIL'}"])


@server.tool()
def run_frames(name: str) -> list[str]:
    """File names of every .png of a run: sig_<N>, click_<id>_<name>(_before), burst_<k>, step, join_ and periodic_ frames."""
    return _frames(name)


@server.tool()
def run_frame(name: str, frame: str, png: bool = False, crop: list[int] = []) -> Image:
    """One frame of a run as a picture. A verdict on how a window looks needs every frame opened.
    Default: JPEG of the whole frame. png=True: lossless (small text). crop=[x, y, width, height] in frame pixels."""
    runs = _runs()
    path = _inside(runs / _name(name) / _name(frame, 'frame'), runs)
    if path.suffix != '.png' or not path.is_file():
        raise ToolError(f'no such frame: {frame} (see run_frames)')
    from PIL import Image as Picture
    picture = Picture.open(path).convert('RGB')
    if crop:
        if len(crop) != 4 or min(crop) < 0 or crop[2] < 1 or crop[3] < 1:
            raise ToolError(f'crop is [x, y, width, height] in pixels of the {picture.width}x{picture.height} frame: {crop}')
        picture = picture.crop((crop[0], crop[1], crop[0] + crop[2], crop[1] + crop[3]))
    data = io.BytesIO()
    picture.save(data, 'PNG') if png else picture.save(data, 'JPEG', quality=85)   # a PNG of a game frame is ~10x larger
    return Image(data=data.getvalue(), format='png' if png else 'jpeg')


@server.tool()
def capabilities() -> str:
    """What real input (mouse, keys) is proven to work, per kind of element, and for which game build."""
    return (ROOT / 'skills' / 'nwn-test' / 'references' / 'capabilities.md').read_text(encoding='utf-8')


if __name__ == '__main__':
    server.run()
