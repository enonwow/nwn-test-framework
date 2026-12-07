"""MCP server (stdio): the framework's command line tools as MCP tools. No logic of its own.

It works on a clone of the repository (the folder with nwntf.json): its own folder, or the folder named by the
environment variable NWNTF_HOME when it is started from somewhere else (the Claude Code plugin does that).
Without the plugin: claude mcp add nwntf -- python <clone>/mcp_server/nwntf_mcp.py
Needs the "mcp" Python package (1.x or 2.x). Tools: doctor, build_test_module, run_start, run_status,
run_frames, run_frame, capabilities. A run is started in the background and polled with run_status,
because a game run takes minutes. Run names are folder names under runs_dir of the configuration.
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

# the clone that holds nwntf.json, profiles and runs; a server started from a plugin folder is pointed at it
ROOT = Path(os.environ.get('NWNTF_HOME') or Path(__file__).resolve().parents[1]).resolve()

try:
    from mcp.server.mcpserver import Image, MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:   # mcp 1.x
    from mcp.server.fastmcp import FastMCP as MCPServer, Image
    from mcp.server.fastmcp.exceptions import ToolError

NAME = re.compile(r'[\w.-]+')
EXIT_LINE = 'RUNNER EXIT '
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


def _frames(name):
    return sorted(f.name for f in (_runs() / _name(name)).glob('*.png'))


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
              profile: str = 'mcp', server: bool = False, extra_args: list[str] = []) -> str:
    """Start one game run in the background and return at once; poll run_status(name) until it is finished.
    name: run name (its folder under runs_dir is emptied first; not 'mods' or 'qualify').
    mod: absolute path of the test .mod from build_test_module.
    clicks: '' (bot steps by script only), 'dry' or 'sdl' (real input into the client's own event queue).
    server: True = join the server of nwntf.json's "server" block (NWNX, database, persistent world) instead of
    loading the module single player; the runner starts it when it is down (mod deployed first) and stops only that.
    extra_args: further runner/run.ps1 parameters, e.g. ['-Hak', 'a.hak', '-Width', '1920']."""
    runs = _runs()
    log = runs / f'{_run_name(name)}.runner.log'
    _abs(mod, 'mod')
    if log.is_file() and EXIT_LINE not in log.read_text(encoding='utf-8', errors='replace'):
        return f'RUN BUSY {name}: still running (see run_status)'
    cmd = ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ROOT / 'runner' / 'run.ps1'),
           '-Profile', _name(profile, 'profile'), '-Module', Path(mod).stem, '-Mod', mod, '-Out', str(runs / name),
           '-Scale', scale, '-Timeout', str(timeout), *(['-Clicks', clicks] if clicks else []),
           *(['-Server'] if server else []), *extra_args]
    runs.mkdir(parents=True, exist_ok=True)
    out = open(log, 'w', encoding='utf-8')
    proc = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=ROOT,
                            env=dict(os.environ, NWNTF_PYTHON=sys.executable))   # the runner's Python helpers use it

    def finish():   # shortcut: a server killed mid-run leaves the log without its exit line; start a new run name then
        code = proc.wait()
        out.write(f'\n{EXIT_LINE}{code}\n')
        out.close()
    threading.Thread(target=finish, daemon=True).start()
    return f'RUN STARTED {name} (poll run_status; the runner stops by itself after {timeout} s)'


@server.tool()
def run_status(name: str, prefix: str = 'STLOG') -> str:
    """State of a run. While it runs: the last runner lines. When finished: the runner output and exit code,
    the bot result (PASS/FAIL lines of the bot's log prefix), engine, script and server errors of every log, the frame
    list and one line VERDICT PASS|FAIL. PASS needs all three: runner exit 0, RESULT PASS, no LOGERR FAIL."""
    runs = _runs()
    log = runs / f'{_name(name)}.runner.log'
    if not log.is_file():
        return f'RUN UNKNOWN {name}: no such run (run_start first)'
    lines = log.read_text(encoding='utf-8', errors='replace').splitlines()
    done = [ln for ln in lines if ln.startswith(EXIT_LINE)]
    if not done:
        return 'RUN RUNNING\n' + '\n'.join(lines[-6:])
    out = runs / name
    bot_log = out / 'nwserverLog1.txt'   # server mode: the bot writes into the server log (runner/run.ps1 -Server)
    if not bot_log.is_file():
        bot_log = out / 'nwclientLog1.txt'
    result = _cli(ROOT / 'tools' / 'result_from_log.py', bot_log, '--prefix', prefix)
    errors = [_cli(ROOT / 'tools' / 'log_errors.py', f, '--prefix', prefix) for f in sorted(out.glob('nw*Log*.txt'))]
    ok = done[-1] == EXIT_LINE + '0' and 'RESULT PASS' in result and errors and all(e.endswith('exit 0') for e in errors)
    return '\n'.join(['RUN FINISHED', *lines[-25:], result, *errors, 'frames: ' + ', '.join(_frames(name)),
                      f"VERDICT {'PASS' if ok else 'FAIL'}"])


@server.tool()
def run_frames(name: str) -> list[str]:
    """File names of the frames of a run (sig_<N>.png shots, click_<id>_<name>.png, burst_<k>.png)."""
    return _frames(name)


@server.tool()
def run_frame(name: str, frame: str) -> Image:
    """One frame of a run as a picture. A verdict on how a window looks needs every frame opened."""
    path = _runs() / _name(name) / _name(frame, 'frame')
    if path.suffix != '.png' or not path.is_file():
        raise ToolError(f'no such frame: {frame} (see run_frames)')
    from PIL import Image as Picture
    data = io.BytesIO()
    Picture.open(path).convert('RGB').save(data, 'JPEG', quality=85)   # a PNG of a game frame is ~10x larger
    return Image(data=data.getvalue(), format='jpeg')


@server.tool()
def capabilities() -> str:
    """What real input (mouse, keys) is proven to work, per kind of element, and for which game build."""
    return (ROOT / 'skills' / 'nwn-test' / 'references' / 'capabilities.md').read_text(encoding='utf-8')


if __name__ == '__main__':
    server.run()
