"""tools/qualify.py with build, run and result stubbed (no game). Run: python -B -m unittest discover tests"""
import contextlib
import hashlib
import io
import json
import shutil
import subprocess
import unittest
from unittest import mock

from . import synth
import qualify  # noqa: E402  (synth puts tools/ on sys.path)

EXE = b'fake game exe'
SHA = hashlib.sha256(EXE).hexdigest()
OTHER = 'b' * 64


class Qualify(unittest.TestCase):
    def setUp(self):
        self.tmp = synth.tmpdir()
        exe = self.tmp / 'game' / 'bin' / 'win32' / 'nwmain.exe'
        exe.parent.mkdir(parents=True)
        exe.write_bytes(EXE)
        self.mod = self.tmp / 'src.mod'
        self.mod.write_bytes(b'MOD ')
        self.cfg = self.tmp / 'nwntf.json'
        self.calls = []

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_cfg(self, shas):
        data = {'nwn_root': str(self.tmp / 'game'), 'nwn_home': 'H', 'script_compiler': 'comp.exe',
                'test_monitor': 'primary', 'qualified_exe_sha256': shas, 'profiles_dir': 'profiles', 'runs_dir': 'runs',
                'extra_key': 'kept'}
        self.cfg.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
        return self.cfg.read_bytes()

    def go(self, build=0, run=0, result=0, module=None):
        def fake(cmd, capture_output, text, env):
            self.calls.append((cmd, env))
            name = cmd[2] if cmd[0] != 'powershell' else 'run.ps1'
            code = build if name.endswith('make_test_mod.py') else run if name == 'run.ps1' else result
            return subprocess.CompletedProcess(cmd, code, 'RESULT FAIL checks=6 fail=1\n' if code else 'ok\n', '')
        out = io.StringIO()
        with mock.patch.object(qualify.config, 'default_path', return_value=self.cfg), \
                mock.patch.object(qualify.subprocess, 'run', side_effect=fake), contextlib.redirect_stdout(out):
            code = qualify.main(['qualify', '--module', *(module or [str(self.mod)])])
        return code, out.getvalue()

    # FAILS WHEN: a listed build is run again or not reported as already listed
    def test_already_listed(self):
        before = self.write_cfg([SHA.upper()])
        code, out = self.go()
        self.assertEqual((code, self.calls), (0, []))
        self.assertIn('QUALIFY PASS already listed', out)
        self.assertEqual(self.cfg.read_bytes(), before)

    # FAILS WHEN: a passing run does not append the sha, drops another key or entry, or runs without the one-run override
    def test_pass_appends_sha(self):
        self.write_cfg([OTHER])
        code, out = self.go()
        self.assertEqual(code, 0, out)
        self.assertIn(f'QUALIFY PASS added {SHA}', out)
        data = json.loads(self.cfg.read_text(encoding='utf-8'))
        self.assertEqual(data['qualified_exe_sha256'], [OTHER, SHA])
        self.assertEqual(data['extra_key'], 'kept')
        self.assertEqual(list(data)[0], 'nwn_root')
        run_cmd, run_env = [c for c in self.calls if c[0][0] == 'powershell'][0]
        self.assertEqual(run_env.get('NWNTF_QUALIFY_RUN'), '1')
        self.assertIn('sdl', run_cmd)

    # FAILS WHEN: a failing build or run still touches the config or exits 0
    def test_run_fails_config_untouched(self):
        for kw in ({'build': 1}, {'run': 1}):
            before = self.write_cfg([])
            code, out = self.go(**kw)
            self.assertEqual(code, 1, kw)
            self.assertIn('QUALIFY FAIL', out)
            self.assertEqual(self.cfg.read_bytes(), before, kw)

    # FAILS WHEN: a bot result with a FAIL line still qualifies the build
    def test_result_fail_config_untouched(self):
        before = self.write_cfg([])
        code, out = self.go(result=1)
        self.assertEqual(code, 1)
        self.assertIn('QUALIFY FAIL bot result: RESULT FAIL', out)
        self.assertEqual(self.cfg.read_bytes(), before)

    # FAILS WHEN: a missing --module is not a usage error, or the message does not say what a stock module is and
    # where the game keeps them
    def test_usage(self):
        self.write_cfg([])
        (self.tmp / 'game' / 'data' / 'mod').mkdir(parents=True)
        (self.tmp / 'game' / 'data' / 'mod' / 'Stock One.mod').write_bytes(b'MOD ')
        for args in ([], ['--module'], ['--module', str(self.tmp / 'none.mod')]):
            with contextlib.redirect_stdout(io.StringIO()) as out,                     mock.patch.object(qualify.config, 'default_path', return_value=self.cfg):
                self.assertEqual(qualify.main(['qualify', *args]), 2, args)
            self.assertIn('<nwn_root>/data/mod/', out.getvalue())
            self.assertIn('Stock One.mod', out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(qualify.main(['qualify', '--help']), 0)
        self.assertIn('data/mod', out.getvalue())

    # FAILS WHEN: a module path with spaces (stock modules have them) is refused, quoted (one word) or not (split)
    def test_module_path_with_spaces(self):
        spaced = self.tmp / 'data mod' / 'Contest Of Champions.mod'
        spaced.parent.mkdir()
        spaced.write_bytes(b'MOD ')
        for module in ([str(spaced)], str(spaced).split(' ')):
            self.write_cfg([])
            self.calls = []
            code, out = self.go(module=module)
            self.assertEqual(code, 0, out)
            build = self.calls[0][0]
            self.assertEqual(str(spaced), str(build[build.index('--module') + 1]))


if __name__ == '__main__':
    unittest.main()
