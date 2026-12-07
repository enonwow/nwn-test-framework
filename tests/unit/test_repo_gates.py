"""Both push gates must reject a planted problem before their PASS counts. Run: python -m unittest discover tests"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import repo_files  # noqa: E402
import secret_scan  # noqa: E402
import size_check  # noqa: E402

LIMITS = json.loads((ROOT / 'tools/limits.json').read_text(encoding='utf-8'))


def tree(files):
    """A throwaway folder (not a git repo, so the gates walk it) holding the given files."""
    root = Path(tempfile.mkdtemp())
    for name, body in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body if isinstance(body, bytes) else body.encode('utf-8'))
    return root


def rules_hit(files, deny=()):
    root = tree(files)
    return {rule for name in files for _, rule in secret_scan.scan_file(root, name, list(deny))}


class SecretScan(unittest.TestCase):
    # FAILS WHEN: a planted secret, account path, private term or input API passes the scan
    def test_rejects_planted_text(self):
        planted = {
            'token': 'key = gh' + 'p_' + 'a' * 36,
            'credential': 'pass' + 'word = "hunter2hunter2"',
            'account_path': 'C:' + '\\Users\\' + 'someone\\Documents',
            'email': 'write to someone' + '@' + 'mail.org',
            'ip_address': 'server 192.' + '168.1.20',
            'non_ascii': 'caf\u00e9',
            'webhook': 'https://discord' + '.com/api/webhooks/123456/abc',
            'private_key': '-----BEGIN RSA ' + 'PRIVATE KEY-----',
        }
        for rule, line in planted.items():
            self.assertIn(rule, rules_hit({'notes.md': line}), rule)

    def test_rejects_input_api_in_code_only(self):
        line = 'user32.Send' + 'Input(1, x, 40)'
        self.assertIn('user_input_api', rules_hit({'a.py': line}))
        self.assertNotIn('user_input_api', rules_hit({'a.md': line}))

    def test_deny_list_in_text_and_binary(self):
        self.assertEqual({'deny_list'}, rules_hit({'a.md': 'the Hidden Realm module'}, deny=['hidden realm']))
        blob = b'\x00\x01' + 'Hidden Realm'.encode('utf-16-le') + b'\xff\x00'
        self.assertEqual({'deny_list'}, rules_hit({'testbed.mod': blob}, deny=['hidden realm']))

    def test_forbidden_file_name(self):
        self.assertEqual({'forbidden_file'}, rules_hit({'profile/cdkey.ini': 'x'}))

    def test_marker_excuses_paths_but_never_secrets(self):
        ok = 'scan-' + 'ok: example'
        self.assertEqual(set(), rules_hit({'a.md': 'C:' + '\\Users\\' + 'someone  ' + ok}))
        self.assertEqual({'token'}, rules_hit({'a.md': 'gh' + 'p_' + 'a' * 36 + '  ' + ok}))

    def test_accepts_clean_text(self):
        clean = 'Set nwn_root to C:\\Games\\NWN. Version 8193.37, see 127.0.0.1 and user@example.com.'
        self.assertEqual(set(), rules_hit({'a.md': clean}))


class SizeCheck(unittest.TestCase):
    # FAILS WHEN: an oversized skill, a long line or a missing description passes the size gate
    def test_rejects_big_skill_and_long_line(self):
        skill = '---\nname: x\ndescription: short\n---\n' + 'line\n' * 120
        found = ' '.join(size_check.problems(tree({'skills/x/SKILL.md': skill, 'docs/A.md': 'w' * 200}), LIMITS))
        self.assertIn('lines > 100', found)
        self.assertIn('line of 200 chars', found)

    def test_rejects_missing_or_long_description(self):
        for desc in ('', 'd' * 600, '>' + chr(10) + '  wrapped'):
            body = f'---\nname: x\ndescription: {desc}\n---\nbody\n'
            self.assertTrue(size_check.problems(tree({'skills/x/SKILL.md': body}), LIMITS), desc[:5])

    def test_accepts_small_files(self):
        skill = '---\nname: x\ndescription: Use when testing.\n---\nbody\n'
        self.assertEqual([], size_check.problems(tree({'skills/x/SKILL.md': skill, 'tools/a.py': 'x = 1\n'}), LIMITS))

    # FAILS WHEN: a gate that scanned no file passes
    def test_gate_that_scanned_nothing_fails(self):
        for gate in (secret_scan, size_check):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(2, gate.main(['x', str(tree({}))]), gate.__name__)

    # FAILS WHEN: --help scans instead of printing a short usage with exit 0, or a bad argument (--deny without a
    # file, an unknown switch) gives a traceback or a scan instead of a usage error
    def test_help_and_usage(self):
        for gate in (secret_scan, size_check, repo_files):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(0, gate.main(['x', '--help']), gate.__name__)
            self.assertLessEqual(len(out.getvalue().splitlines()), 20, gate.__name__)
            self.assertIn('Usage:', out.getvalue(), gate.__name__)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(2, gate.main(['x', '--bogus']), gate.__name__)
        for args in (['--deny'], ['--deny', str(ROOT / 'no-such-deny-list.txt')]):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(2, secret_scan.main(['x', *args]))
            self.assertIn('usage', out.getvalue())


if __name__ == '__main__':
    unittest.main()
