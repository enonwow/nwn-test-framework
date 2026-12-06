"""Every shot the bot logged has its own code and a saved frame.

Usage: python tools/shots_check.py <run folder> <client log> [--prefix <PREFIX>]
  --prefix  the bot's log prefix (default STLOG)
Reads "<PREFIX> shot <name> code <N>" lines (StShot) and looks for <run folder>/sig_<N>.png.
A code used twice is a FAIL: the runner keeps one frame per code, so a later shot is lost.
Output: "POSTCHECK FAIL missing_shots: <details>" or
        "POSTCHECK PASS missing_shots: <n> shots, every one with its own code and frame".
Exit code: 0 = pass, 1 = fail, 2 = usage or unreadable input.
"""
import re
import sys
from collections import Counter
from pathlib import Path

TIMESTAMP = re.compile(r'^\[[^\]]*\]\s*')


def check(run, text, prefix='STLOG'):
    """(ok, line)."""
    rx = re.compile(rf'^{re.escape(prefix)} shot (\S+) code (\d+)\b')
    shots = [(m.group(1), int(m.group(2))) for m in
             (rx.match(TIMESTAMP.sub('', ln, count=1)) for ln in text.splitlines()) if m]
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
    prefix = 'STLOG'
    if '--prefix' in args:
        at = args.index('--prefix')
        if at + 1 >= len(args):
            print('POSTCHECK FAIL usage: --prefix needs a value')
            return 2
        prefix = args[at + 1]
        del args[at:at + 2]
    if len(args) != 2 or not Path(args[0]).is_dir():
        print('POSTCHECK FAIL usage: <run folder> <client log> expected (see --help)')
        return 2
    try:
        text = Path(args[1]).read_text(encoding='latin-1')
    except OSError as exc:
        print(f'POSTCHECK FAIL cannot read log: {exc}')
        return 2
    ok, line = check(args[0], text, prefix)
    print(line)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
