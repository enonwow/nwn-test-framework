"""Load and check nwntf.json, the framework configuration in the repo root.

Usage: python tools/config.py [--config <file>]
Prints the resolved configuration as JSON (relative profiles_dir / runs_dir and server paths resolved against
the folder of the config file; server.password shown as ***, server.cdkey only as set).
Exit code: 0 = valid, 2 = missing or invalid (the message names the key).
runs_dir and profiles_dir: not a drive root, not equal to or inside each other, no overlap with nwn_home or nwn_root.
The optional "server" block (runner/run.ps1 -Server) is checked too (server_problem).
Library: load(path=None) -> dict, game_exe(cfg) -> Path, exe_sha256(path) -> str, server_problem(block) -> str,
  dirs_problem(cfg) -> str, ConfigError.
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEYS = ('nwn_root', 'nwn_home', 'script_compiler', 'test_monitor', 'qualified_exe_sha256', 'profiles_dir', 'runs_dir')
HINT = 'check the setup with: python tools/doctor.py'


class ConfigError(Exception):
    pass


def default_path():
    return ROOT / 'nwntf.json'


def load(path=None):
    """The checked configuration; raises ConfigError naming the file and the bad key."""
    path = Path(path) if path else default_path()
    if not path.is_file():
        raise ConfigError(f'config not found: {path} (copy nwntf.example.json to nwntf.json and fill it in; {HINT})')
    try:
        cfg = json.loads(path.read_text(encoding='utf-8-sig'))
    except (ValueError, UnicodeDecodeError) as exc:
        raise ConfigError(f'config is not valid JSON: {path}: {exc} ({HINT})') from None
    if not isinstance(cfg, dict):
        raise ConfigError(f'config is not a JSON object: {path} ({HINT})')
    for key in KEYS:
        if key not in cfg:
            raise ConfigError(f'config key missing: {key} in {path} ({HINT})')
        if key == 'qualified_exe_sha256':
            shas = cfg[key]
            if not isinstance(shas, list) or not all(isinstance(s, str) and re.fullmatch(r'[0-9a-fA-F]{64}', s) for s in shas):
                raise ConfigError(f'config key invalid: {key} in {path}: want a list of 64-hex SHA-256 strings ({HINT})')
            cfg[key] = [s.lower() for s in shas]
        elif not isinstance(cfg[key], str) or not cfg[key].strip():
            raise ConfigError(f'config key empty or not a string: {key} in {path} ({HINT})')
    for key in ('profiles_dir', 'runs_dir'):
        if not Path(cfg[key]).is_absolute():
            cfg[key] = str((path.parent / cfg[key]).resolve())
    bad = dirs_problem(cfg)
    if bad:
        raise ConfigError(f'config key invalid: {bad} in {path} ({HINT})')
    if 'server' in cfg:
        bad = server_problem(cfg['server'])
        if bad:
            raise ConfigError(f'config key invalid: server.{bad} in {path} (skills/nwn-test-server; {HINT})')
        srv = cfg['server']
        for key in SERVER_PATHS:
            if key in srv:
                srv[key] = _from(path, srv[key])
        srv['logs'] = [_from(path, log) for log in srv['logs']]
    return cfg


def _inside(a, b):
    """True when folder a is folder b or below it (case and slash style ignored on Windows; abspath drops trailing
    dots and spaces like the file system does)."""
    a, b = (os.path.normcase(os.path.abspath(x)).rstrip('\\/') for x in (a, b))
    return a == b or a.startswith(b + os.sep)


def dirs_problem(cfg):
    """'' when runs_dir and profiles_dir are safe to empty folders in, else '<key>: <what is wrong>'. The runner empties
    run folders under runs_dir and profile state under profiles_dir: neither may be a drive root, overlap the other one
    or overlap the game folders."""
    for key in ('runs_dir', 'profiles_dir'):
        p = Path(os.path.abspath(cfg[key]))
        if p.parent == p:
            return f'{key}: a drive root ({p}); want a folder of its own'
        for game in ('nwn_home', 'nwn_root'):
            if _inside(cfg[key], cfg[game]) or _inside(cfg[game], cfg[key]):
                return f'{key}: overlaps {game} ({cfg[game]}); want a folder outside the game folders'
    if _inside(cfg['runs_dir'], cfg['profiles_dir']) or _inside(cfg['profiles_dir'], cfg['runs_dir']):
        return 'runs_dir: equal to profiles_dir or one inside the other; want two separate folders'
    return ''


def _from(cfg_path, value):
    """A relative path taken from the config file's folder; rooted ones (C:/, \\\\host, /) as they are, like the runner."""
    return value if re.match(r'[\\/]|[A-Za-z]:', value) else str((cfg_path.parent / value).resolve())


