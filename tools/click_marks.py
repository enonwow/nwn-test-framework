"""Draw the bot's input request points on the runner's click shots (needs Pillow).

Usage: python tools/click_marks.py <run folder> [--log <client log>]
  --log  the client log with the bot's lines (default <run folder>/nwclientLog1.txt)
Reads "click <id> <name> at x,y[ <text>][ to x2,y2]" lines (StClick), draws a cross (and the drag
line) on <run folder>/click_<id>_<name>.png, writes <run folder>/marks/<id, 2 digits>_<name>.png and a contact
sheet marks/sheet.png with a 200 x 120 crop around each point, to see that every click hits its control.
Output: "MARKS MISSING <file>" per missing shot, then "MARKS PASS|FAIL clicks=<n> marked=<n>".
Exit code: 0 = every click shot marked, 1 = a shot is missing, 2 = usage, unreadable log or no Pillow.
"""
import re
import sys
from pathlib import Path

LINE = re.compile(r'click (\d+) (\S+) at (\d+),(\d+)(?: (\S+))?(?: to (\d+),(\d+))?')


def parse(text):
    """[(id, name, x, y, text, x2, y2)], first line per id."""
    rows, seen = [], set()
    for ln in text.splitlines():
        m = LINE.search(ln)
        if m and int(m.group(1)) not in seen:
            i, name, x, y, tx, x2, y2 = m.groups()
            seen.add(int(i))
            rows.append((int(i), name, int(x), int(y), tx or '', int(x2 or 0), int(y2 or 0)))
    return rows


def mark(img, x, y, x2=0, y2=0):
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    if x2:
        d.line((x, y, x2, y2), fill=(255, 40, 40), width=2)
    for r, w in ((9, 3), (2, 2)):
        d.ellipse((x - r, y - r, x + r, y + r), outline=(255, 40, 40), width=w)
    d.line((x - 16, y, x + 16, y), fill=(255, 255, 0), width=1)
    d.line((x, y - 16, x, y + 16), fill=(255, 255, 0), width=1)


def run(folder, rows):
    """Writes the marked shots and the sheet; returns the missing shot names."""
    from PIL import Image, ImageDraw
    folder = Path(folder)
    (folder / 'marks').mkdir(exist_ok=True)
    crops, missing = [], []
    for i, name, x, y, _tx, x2, y2 in rows:
        src = folder / f'click_{i}_{name}.png'
        if not src.is_file():
            missing.append(src.name)
            continue
        img = Image.open(src).convert('RGB')
        mark(img, x, y, x2, y2)
        img.save(folder / 'marks' / f'{i:02d}_{name}.png')
        crop = img.crop((x - 100, y - 60, x + 100, y + 60))
        ImageDraw.Draw(crop).text((3, 2), f'{i} {name}', fill=(255, 255, 0))
        crops.append(crop)
    if crops:
        cols = 5
        sheet = Image.new('RGB', (200 * cols, 120 * ((len(crops) + cols - 1) // cols)), (0, 0, 0))
        for k, crop in enumerate(crops):
            sheet.paste(crop, (200 * (k % cols), 120 * (k // cols)))
        sheet.save(folder / 'marks' / 'sheet.png')
    return missing


def main(argv):
    args = argv[1:]
    if not args or '--help' in args or '-h' in args:
        print(__doc__.strip())
        return 0 if args else 2
    log = None
    if '--log' in args:
        at = args.index('--log')
        if at + 1 >= len(args):
            print('MARKS FAIL usage: --log needs a value')
            return 2
        log = args[at + 1]
        del args[at:at + 2]
    if len(args) != 1 or not Path(args[0]).is_dir():
        print('MARKS FAIL usage: one run folder expected (see --help)')
        return 2
    try:
        import PIL  # noqa: F401
    except ImportError:
        print('MARKS FAIL Pillow is not installed (pip install Pillow)')
        return 2
    try:
        text = Path(log or Path(args[0]) / 'nwclientLog1.txt').read_text(encoding='latin-1')
    except OSError as exc:
        print(f'MARKS FAIL cannot read log: {exc}')
        return 2
    rows = parse(text)
    missing = run(args[0], rows)
    for name in missing:
        print(f'MARKS MISSING {name}')
    print(f'MARKS {"FAIL" if missing else "PASS"} clicks={len(rows)} marked={len(rows) - len(missing)}')
    return 1 if missing else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
