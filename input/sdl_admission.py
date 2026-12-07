"""Admission of one SDL input request: per-run policy file, per-profile mutex and request journal.

Policy file (absolute path in NWNTF_INPUT_POLICY_FILE), JSON with exactly these keys:
  version 1, user_dir, executable_sha256, monitor (display device name), enabled true,
  and optionally allow_primary (bool, default false): a primary monitor is admitted only with it.
  Read as UTF-8 with or without BOM.
Independent of the caller, the clone's nwntf.json (tools/config.py) decides: the real process command
line must hold `-userdirectory <dir>` with <dir> under profiles_dir and equal to the policy's user_dir,
followed by `+TestNewModule <module>` or `+connect <address> [+password <pw>]` and nothing else, and the exe sha256 must be in qualified_exe_sha256 (or NWNTF_QUALIFY_RUN=1, the one-run qualify path).
Journal: <profile>/.nwntf-input-journal.json; it refuses a duplicate request id and blocks every later request of
the same client after one that may have left a button or key held (helper killed, or its release not accepted).
A failure that left the input clean (refused before any event, or its release accepted) is state "failed" and does
not block. A pending journal of a client that is gone (pid ended or reused by another process) is cleared.
"""
import ctypes as C
import functools
import hashlib
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import config  # noqa: E402

POLICY_ENV = 'NWNTF_INPUT_POLICY_FILE'
QUALIFY_ENV = 'NWNTF_QUALIFY_RUN'
JOURNAL_NAME = '.nwntf-input-journal.json'
MUTEX_PREFIX = 'Local\\nwntf-input-'
POLICY_KEYS = {'version', 'user_dir', 'executable_sha256', 'monitor', 'enabled'}


def alive(identity):
    """True while the process of a journal identity runs: same pid AND same creation time (a pid can be reused)."""
    import psutil
    try:
        created = psutil.Process(int(identity['pid'])).create_time()
    except (psutil.Error, KeyError, ValueError, TypeError):
        return False
    return abs(created * 1e9 - int(identity.get('created_at_ns', 0))) < 1e7   # psutil gives float seconds


def admit_journal(previous, identity, request_id, journal=JOURNAL_NAME):
    if previous and previous.get('identity') == identity:
        if previous.get('state') == 'pending':
            raise ValueError(f'virtual_sdl_previous_outcome_unknown_restart_owned_client: a button or key may still be '
                             f'held in client pid {identity["pid"]}; end this run (the runner closes the client) and '
                             f'start a new one; {journal} is removed at the end of the run')
        if request_id in previous.get('recent_requests', []):
            raise ValueError('virtual_sdl_duplicate_request_no_retry')
        return previous.get('recent_requests', [])[-31:]
    if previous and previous.get('state') == 'pending' and alive(previous.get('identity') or {}):
        old = previous['identity']
        raise ValueError(f'virtual_sdl_previous_process_must_be_closed: the client of an interrupted request still runs '
                         f'(pid {old["pid"]}, created_at_ns {old.get("created_at_ns")}); close that process, or delete '
                         f'{journal} if it is not a game client of this profile')
    return []   # no journal, another client finished cleanly, or its client is gone: start a fresh journal


def runner_arguments(args):
    """True for the two command lines runner/run.ps1 starts: -userdirectory <dir> and then +TestNewModule <module>
    (single player) or +connect <host:port> [+password <pw>] (server mode). Anything else is not the runner's client."""
    if len(args) < 4 or args[0].lower() != '-userdirectory':
        return False
    rest = [a.lower() if i % 2 == 0 else a for i, a in enumerate(args[2:])]
    return (len(rest) == 2 and rest[0] == '+testnewmodule') or (
        rest[0] == '+connect' and (len(rest) == 2 or (len(rest) == 4 and rest[2] == '+password')))


def admit_identity(snap, sha, policy_user_dir):
    """Checks the REAL process against nwntf.json, so a caller cannot point the injector at another nwmain."""
    import psutil
    try:
        cfg = config.load()
    except config.ConfigError:
        raise ValueError('virtual_sdl_config_unreadable') from None
    args = psutil.Process(snap.pid).cmdline()
    dirs = [args[i + 1] for i, a in enumerate(args[:-1]) if a.lower() == '-userdirectory']
    root = Path(cfg['profiles_dir']).resolve()
    if len(dirs) != 1 or root not in Path(dirs[0]).resolve().parents:
        raise ValueError('virtual_sdl_not_a_framework_profile')
    if not os.path.samefile(dirs[0], policy_user_dir):
        raise ValueError('virtual_sdl_profile_not_admitted')
    if not runner_arguments(args[1:]):
        raise ValueError('virtual_sdl_unexpected_arguments')
    if sha not in cfg['qualified_exe_sha256'] and os.environ.get(QUALIFY_ENV) != '1':
        raise ValueError('virtual_sdl_unqualified_executable')


