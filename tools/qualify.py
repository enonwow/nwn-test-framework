"""Qualify the installed game build for input injection (-Clicks sdl).

Usage: python tools/qualify.py --module <stock.mod> [--profile <name>]
  --module   a stock module: one of the .mod files the game ships in <nwn_root>/data/mod/ (any of them); a test
             copy with examples/nui-window is built from it (the source is not changed). A path with spaces may be
             quoted or not (the words up to the next --option are joined).
  --profile  runner profile for the run (default: qualify)
Uses nwntf.json in the repo root, the same file runner/run.ps1 reads.
When the sha256 of the game exe is already in qualified_exe_sha256: "QUALIFY PASS already listed".
Otherwise one run of runner/run.ps1 -Clicks sdl with NWNTF_QUALIFY_RUN=1 (the runner admits injection
on an unlisted build for this run only). Only when the run exits 0, the bot result has no FAIL
(tools/result_from_log.py) and the exe did not change meanwhile, the sha is appended to
qualified_exe_sha256: "QUALIFY PASS added <sha>". Otherwise "QUALIFY FAIL <reason>", config untouched.
Exit code: 0 = qualified, 1 = not qualified, 2 = usage or config error.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / 'examples' / 'nui-window'
BOTS = ('nui_win.nss', 'nui_ev.nss', 'nui_bot.nss')


def run(cmd, env=None):
    """Runs a command, echoes its output; returns (exit code, output)."""
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, env=env)
    out = (p.stdout or '') + (p.stderr or '')
    print(out, end='' if out.endswith('\n') or not out else '\n')
    return p.returncode, out


def add_sha(path, sha):
    """Appends sha to qualified_exe_sha256, keeping the other keys and their order."""
    raw = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    raw['qualified_exe_sha256'] = list(raw.get('qualified_exe_sha256') or []) + [sha]
    Path(path).write_text(json.dumps(raw, indent=2) + '\n', encoding='utf-8')


def qualify(module, profile):
    path = config.default_path()
    cfg = config.load(path)
    exe = config.game_exe(cfg)
    if not exe.is_file():
        raise config.ConfigError(f'game exe not found: {exe} (config key nwn_root)')
    sha = config.exe_sha256(exe)
    if sha in cfg['qualified_exe_sha256']:
        return 0, 'QUALIFY PASS already listed'
    work = Path(cfg['runs_dir']) / 'qualify'
    mod, out = work / 'nuiex.mod', work / 'run'
    work.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, '-B', ROOT / 'tools' / 'make_test_mod.py', '--module', module, '--entry', 'nui_bot', '--out', mod]
    for b in BOTS:
        cmd += ['--bot', EXAMPLE / b]
    code, _ = run(cmd)
    if code:
        return 1, f'QUALIFY FAIL build exit {code} (the module must be {stock_hint()})'
    env = dict(os.environ, NWNTF_QUALIFY_RUN='1')
    code, _ = run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ROOT / 'runner' / 'run.ps1',
                   '-Profile', profile, '-Module', 'nuiex', '-Mod', mod, '-Clicks', 'sdl', '-Out', out], env)
    if code:
        return 1, f'QUALIFY FAIL run exit {code}'
    code, text = run([sys.executable, '-B', ROOT / 'tools' / 'result_from_log.py', out / 'nwclientLog1.txt', '--prefix', 'NUIEX'])
    if code:
        last = (text.strip().splitlines() or ['no result'])[-1]
        return 1, f'QUALIFY FAIL bot result: {last}'
    if config.exe_sha256(exe) != sha:
        return 1, 'QUALIFY FAIL game exe changed during the run'
    add_sha(path, sha)
    return 0, f'QUALIFY PASS added {sha}'


def stock_hint():
    """Where the stock modules are, and one that exists on this machine when the config can be read."""
    try:
        found = sorted((Path(config.load()['nwn_root']) / 'data' / 'mod').glob('*.mod'))
    except config.ConfigError:
        found = []
    return ('a stock module of the game: any .mod in <nwn_root>/data/mod/'
            + (f', e.g. "{found[0]}"' if found else ' (none found there; check nwn_root with python tools/doctor.py)'))


def main(argv):
    args = argv[1:]
    if '--help' in args or '-h' in args:
        print(__doc__.strip())
        return 0
    opts = {'--module': None, '--profile': 'qualify'}
    while args:
        key = args.pop(0)
        words = []
        while args and not args[0].startswith('--'):   # an unquoted path with spaces arrives as several words
            words.append(args.pop(0))
        if key not in opts or (not words and key == '--profile') or (key == '--profile' and len(words) > 1):
            print(f'QUALIFY FAIL usage: unknown option or missing value: {key} (see --help)')
            return 2
        opts[key] = ' '.join(words) or None
    if not opts['--module'] or not Path(opts['--module']).is_file():
        print(f'QUALIFY FAIL usage: --module needs an existing .mod file, {stock_hint()} (got {opts["--module"]})')
        return 2
    try:
        code, line = qualify(opts['--module'], opts['--profile'])
    except config.ConfigError as exc:
        print(f'QUALIFY FAIL config: {exc}')
        return 2
    print(line)
    return code


if __name__ == '__main__':
    sys.exit(main(sys.argv))
