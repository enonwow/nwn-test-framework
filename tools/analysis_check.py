"""Check that ANALYSIS.md of a run folder covers every frame and agrees with result.txt.

Usage: python tools/analysis_check.py <run folder> [--analysis <ANALYSIS.md>]
  --analysis  the analysis file (default: <run folder>/ANALYSIS.md)
Frames: sig_*.png, click_*.png (not *_before.png), burst_*.png in the run folder.
ANALYSIS.md (format: skills/nwn-test-review/references/analysis-template.md):
  first non-empty line "FAIL: none" or "FAIL: <FAIL lines>", agreeing with the last
  "RESULT PASS|FAIL" line of <run folder>/result.txt (a FAIL line must quote "RESULT FAIL"),
  with the runner's "[runner ..] FAIL <code>" / "POSTCHECK FAIL <code>" lines in nwclientLog1.txt
  (each <code> must be named) and with tools/log_errors.py on every nw*Log*.txt (hits: quote "LOGERR FAIL");
  a table "frame | shows | verdict", one row per frame, verdict "ok" or defect ids "D1, D2";
  a "## Defects" section with "D<n> | <frame> | <where in the picture> | <what is wrong>" lines.
FAIL when: result.txt missing or without RESULT, first line wrong or disagreeing, a frame without
a row, a row for no frame, empty "shows", a defect id unknown, unused, duplicated or malformed.
Prints "ANALYSIS FAIL <reason>" lines, then "ANALYSIS PASS|FAIL frames=<n> defects=<n>".
Exit code: 0 = pass, 1 = fail, 2 = usage or no run folder.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import log_errors  # noqa: E402

DEFECT_ID = re.compile(r'^D\d+$')
RUNNER_FAIL = re.compile(r'^\[runner [^\]]*\]\s*(?:POSTCHECK )?FAIL (\w+)', re.M)
BOT_LINE = re.compile(r'^(?!RESULT )(\S+) (?:PASS|FAIL) \S', re.M)


def list_frames(folder):
    """Sorted frame file names a review must cover."""
    names = {p.name for pat in ('sig_*.png', 'click_*.png', 'burst_*.png') for p in Path(folder).glob(pat)}
    return sorted(n for n in names if not n.endswith('_before.png'))


def cells(line):
    """Cells of a '| a | b |' or '- a | b' line, stripped of backticks; [] for other lines."""
    s = line.strip()
    if s.startswith('|'):
        s = s.strip('|')
    elif s.startswith(('- ', '* ')):
        s = s[2:]
    else:
        return []
    return [c.strip().strip('`').strip() for c in s.split('|')]


def last_result(folder):
    """'PASS', 'FAIL' or None (no RESULT line); raises OSError if result.txt is missing."""
    text = (Path(folder) / 'result.txt').read_text(encoding='utf-8', errors='replace')
    found = re.findall(r'^RESULT (PASS|FAIL)\b', text, re.M)
    return found[-1] if found else None


def log_failures(folder):
    """(runner FAIL codes, LOGERR hit count) of the logs in the run folder."""
    folder = Path(folder)
    try:
        bot = BOT_LINE.search((folder / 'result.txt').read_text(encoding='utf-8', errors='replace'))
    except OSError:
        bot = None
    prefix = bot.group(1) if bot else 'STLOG'   # the bot's own lines may quote error text
    codes, hits = [], 0
    for log in sorted(folder.glob('nw*Log*.txt')):
        text = log.read_text(encoding='latin-1')
        codes += RUNNER_FAIL.findall(text)
        hits += len(log_errors.hits(text, prefix))
    return codes, hits


def check(folder, text):
    """(reasons, frame count, defect count)."""
    frames = list_frames(folder)
    reasons = []
    lines = [ln for ln in text.splitlines() if ln.strip()]
    first = lines[0].strip() if lines else ''
    try:
        result = last_result(folder)
    except OSError:
        result = None
        reasons.append('no result.txt: run tools/result_from_log.py <run folder>/nwclientLog1.txt --prefix <PREFIX>')
    else:
        if result is None:
            reasons.append('result.txt has no RESULT line: rerun tools/result_from_log.py')
    if not first.startswith('FAIL:'):
        reasons.append(f'first line must be "FAIL: none" or "FAIL: <lines>", got: {first[:60]!r}')
    else:
        says_none = first == 'FAIL: none'
        codes, hits = log_failures(folder)
        if result == 'PASS' and not codes and not hits and not says_none:
            reasons.append('first line lists FAIL lines but result.txt says RESULT PASS and the logs have no FAIL')
        if result == 'FAIL' and (says_none or 'RESULT FAIL' not in first):
            reasons.append('result.txt says RESULT FAIL but the first line does not quote "RESULT FAIL"')
        for code in dict.fromkeys(codes):
            if code not in first:
                reasons.append(f'the runner logged FAIL {code} but the first line does not name {code}')
        if hits and 'LOGERR FAIL' not in first:
            reasons.append(f'tools/log_errors.py finds {hits} error line(s) but the first line does not quote "LOGERR FAIL"')
    rows, defects, in_defects = {}, {}, False
    for ln in lines:
        if ln.lstrip().startswith('#'):
            in_defects = ln.strip().lower() == '## defects'
            continue
        c = cells(ln)
        if not c or c[0].lower() in ('frame', 'id') or set(c[0]) <= set('-: '):
            continue
        if in_defects:
            if not DEFECT_ID.match(c[0]) or len(c) != 4 or not all(c):
                reasons.append(f'malformed defect line (D<n> | frame | where | what): {ln.strip()[:60]}')
            elif c[0] in defects:
                reasons.append(f'defect {c[0]} defined twice')
            else:
                defects[c[0]] = c[1]
        elif len(c) == 3:
            if c[0] in rows:
                reasons.append(f'frame {c[0]} has two rows')
            rows[c[0]] = c
    used = set()
    for name, (_, shows, verdict) in rows.items():
        if name not in frames:
            reasons.append(f'row for {name}, which is not a frame in the run folder')
        if not shows:
            reasons.append(f'{name}: "shows" is empty')
        if verdict.lower() == 'ok':
            continue
        ids = [v.strip() for v in verdict.split(',')]
        if not all(DEFECT_ID.match(i) for i in ids):
            reasons.append(f'{name}: verdict must be "ok" or defect ids, got {verdict!r}')
        for i in ids:
            used.add(i)
            if DEFECT_ID.match(i) and i not in defects:
                reasons.append(f'{name}: defect {i} is not in ## Defects')
    for name in frames:
        if name not in rows:
            reasons.append(f'no row for frame {name}')
    for i, frame in defects.items():
        if i not in used:
            reasons.append(f'defect {i} is never used in the table')
        if frame not in frames:
            reasons.append(f'defect {i} names {frame}, which is not a frame in the run folder')
    return reasons, len(frames), len(defects)


def main(argv):
    args = argv[1:]
    if not args or '--help' in args or '-h' in args:
        print(__doc__.strip())
        return 0 if args else 2
    analysis = None
    if '--analysis' in args:
        at = args.index('--analysis')
        if at + 1 >= len(args):
            print('ANALYSIS FAIL usage: --analysis needs a value')
            return 2
        analysis = args[at + 1]
        del args[at:at + 2]
    if len(args) != 1 or not Path(args[0]).is_dir():
        print('ANALYSIS FAIL usage: one existing run folder expected (see --help)')
        return 2
    folder = Path(args[0])
    path = Path(analysis) if analysis else folder / 'ANALYSIS.md'
    try:
        text = path.read_text(encoding='utf-8')
    except OSError as exc:
        reasons, frames, defects = [f'cannot read {path.name}: {exc.strerror}'], len(list_frames(folder)), 0
    else:
        reasons, frames, defects = check(folder, text)
    for r in reasons:
        print(f'ANALYSIS FAIL {r}')
    print(f'ANALYSIS {"FAIL" if reasons else "PASS"} frames={frames} defects={defects}')
    return 1 if reasons else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
