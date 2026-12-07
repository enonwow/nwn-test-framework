"""Size gate: every file stays small enough for an agent to read whole. Limits live in tools/limits.json.

Usage: python tools/size_check.py [repo root]
Output: one "SIZE FAIL <file>: <reason>" line per problem, then "SIZE PASS|FAIL files=<n> problems=<n>".
Exit code: 0 = pass, 1 = at least one problem, 2 = usage error or no files checked (a gate that checked nothing
fails). --help prints this text and checks nothing.
"""
import fnmatch
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from repo_files import repo_files  # noqa: E402


def rule_for(name, rules):
    """First rule whose glob matches the path, or the file name when the glob has no folder part."""
    for rule in rules:
        target = name if '/' in rule['glob'] else name.rsplit('/', 1)[-1]
        if fnmatch.fnmatchcase(target, rule['glob']):
            return rule
    return None


def description_of(text):
    """The description field of a SKILL.md front matter block ('' when there is none)."""
    block = re.match(r'---\r?\n(.*?)\r?\n---', text, re.S)
    found = re.search(r'^description:\s*(.*)$', block.group(1), re.M) if block else None
    return found.group(1).strip() if found else ''


def problems(root, limits):
    out = []
    for name in repo_files(root):
        rule = rule_for(name, limits['rules'])
        if not rule:
            continue
        data = (Path(root) / name).read_bytes()
        text = data.decode('utf-8', 'replace')
        lines = text.splitlines()
        if len(lines) > rule.get('lines', 10 ** 9):
            out.append(f"{name}: {len(lines)} lines > {rule['lines']}")
        if len(data) > rule.get('bytes', 10 ** 9):
            out.append(f"{name}: {len(data)} bytes > {rule['bytes']}")
        if name.endswith('.md'):
            body = re.sub(r'\A---\r?\n.*?\r?\n---', '', text, flags=re.S).splitlines()   # front matter: checked below
            longest = max((len(line) for line in body if '](' not in line and '|' not in line), default=0)
            if longest > limits['md_line_length']:
                out.append(f"{name}: line of {longest} chars > {limits['md_line_length']}")
        if name.endswith('/SKILL.md'):
            desc = description_of(text)
            size = 0 if desc[:1] in ('>', '|') else len(desc)   # a wrapped description is not measured: one line only
            if not 0 < size <= limits['skill_description_max']:
                out.append(f"{name}: description {size} chars, want 1..{limits['skill_description_max']}")
    return out


def main(argv):
    if '--help' in argv[1:] or '-h' in argv[1:]:
        print(__doc__.strip())
        return 0
    if len(argv) > 2 or (len(argv) == 2 and argv[1].startswith('-')):
        print(f'SIZE FAIL usage: unknown arguments {argv[1:]} (see --help)')
        return 2
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parents[1]
    limits = json.loads((Path(__file__).resolve().parent / 'limits.json').read_text(encoding='utf-8'))
    if not repo_files(root):   # a gate that checked nothing must not pass (wrong root)
        print(f'SIZE FAIL no files under {root}')
        return 2
    found = problems(root, limits)
    for line in found:
        print('SIZE FAIL ' + line)
    print(f"SIZE {'FAIL' if found else 'PASS'} files={len(repo_files(root))} problems={len(found)}")
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
