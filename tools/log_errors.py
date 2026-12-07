"""FAIL on engine and script errors in a client (or server) log.

Usage: python tools/log_errors.py <client log> [--prefix <PREFIX>]
  --prefix  the bot's log prefix (default STLOG); the bot's own lines are skipped, because a
            checked value or a note may quote any text.
Kinds: script_error (VM "Script error:" / "Script <name> ... ERROR:" / division by zero),
too_many_instructions, stack_overflow, stack_underflow, missing_resource; server logs with NWNX also
sql_error (NWNX_SQL warning or error line; not the reconnect warning of every first connect) and
nwnx_error (any NWNX error or fatal line). Terminal colour codes and a docker compose "name | " line
prefix are ignored.
Output: one "LOGERR FAIL <line no>: <kind>" per hit, then "LOGERR PASS|FAIL lines=<n> hits=<n>".
Exit code: 0 = no hit, 1 = at least one hit, 2 = usage or unreadable log.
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


def hits(text, prefix='STLOG'):
    """[(line number, kind)] for the error lines of a log text, skipping the bot's own lines."""
    own = re.compile(rf'^{re.escape(prefix)}\b')
    out = []
    for no, line in enumerate(text.splitlines(), 1):
        line = CONTAINER.sub('', ANSI.sub('', line), count=1)
        if own.match(TIMESTAMP.sub('', line, count=1)) or SKIP.match(line):
            continue
        kind = next((k for k, rx in KINDS if rx.search(line)), None)
        if kind:
            out.append((no, kind))
    return out


def main(argv):
    args = argv[1:]
    if not args or '--help' in args or '-h' in args:
        print(__doc__.strip())
        return 0 if args else 2
    prefix = 'STLOG'
    if '--prefix' in args:
        at = args.index('--prefix')
        if at + 1 >= len(args):
            print('LOGERR FAIL usage: --prefix needs a value')
            return 2
        prefix = args[at + 1]
        del args[at:at + 2]
    if len(args) != 1:
        print('LOGERR FAIL usage: one log file expected (see --help)')
        return 2
    try:
        text = Path(args[0]).read_text(encoding='latin-1')   # latin-1 never fails; patterns are ASCII
    except OSError as exc:
        print(f'LOGERR FAIL cannot read log: {exc}')
        return 2
    found = hits(text, prefix)
    for no, kind in found:
        print(f'LOGERR FAIL {no}: {kind}')
    print(f'LOGERR {"FAIL" if found else "PASS"} lines={len(text.splitlines())} hits={len(found)}')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
