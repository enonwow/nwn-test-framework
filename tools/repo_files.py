"""Files of the repository that the gates look at: tracked and untracked-but-not-ignored (git), else a plain walk."""
import subprocess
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
