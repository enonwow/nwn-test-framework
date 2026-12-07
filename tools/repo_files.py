"""Files of the repository that the gates look at: tracked and untracked-but-not-ignored (git), else a plain walk.

Usage: python tools/repo_files.py [repo root]   (default: this clone)
Prints one path per line (relative, forward slashes). Exit code: 0 = files found, 2 = none or usage error.
Library: repo_files(root) -> sorted list of relative paths; used by size_check.py and secret_scan.py.
"""
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {'.git', 'runs', '__pycache__'}


def repo_files(root):
    root = Path(root)
    try:
        out = subprocess.run(['git', '-C', str(root), 'ls-files', '-co', '--exclude-standard', '-z'],
                             capture_output=True, check=True).stdout.decode('utf-8')
        names = [n for n in out.split('\0') if n]
    except (OSError, subprocess.CalledProcessError):
        names = [p.relative_to(root).as_posix() for p in root.rglob('*')
                 if p.is_file() and not SKIP_DIRS & set(p.relative_to(root).parts)]
    return sorted(n for n in names if (root / n).is_file())


def main(argv):
    if '--help' in argv[1:] or '-h' in argv[1:]:
        print(__doc__.strip())
        return 0
    if len(argv) > 2 or (len(argv) == 2 and argv[1].startswith('-')):
        print(f'unknown arguments {argv[1:]} (see --help)')
        return 2
    names = repo_files(argv[1] if len(argv) > 1 else Path(__file__).resolve().parents[1])
    print(*names, sep='\n')
    return 0 if names else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