@functools.lru_cache(maxsize=1)
def exe_image(path):
    """(bytes, sha256) of the client exe, read once per injector process (one bot request, a few seconds): both
    admissions of a batch and all batches share it. A changed image in memory still fails the function-bytes check."""
    data = Path(path).read_bytes()
    return data, hashlib.sha256(data).hexdigest()


def admit_policy(p, snap):
    file = os.environ.get(POLICY_ENV, '')
    if not file or not Path(file).is_absolute():
        raise ValueError('virtual_sdl_not_operator_enabled')
    policy_file = Path(file)
    if policy_file.is_symlink() or policy_file.stat().st_size > 16384:
        raise ValueError('virtual_sdl_policy_file')
    policy = json.loads(policy_file.read_text(encoding='utf-8-sig'))
    if (not isinstance(policy, dict) or set(policy) not in (POLICY_KEYS, POLICY_KEYS | {'allow_primary'})
            or policy['version'] != 1 or policy['enabled'] is not True
            or type(policy.get('allow_primary', False)) is not bool):
        raise ValueError('virtual_sdl_policy_shape')
    if not os.path.samefile(policy['user_dir'], p['record']['userDir']):
        raise ValueError('virtual_sdl_profile_not_admitted')
    if policy['monitor'] != snap.window.monitor_device or (snap.window.monitor_primary and not policy.get('allow_primary', False)):
        raise ValueError('virtual_sdl_monitor_not_admitted')
    if not snap.window.visible or snap.window.iconic or not snap.window.enabled or not snap.window.responding:
        raise ValueError('virtual_sdl_window_not_ready')
    if p['expected_client_size'] != list(snap.window.client_size):
        raise ValueError('virtual_sdl_size_changed')
    data, sha = exe_image(str(snap.executable_path))
    if sha != policy['executable_sha256']:
        raise ValueError('virtual_sdl_unqualified_executable')
    admit_identity(snap, sha, policy['user_dir'])
    return data


def check_request_id(request_id):
    if not isinstance(request_id, str) or not 1 <= len(request_id) <= 80 or not all(c.isascii() and (c.isalnum() or c in '-_') for c in request_id):
        raise ValueError('virtual_sdl_request_id_invalid')


@contextmanager
def virtual_guard(p, snap):
    # A profile-scoped OS mutex rejects parallel injectors; the small durable journal
    # keeps an interrupted request with an unknown outcome blocking after helper death.
    from ctypes import wintypes as W
    admit_policy(p, snap)
    request_id = p.get('request_id')
    check_request_id(request_id)
    profile = Path(p['record']['userDir']).resolve()
    name = MUTEX_PREFIX + hashlib.sha256(str(profile).lower().encode()).hexdigest()
    k = C.WinDLL('kernel32', use_last_error=True)
    k.CreateMutexW.argtypes = [C.c_void_p, W.BOOL, W.LPCWSTR]; k.CreateMutexW.restype = W.HANDLE
    k.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]; k.WaitForSingleObject.restype = W.DWORD
    k.ReleaseMutex.argtypes = [W.HANDLE]; k.CloseHandle.argtypes = [W.HANDLE]
    h = k.CreateMutexW(None, False, name)
    if not h: raise OSError('virtual_sdl_mutex_failed')
    acquired = False
    try:
        if k.WaitForSingleObject(h, 0) not in (0, 0x80):
            raise ValueError('virtual_sdl_profile_busy')
        acquired = True
        journal = profile / JOURNAL_NAME
        previous = None
        if journal.exists():
            if journal.is_symlink() or journal.stat().st_size > 16384 or journal.stat().st_file_attributes & 0x400:
                raise ValueError('virtual_sdl_journal_invalid')
            previous = json.loads(journal.read_text(encoding='utf-8'))
        identity = {'pid': snap.pid, 'created_at_ns': str(snap.created_at_ns)}
        recent = admit_journal(previous, identity, request_id, journal)
        state = {'identity': identity, 'state': 'pending', 'recent_requests': recent + [request_id]}

        def save():
            with journal.open('w', encoding='utf-8') as f:
                json.dump(state, f); f.flush(); os.fsync(f.fileno())
        save()
        try:
            yield
        except Exception as exc:
            # nothing pushed, or the release of a pushed press accepted: the client holds no input, later requests may go
            if not getattr(exc, 'submitted', False) or getattr(exc, 'input_clean', False):
                state['state'] = 'failed'; save()
            raise
        state['state'] = 'completed'; save()
    finally:
        if acquired: k.ReleaseMutex(h)
        k.CloseHandle(h)
