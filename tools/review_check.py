"""Check an independent reviewer's REVIEW.md of a run folder against the tested module.

Usage: python tools/review_check.py <run folder> [--module <tested .mod>] [--review <REVIEW.md>]
The tested module is the "module_sha256=<64 hex>" of the RESULT line in <run folder>/result.txt (runner/run.ps1
writes it); its sha256 must be in REVIEW.md.
  --module  optional: a module file that must be the tested one (FAIL when its sha256 differs from result.txt)
  --review  the review file (default: <run folder>/REVIEW.md)
Frames: the same set as analysis_check.py (sig_*.png, click_*.png not *_before.png, burst_*.png).
REVIEW.md (format: skills/nwn-test-review/references/reviewer-brief.md):
  a line "Module sha256: <64 hex>"; a table row ("| ...") or bullet ("- ...") naming every frame;
  the last non-empty line "Verdict: ACCEPTED" or "Verdict: REJECTED".
FAIL when: no frame at all, result.txt without module_sha256, --module not the tested module, REVIEW.md missing,
sha line missing or not the module's sha256 (a rebuilt module voids the review), a frame not named in a row or
bullet, a row for no frame, the verdict missing, not on the last line, or REJECTED.
Prints "REVIEW FAIL <reason>" lines, then "REVIEW PASS|FAIL frames=<n>".
Exit code: 0 = pass, 1 = fail, 2 = usage, no run folder or unreadable module.
"""
import hashlib
import re
import sys
from pathlib import Path

from analysis_check import list_frames, run_identity

SHA = re.compile(r'^\s*Module sha256:\s*([0-9a-fA-F]{64})\s*$', re.M)
FRAME = re.compile(r'\b(?:sig|click|burst)_[\w.-]*?\.png\b')
VERDICT = re.compile(r'^Verdict: (ACCEPTED|REJECTED)$')


def check(folder, text, module_sha):
    """List of reasons; empty = pass."""
    frames = list_frames(folder)
    reasons = [] if frames else ['no frame in the run folder: a review of nothing (was it the right folder?)']
    shas = SHA.findall(text)
    if not shas:
        reasons.append('no "Module sha256: <64 hex>" line')
    elif any(s.lower() != module_sha for s in shas):
        reasons.append(f'Module sha256 {shas[0][:12]}... is not the module\'s {module_sha[:12]}... (rebuilt module: review again)')
    named = set()
    for ln in text.splitlines():
        if ln.strip().startswith(('|', '- ', '* ')):
            named.update(FRAME.findall(ln))
    for name in frames:
        if name not in named:
            reasons.append(f'no row or bullet for frame {name}')
    for name in sorted(n for n in named - set(frames) if not n.endswith('_before.png')):
        reasons.append(f'row for {name}, which is not a frame in the run folder')
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    last = VERDICT.match(lines[-1]) if lines else None
    if not last:
        where = 'is not on the last line' if any(ln.startswith('Verdict:') for ln in lines) else 'is missing'
        reasons.append(f'"Verdict: ACCEPTED|REJECTED" {where}')
    elif last.group(1) == 'REJECTED':
        reasons.append('Verdict: REJECTED')
    return reasons


def main(argv):
    args = argv[1:]
    if not args or '--help' in args or '-h' in args:
        print(__doc__.strip())
        return 0 if args else 2
    opts = {'--module': None, '--review': None}
    for key in opts:
        if key in args:
            at = args.index(key)
            if at + 1 >= len(args):
                print(f'REVIEW FAIL usage: {key} needs a value')
                return 2
            opts[key] = args[at + 1]
            del args[at:at + 2]
    if len(args) != 1 or not Path(args[0]).is_dir():
        print('REVIEW FAIL usage: one existing run folder expected (see --help)')
        return 2
    folder = Path(args[0])
    module_sha = run_identity(folder).get('module_sha256')
    if opts['--module']:
        try:
            given = hashlib.sha256(Path(opts['--module']).read_bytes()).hexdigest()
        except OSError as exc:
            print(f'REVIEW FAIL cannot read module: {exc.strerror}')
            return 2
        if module_sha and given != module_sha:
            print(f'REVIEW FAIL --module {given[:12]}... is not the tested module {module_sha[:12]}... of result.txt')
            print(f'REVIEW FAIL frames={len(list_frames(folder))}')
            return 1
    if not module_sha:
        reasons = ['result.txt has no module_sha256=<64 hex>: the tested module is unknown (run with runner/run.ps1)']
    else:
        path = Path(opts['--review']) if opts['--review'] else folder / 'REVIEW.md'
        try:
            reasons = check(folder, path.read_text(encoding='utf-8'), module_sha)
        except OSError as exc:
            reasons = [f'cannot read {path.name}: {exc.strerror}']
    for r in reasons:
        print(f'REVIEW FAIL {r}')
    print(f'REVIEW {"FAIL" if reasons else "PASS"} frames={len(list_frames(folder))}')
    return 1 if reasons else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
