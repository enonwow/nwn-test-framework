"""Collect a bot's result from the client log into bot_result.txt.

Usage: python tools/result_from_log.py <client log> [--prefix <PREFIX>] [--out <file>]
  --prefix  the bot's log prefix (default STLOG; the module string ST_PREFIX of the bot)
  --out     result file (default: bot_result.txt next to the log; result.txt of a run folder is the runner's
            verdict, written by runner/run.ps1, which runs this tool itself)
Takes the bot's "<PREFIX> PASS|FAIL <name> | <info>" and "<PREFIX> SUMMARY <n> checks, <f> FAIL"
lines (timestamps removed) and ends the file with
"RESULT PASS|FAIL checks=<n> fail=<f>[ reason=<why>]", the line it also prints.
FAIL when: any FAIL line, no SUMMARY line, zero checks, or the last SUMMARY disagrees with the lines.
Exit code: 0 = pass, 1 = fail, 2 = usage or unreadable log.
"""
import re
import sys
from pathlib import Path

TIMESTAMP = re.compile(r'^\[[^\]]*\]\s*')


def collect(text, prefix='STLOG'):
    """(kept lines, checks, fails, reasons)."""
    p = re.escape(prefix)
    check = re.compile(rf'^{p} (PASS|FAIL) \S')
    summary = re.compile(rf'^{p} SUMMARY (\d+) checks, (\d+) FAIL\b')
    kept, checks, fails, last = [], 0, 0, None
    for line in text.splitlines():
        msg = TIMESTAMP.sub('', line, count=1).rstrip()
        m = check.match(msg)
        if m:
            kept.append(msg)
            checks += 1
            fails += m.group(1) == 'FAIL'
            continue
        m = summary.match(msg)
        if m:
            kept.append(msg)
            last = (int(m.group(1)), int(m.group(2)))
    reasons = []
    if fails:
        reasons.append('fail_lines')
    if last is None:
        reasons.append('no_summary')
    elif last != (checks, fails):
        reasons.append(f'summary_mismatch_{last[0]}_{last[1]}')
    if checks == 0:
        reasons.append('zero_checks')
    return kept, checks, fails, reasons


def main(argv):
    args = argv[1:]
    if not args or '--help' in args or '-h' in args:
        print(__doc__.strip())
        return 0 if args else 2
    opts = {'--prefix': 'STLOG', '--out': None}
    for key in opts:
        if key in args:
            at = args.index(key)
            if at + 1 >= len(args):
                print(f'RESULT FAIL usage: {key} needs a value')
                return 2
            opts[key] = args[at + 1]
            del args[at:at + 2]
    if len(args) != 1:
        print('RESULT FAIL usage: one log file expected (see --help)')
        return 2
    log = Path(args[0])
    try:
        text = log.read_text(encoding='latin-1')
    except OSError as exc:
        print(f'RESULT FAIL cannot read log: {exc}')
        return 2
    kept, checks, fails, reasons = collect(text, opts['--prefix'])
    verdict = 'FAIL' if reasons else 'PASS'
    tail = f'RESULT {verdict} checks={checks} fail={fails}' + (f' reason={",".join(reasons)}' if reasons else '')
    out = Path(opts['--out']) if opts['--out'] else log.parent / 'bot_result.txt'
    out.write_text('\n'.join(kept + [tail]) + '\n', encoding='utf-8')
    print(tail)
    return 1 if reasons else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
