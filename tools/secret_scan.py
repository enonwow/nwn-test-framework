"""Push gate: no secrets, no machine or account details, no non-English leftovers, no user-input APIs.

Usage: python tools/secret_scan.py [repo root] [--deny <file>]
  --deny  a private list kept OUTSIDE this repository, one case-insensitive term per line ('#' = comment).
Output: "SCAN FAIL <file>:<line>: <rule>" per finding (the matched text is never printed),
        then "SCAN PASS|FAIL files=<n> findings=<n>". Exit code: 0 = pass, 1 = findings, 2 = usage error or no files
        scanned (a gate that scanned nothing fails). --help prints this text and scans nothing.
A line that must keep a match carries the marker "scan-ok: <reason>" (code and docs only, never for secrets).
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from repo_files import repo_files  # noqa: E402

TEXT = {'.md', '.py', '.ps1', '.nss', '.json', '.toml', '.yml', '.yaml', '.txt', '.ini', '.tml', '.cfg', '.gitignore', ''}
CODE = {'.py', '.ps1', '.nss', '.cs'}
BAD_NAMES = ('nwncdkey.ini', 'cdkey.ini', 'cryptographic_secret', '.env')
OCTET = r'(?:25[0-5]|2[0-4]\d|1?\d?\d)'

RULES = [
    ('private_key', r'-----BEGIN [A-Z ]*PRIVATE KEY-----'),
    ('token', r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|glpat-[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16})'),
    ('webhook', r'discord(?:app)?\.com/api/webhooks/\d+'),
    ('credential', r'(?i)\b(?:password|passwd|secret|token|api[_-]?key)\b\s*[=:]\s*["\'][^"\'\s]{8,}["\']'),
    ('account_path', r'(?i)\b[a-z]:[\\/]+users[\\/]+(?![<$%{]|public\b|default\b)[^\\/\s"\'`]+'),
    ('account_path', r'/home/(?![<$]|user\b)\w+|/mnt/[a-z]/Users/'),
    ('cd_key', r'\b[A-Z0-9]{5}(?:-[A-Z0-9]{5}){4,7}\b'),
    ('email', r'\b[\w.+-]+@(?!example\.|users\.noreply\.)[\w-]+(?:\.[\w-]+)+\b'),
    ('ip_address', rf'(?<![\d.]){OCTET}(?:\.{OCTET}){{3}}(?![\d.])'),
]
SAFE_IPS = {'127.0.0.1', '0.0.0.0'}
# built from parts so that this file does not match its own rule
INPUT_APIS = [a + b for a, b in (('Send', 'Input'), ('SetCursor', 'Pos'), ('mouse_', 'event'), ('keybd_', 'event'),
                                 ('SetForeground', 'Window'), ('Post', 'Message'), ('Send', 'Message'))]
MARKER = 'scan-' + 'ok:'


def load_deny(path):
    lines = Path(path).read_text(encoding='utf-8').splitlines()
    return [t.strip().lower() for t in lines if t.strip() and not t.lstrip().startswith('#')]


def scan_line(line, is_code, deny):
    hits = [name for name, rx in RULES
            if any(m.group(0) not in SAFE_IPS for m in re.finditer(rx, line))]
    low = line.lower()
    hits += ['deny_list' for term in deny if term in low]
    if MARKER in line:      # the marker never excuses a secret or a private term
        return [h for h in hits if h in ('private_key', 'token', 'webhook', 'credential', 'cd_key', 'deny_list')]
    if any(ord(c) > 126 for c in line):
        hits.append('non_ascii')
    if is_code and any(api in line for api in INPUT_APIS):
        hits.append('user_input_api')
    return hits


def scan_file(root, name, deny):
    path = Path(root) / name
    if path.name.lower() in BAD_NAMES:
        return [(0, 'forbidden_file')]
    data = path.read_bytes()
    if path.suffix.lower() in TEXT and b'\0' not in data:
        lines, is_code = data.decode('utf-8', 'replace').splitlines(), path.suffix.lower() in CODE
    else:       # binary: printable runs, read as single-byte and as UTF-16
        runs = re.findall(rb'[\x20-\x7e]{6,}', data) + re.findall(rb'(?:[\x20-\x7e]\x00){6,}', data)
        lines, is_code = [r.replace(b'\0', b'').decode('ascii') for r in runs], False
    return [(i, hit) for i, line in enumerate(lines, 1) for hit in scan_line(line, is_code, deny)]


def main(argv):
    args = argv[1:]
    if '--help' in args or '-h' in args:
        print(__doc__.strip())
        return 0
    deny = []
    if '--deny' in args:
        at = args.index('--deny')
        if at + 1 >= len(args) or not Path(args[at + 1]).is_file():
            print('SCAN FAIL usage: --deny needs an existing file (see --help)')
            return 2
        deny = load_deny(args[at + 1])
        del args[at:at + 2]
    if len(args) > 1 or (args and args[0].startswith('-')):
        print(f'SCAN FAIL usage: unknown arguments {args} (see --help)')
        return 2
    root = Path(args[0]) if args else Path(__file__).resolve().parents[1]
    files = repo_files(root)
    if not files:   # a gate that scanned nothing must not pass (wrong root)
        print(f'SCAN FAIL no files under {root}')
        return 2
    findings = [(name, line, rule) for name in files for line, rule in scan_file(root, name, deny)]
    for name, line, rule in findings:
        print(f'SCAN FAIL {name}:{line}: {rule}')
    print(f"SCAN {'FAIL' if findings else 'PASS'} files={len(files)} findings={len(findings)}")
    return 1 if findings else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
