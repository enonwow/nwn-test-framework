"""Load and check nwntf.json, the framework configuration in the repo root.

Usage: python tools/config.py [--config <file>]
Prints the resolved configuration as JSON (relative profiles_dir / runs_dir resolved against the
folder of the config file). Exit code: 0 = valid, 2 = missing or invalid (the message names the key).
Library: load(path=None) -> dict, game_exe(cfg) -> Path, exe_sha256(path) -> str, ConfigError.
"""
import hashlib
import json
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
    return cfg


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
    print(json.dumps(cfg, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
