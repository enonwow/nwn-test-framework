"""Every shot the bot logged has its own code and a saved frame.

Usage: python tools/shots_check.py <run folder> <client log> [--prefix <PREFIX>] [--pattern <regex>]
  --prefix   the bot's log prefix (default STLOG)
  --pattern  a shot line regex with a named group "code" (Python (?P<code>..) or .NET (?<code>..)); default
             "^<PREFIX> shot <name> code <N>" (StShot). runner/run.ps1 -ShotPattern passes its pattern here.
Looks for <run folder>/sig_<N>.png per shot line. A code used twice is a FAIL: the runner keeps one frame per code,
so a later shot is lost. The runner's own verdict uses this tool (one implementation of the shot check).
Zero shot lines: PASS only when the log has lines of the bot (prefix), the run folder has no sig_*.png and no
--pattern was given (a run without shots); FAIL when nothing of the bot was read (wrong prefix, empty log), when
frames exist but no line matches, or when a given --pattern matches nothing.
Output: "POSTCHECK FAIL missing_shots: <details>" or "POSTCHECK PASS missing_shots: <n> shots, every one with its
own code and frame" (n = 0: "0 shots (the bot logged no shot line)").
Exit code: 0 = pass, 1 = fail, 2 = usage or unreadable input.
"""
import re
import sys
from collections import Counter
from pathlib import Path

TIMESTAMP = re.compile(r'^\[[^\]]*\]\s*')


def check(run, text, prefix='STLOG', pattern=None):
    """(ok, line)."""
    if pattern:
        rx = re.compile(re.sub(r'\(\?<(?![=!])', '(?P<', pattern))
    else:
        rx = re.compile(rf'^{re.escape(prefix)} shot (?P<name>\S+) code (?P<code>\d+)\b')
    msgs = [TIMESTAMP.sub('', ln, count=1) for ln in text.splitlines()]
    shots = [(m.groupdict().get('name') or msg[:70], int(m.group('code'))) for msg, m in
             ((msg, rx.search(msg)) for msg in msgs) if m]
    if not shots:
        frames = sorted(p.name for p in Path(run).glob('sig_*.png'))
        own = re.compile(rf'^{re.escape(prefix)} ')
        why = (f'no line with the prefix {prefix} in the log (wrong prefix, or the bot logged nothing)'
               if not any(own.match(m) for m in msgs) else
               f'{len(frames)} frame(s) ({", ".join(frames[:3])}) but no shot line' if frames else
               f'no line matches the shot pattern {pattern}' if pattern else '')
        if why:
            return False, f'POSTCHECK FAIL missing_shots: {why}'
        return True, 'POSTCHECK PASS missing_shots: 0 shots (the bot logged no shot line)'
    count = Counter(code for _, code in shots)
    twice = sorted(c for c, n in count.items() if n > 1)
    missing = [(name, code) for name, code in shots if not (Path(run) / f'sig_{code}.png').is_file()]
    if missing or twice:
        parts = []
        if missing:
            parts.append(f'{len(missing)} of {len(shots)} shots without a frame: '
                         + '; '.join(f'{name} (sig_{code}.png)' for name, code in missing))
        if twice:
            parts.append('codes used twice: ' + ', '.join(f'{c} x{count[c]}' for c in twice))
        return False, 'POSTCHECK FAIL missing_shots: ' + ' | '.join(parts)
    return True, f'POSTCHECK PASS missing_shots: {len(shots)} shots, every one with its own code and frame'


def main(argv):
    args = argv[1:]
    if not args or '--help' in args or '-h' in args:
        print(__doc__.strip())
        return 0 if args else 2
    opts = {'--prefix': 'STLOG', '--pattern': None}
    for key in opts:
        if key in args:
            at = args.index(key)
            if at + 1 >= len(args):
                print(f'POSTCHECK FAIL usage: {key} needs a value')
                return 2
            opts[key] = args[at + 1]
            del args[at:at + 2]
    if len(args) != 2 or not Path(args[0]).is_dir():
        print('POSTCHECK FAIL usage: <run folder> <client log> expected (see --help)')
        return 2
    try:
        text = Path(args[1]).read_text(encoding='latin-1')
        ok, line = check(args[0], text, opts['--prefix'], opts['--pattern'])
    except OSError as exc:
        print(f'POSTCHECK FAIL missing_shots: cannot read log: {exc}')
        return 2
    except (re.error, IndexError) as exc:   # IndexError: a pattern without the group "code"
        print(f'POSTCHECK FAIL usage: bad --pattern (needs a group named code): {exc}')
        return 2
    print(line)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