SERVER_TEXT = ('address', 'host_command', 'status', 'start', 'stop', 'ready_regex', 'module_dir', 'module_name',
               'deploy', 'database_dir', 'password', 'character', 'player_name', 'cdkey')
SERVER_KEYS = set(SERVER_TEXT) | {'logs', 'ready_timeout'}
SERVER_PATHS = ('module_dir', 'database_dir', 'character', 'cdkey')   # and every entry of logs


def server_problem(srv):
    """'' for a valid optional "server" block (runner/run.ps1 -Server), else '<key>: <what is wrong>'."""
    if not isinstance(srv, dict):
        return 'block: want a JSON object'
    for key in sorted(set(srv) - SERVER_KEYS):
        return f'{key}: unknown key (keys: {", ".join(sorted(SERVER_KEYS))})'
    for key in SERVER_TEXT:
        if key in srv and (not isinstance(srv[key], str) or (key != 'password' and not srv[key].strip())):
            return f'{key}: want a non-empty string'
    if not re.fullmatch(r'[\w.-]+:\d{1,5}', srv.get('address', '')):
        return 'address: want host:port, e.g. 127.0.0.1:5121 (host_command may replace the host)'
    logs = srv.get('logs')
    if not isinstance(logs, list) or not logs or not all(isinstance(s, str) and s.strip() for s in logs):
        return 'logs: want a list of log file paths, the first one with the bot lines (WriteTimestampedLogEntry)'
    if 'start' in srv and 'ready_regex' not in srv:
        return 'ready_regex: needed with start (the log line that says the module is loaded)'
    if 'start' in srv and 'stop' not in srv:
        return 'stop: needed with start (a server this run started must be stopped by it)'
    for key in ('module_dir', 'module_name', 'deploy'):
        if key in srv and 'start' not in srv:
            return f'{key}: needs start (the test module is deployed only before the runner starts the server)'
    if 'ready_regex' in srv:
        if '(?P<' in srv['ready_regex']:
            return 'ready_regex: (?P<name>...) is Python only; the runner (.NET) needs (?<name>...)'
        try:
            empty = re.search(srv['ready_regex'], '') is not None
        except re.error as exc:
            return f'ready_regex: not a regex: {exc}'
        if empty:
            return 'ready_regex: matches the empty string, so any log text would count as ready'
    t = srv.get('ready_timeout', 300)
    if type(t) is not int or not 1 <= t <= 3600:
        return 'ready_timeout: want seconds, 1..3600'
    if ('module_dir' in srv) != ('module_name' in srv) or ('deploy' in srv and 'module_dir' in srv):
        return 'module_dir: give module_dir with module_name, or deploy, not both'
    if 'module_name' in srv and not re.fullmatch(r'[\w.-]{1,16}', srv['module_name']):
        return 'module_name: want the module name the server loads (letters, digits, _ . -; at most 16)'
    if 'deploy' in srv and '{mod}' not in srv['deploy']:
        return 'deploy: want a command line with {mod} (the path of the test module)'
    if 'player_name' in srv and not re.fullmatch(r'[\w.-]{1,32}', srv['player_name']):
        return 'player_name: want letters, digits, _ . - (at most 32)'
    if re.search(r'[\s"]', srv.get('password', '')):
        return 'password: no spaces or quotes (it goes on the client command line)'
    for key, value in [(k, srv[k]) for k in SERVER_PATHS if k in srv] + [('logs', s) for s in logs]:
        if re.match(r'[\\/](?![\\/])', value):
            return f'{key}: one leading slash is not a full path (want C:/..., //host/share/... or relative to this file)'
    return ''


def game_exe(cfg):
    return Path(cfg['nwn_root']) / 'bin' / 'win32' / 'nwmain.exe'


def exe_sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def config_arg(args):
    """Removes '--config <file>' from args and returns the file (None when absent)."""
    if '--config' not in args:
        return None
    at = args.index('--config')
    if at + 1 >= len(args):
        raise ConfigError('--config needs a file')
    path = args[at + 1]
    del args[at:at + 2]
    return path


def main(argv):
    args = argv[1:]
    if '--help' in args or '-h' in args:
        print(__doc__.strip())
        return 0
    try:
        cfg = load(config_arg(args))
    except ConfigError as exc:
        print(f'CONFIG FAIL {exc}')
        return 2
    srv = cfg.get('server')
    if srv:   # the printout is read by people and agents: no password, no key file path
        if 'password' in srv:
            srv['password'] = '***'
        if 'cdkey' in srv:
            srv['cdkey'] = 'set'
    print(json.dumps(cfg, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
