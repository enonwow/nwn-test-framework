"""Synthetic inputs for the skill evals (skills/*/evals/*/place-files.sh), in this framework's own formats only.

Usage: python tests/tools/eval_fixtures.py module <file.mod>
       python tests/tools/eval_fixtures.py shop-run <run folder> --module <file.mod> [--scale 1.0] [--analysis] [--review]
module:   a tiny module (module.ifo + one script, tests/tools/synth.py); no areas or creatures, so a real run of it
          finds none of the tags a prompt names.
shop-run: the run folder of a finished shop window run as runner/run.ps1 leaves it: nwclientLog1.txt (bot prefix SHOP,
          four StShot states, runner lines), result.txt (the runner's verdict with the module's sha256) and
          sig_1..4.png (flat synthetic frames, 1280 x 960); writes the module too.
          --analysis adds an ANALYSIS.md (no FAIL, one defect on sig_3.png); --review adds a REVIEW.md by a reviewer that
          flags 'sig_3.png: Sell tab label cut' and ends 'Verdict: REJECTED'.
"""
import argparse
import hashlib
import shutil
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import synth  # noqa: E402

W, H = 1280, 960
BG, WOOD, PANEL, TAB, TAB_ON, TEXT, POPUP = (24, 24, 28), (92, 62, 38), (40, 34, 30), (70, 58, 46), (150, 120, 70), (220, 210, 190), (60, 52, 44)
STATES = ('open', 'buy_tab', 'sell_tab', 'confirm')


def png(path, rects):
    """A flat RGB PNG: background plus (x, y, w, h, colour) rectangles, later ones on top."""
    rows = []
    for y in range(H):
        row = bytearray(bytes(BG) * W)
        for x, ry, w, h, c in rects:
            if ry <= y < ry + h:
                row[3 * x:3 * (x + w)] = bytes(c) * w
        rows.append(b'\0' + bytes(row))

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(b''.join(rows), 9)) + chunk(b'IEND', b''))


def frame(state):
    """The shop window in one state; on sell_tab the tab label bar runs 14 px past its tab (the planted defect)."""
    r = [(340, 180, 600, 560, WOOD), (356, 230, 568, 494, PANEL), (380, 196, 220, 18, TEXT),
         (372, 244, 120, 32, TAB_ON if state == 'buy_tab' else TAB), (500, 244, 120, 32, TAB_ON if state == 'sell_tab' else TAB),
         (388, 254, 80, 12, TEXT), (516, 254, 118 if state == 'sell_tab' else 80, 12, TEXT)]
    r += [(372, 292 + 44 * i, 536, 36, TAB) for i in range(6)] + [(388, 304 + 44 * i, 200, 12, TEXT) for i in range(6)]
    if state == 'confirm':
        r += [(490, 380, 300, 160, POPUP), (510, 400, 260, 14, TEXT), (520, 490, 100, 32, TAB_ON), (660, 490, 100, 32, TAB)]
    return r


def module(dest):
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = synth.tmpdir()
    shutil.move(str(synth.make_module(tmp)), str(dest))
    shutil.rmtree(tmp, ignore_errors=True)
    return dest


def shop_run(folder, mod, scale='1.0', analysis=False, review=False):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    sha = hashlib.sha256(module(mod).read_bytes()).hexdigest()
    log = ['[00:00:01] Loading module shop_test', '[00:00:02] SHOP PASS entering_is_pc']
    for n, state in enumerate(STATES, 1):   # StShot(state, "shop_win"): StWindowOk, STSCALE before the first shot, shot
        log.append(f'[00:00:0{n + 2}] SHOP PASS window_built shop_win')
        if n == 1:
            log.append(f'[00:00:0{n + 2}] SHOP STSCALE {round(float(scale) * 100)} {W}x{H}')
        log.append(f'[00:00:0{n + 2}] SHOP shot {state} code {n}')
        png(folder / f'sig_{n}.png', frame(state))
    log += ['[00:00:08] SHOP SUMMARY 5 checks, 0 FAIL',
            '[runner 00:00:10] POSTCHECK PASS missing_shots: 4 shots, every one with its own code and frame']
    (folder / 'nwclientLog1.txt').write_text('\n'.join(log) + '\n', encoding='ascii')
    (folder / 'result.txt').write_text(f'RESULT PASS fails=0 prefix=SHOP module_sha256={sha} build={sha[:12]}\n',
                                       encoding='ascii')   # the runner's verdict (runner/run.ps1)
    if analysis:
        (folder / 'ANALYSIS.md').write_text(
            'FAIL: none\nRun: shop_test.mod sha256 ' + sha + f', UI {scale}, {W} x {H}, no -Clicks\n\n'
            '| frame | shows | verdict |\n|---|---|---|\n| sig_1.png | shop window open, Buy tab, 6 rows | ok |\n'
            '| sig_2.png | Buy tab selected | ok |\n| sig_3.png | Sell tab selected | D1 |\n'
            '| sig_4.png | confirm popup over the list | ok |\n\n## Defects\n\n'
            '- D1 | sig_3.png | top, Sell tab | tab label runs 14 px past the tab\n', encoding='ascii')
    if review:
        (folder / 'REVIEW.md').write_text(
            f'# Review\nModule sha256: {sha}\n\n| frame | defects |\n|---|---|\n| sig_1.png | none |\n| sig_2.png | none |\n'
            '| sig_3.png | Sell tab label cut: the label runs past the right edge of its tab |\n| sig_4.png | none |\n\n'
            'Verdict: REJECTED\n', encoding='ascii')


def main(argv):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument('kind', choices=('module', 'shop-run'))
    a.add_argument('dest')
    a.add_argument('--module')
    a.add_argument('--scale', default='1.0')
    a.add_argument('--analysis', action='store_true')
    a.add_argument('--review', action='store_true')
    o = a.parse_args(argv)
    if o.kind == 'module':
        module(o.dest)
    elif not o.module:
        a.error('shop-run needs --module')
    else:
        shop_run(o.dest, o.module, o.scale, o.analysis, o.review)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
