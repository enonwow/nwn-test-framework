"""FAIL on engine and script errors in a client (or server) log.

Usage: python tools/log_errors.py <client log> [--prefix <PREFIX>] [--baseline <file>]
  --prefix    the bot's log prefix (default STLOG); the bot's own lines are skipped, because a
              checked value or a note may quote any text.
  --baseline  accepted missing_resource lines of a module: one Python regex per line (blank lines and
              "#" comments skipped); a missing_resource line that one of them matches is not a hit
              (counted as baselined=<n>). Other kinds are never baselined.
Kinds: script_error (VM "Script error:" / "Script <name> ... ERROR:" / division by zero),
too_many_instructions, stack_overflow, stack_underflow, missing_resource; server logs with NWNX also
sql_error (NWNX_SQL warning or error line; not the reconnect warning of every first connect) and
nwnx_error (any NWNX error or fatal line). Terminal colour codes and a docker compose "name | " line
prefix are ignored.
A log that checks nothing is a FAIL: an empty file, or NUL bytes without a UTF-16 byte order mark (a UTF-16 log
with its mark is decoded). Output: one "LOGERR FAIL <line no>: <kind>" per hit (or "LOGERR FAIL empty log" /
"LOGERR FAIL unreadable log: ..."), then "LOGERR PASS|FAIL lines=<n> hits=<n>[ baselined=<n>]".
Exit code: 0 = no hit, 1 = a hit or an empty / unreadable log, 2 = usage or a file that cannot be opened.
"""
import re
import sys
from pathlib import Path

# first match wins; ordered from the most to the least specific
KINDS = [
    # NWNX server logs: "<level> [date time] [NWNX_<plugin>] [file:line] message"; SQL warnings and errors, any error
    ('sql_error', re.compile(r'^[FEW] \[[^\]]*\] \[NWNX_SQL\]')),
    ('nwnx_error', re.compile(r'^[FE] \[[^\]]*\] \[NWNX')),   # F = fatal, an error that ends the server
    ('too_many_instructions', re.compile(r'TOO MANY INSTRUCTIONS', re.I)),
    ('stack_overflow', re.compile(r'stack overflow', re.I)),
    ('stack_underflow', re.compile(r'stack underflow', re.I)),
    ('script_error', re.compile(r'Script error:|\bScript \S+.*\bERROR:|division by zero', re.I)),
    # shortcut: generic engine wording only; add a pattern when a real log shows another form
    ('missing_resource', re.compile(r"\b(?:unable to|could not|couldn't|cannot|can't|failed to) (?:find|load|open)\b.*"
                                    r"\b(?:resource|resref|model|texture|file|script)\b"
                                    r"|\bresource\b.*\b(?:not found|missing)\b", re.I)),
]
TIMESTAMP = re.compile(r'^\[[^\]]*\]\s*')
# a terminal colour code (NWNX colours its levels) and a "name | " prefix (docker compose logs) hide the line start
ANSI = re.compile(r'\x1b\[[0-9;]*[A-Za-z]')
CONTAINER = re.compile(r'^[\w.-]+\s+\|\s?')
# NWNX_SQL logs this warning on every first connect, even a good one; a failed reconnect logs E lines (sql_error)
SKIP = re.compile(r'^W \[[^\]]*\] \[NWNX_SQL\] \S+ Database connection lost\. Reconnecting')


def read_log(path):
    """(text, problem): problem is '' or why the log checks nothing (empty, NUL bytes without a UTF-16 mark)."""
    data = Path(path).read_bytes()
    if data[:2] in (b'\xff\xfe', b'\xfe\xff'):
        text = data.decode('utf-16', errors='replace').lstrip(chr(0xfeff))
    elif b'\0' in data:
        return '', 'unreadable log: NUL bytes and no UTF-16 byte order mark (not a text log the tools can read)'
    else:
        text = data.removeprefix(b'\xef\xbb\xbf').decode('latin-1')   # latin-1 never fails; patterns are ASCII
    return text, '' if text.strip() else 'empty log'


def load_baseline(path):
    """Compiled patterns of a --baseline file; raises OSError or re.error."""
    lines = Path(path).read_text(encoding='utf-8-sig').splitlines()
    return [re.compile(ln.strip()) for ln in lines if ln.strip() and not ln.lstrip().startswith('#')]


def hits(text, prefix='STLOG', baseline=(), skipped=None):
    """[(line number, kind)] for the error lines of a log text, skipping the bot's own lines and missing_resource
    lines a baseline pattern matches (their line numbers go to the list skipped, when given)."""
    own = re.compile(rf'^{re.escape(prefix)}\b')
    out = []
    for no, line in enumerate(text.splitlines(), 1):
        line = CONTAINER.sub('', ANSI.sub('', line), count=1)
        if own.match(TIMESTAMP.sub('', line, count=1)) or SKIP.match(line):
            continue
        kind = next((k for k, rx in KINDS if rx.search(line)), None)
        if kind == 'missing_resource' and any(rx.search(line) for rx in baseline):
            if skipped is not None:
                skipped.append(no)
        elif kind:
            out.append((no, kind))
    return out


def main(argv):
    args = argv[1:]
    if not args or '--help' in args or '-h' in args:
        print(__doc__.strip())
        return 0 if args else 2
    opts = {'--prefix': 'STLOG', '--baseline': None}
    for key in opts:
        if key in args:
            at = args.index(key)
            if at + 1 >= len(args):
                print(f'LOGERR FAIL usage: {key} needs a value')
                return 2
            opts[key] = args[at + 1]
            del args[at:at + 2]
    if len(args) != 1:
        print('LOGERR FAIL usage: one log file expected (see --help)')
        return 2
    try:
        baseline = load_baseline(opts['--baseline']) if opts['--baseline'] else []
    except (OSError, re.error) as exc:
        print(f'LOGERR FAIL usage: bad --baseline: {exc}')
        return 2
    try:
        text, problem = read_log(args[0])
    except OSError as exc:
        print(f'LOGERR FAIL cannot read log: {exc}')
        return 2
    if problem:
        print(f'LOGERR FAIL {problem}')
    skipped = []
    found = hits(text, opts['--prefix'], baseline, skipped)
    for no, kind in found:
        print(f'LOGERR FAIL {no}: {kind}')
    bad = bool(found or problem)
    print(f'LOGERR {"FAIL" if bad else "PASS"} lines={len(text.splitlines())} hits={len(found)}'
          + (f' baselined={len(skipped)}' if opts['--baseline'] else ''))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
