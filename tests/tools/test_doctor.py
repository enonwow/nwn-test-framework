"""tools/doctor.py: Python version and bitness, the runner's Python, mcp, volumes, server qualification, hints and
the CD key path. No game is started. Run: python -B -m unittest discover tests"""
import hashlib
import json
import os
import shutil
import sys
import unittest
from unittest import mock

from . import synth
import doctor  # noqa: E402  (synth puts tools/ on sys.path)

SHOWN = [('\\\\.\\DISPLAY1', True, 2560, 1440, 100), ('\\\\.\\DISPLAY7', False, 1920, 1080, 100)]


class Doctor(unittest.TestCase):
    def setUp(self):
        self.tmp = synth.tmpdir()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        exe = self.tmp / 'game' / 'bin' / 'win32' / 'nwmain.exe'
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b'fake exe')
        (self.tmp / 'home').mkdir()
        self.sha = hashlib.sha256(b'fake exe').hexdigest()

    def items(self, server=False, qualified=True, root='game', home='home', volumes=None):
        cfg = {'nwn_root': str(self.tmp / root), 'nwn_home': str(self.tmp / home), 'script_compiler': sys.executable,
               'test_monitor': 'primary', 'qualified_exe_sha256': [self.sha] if qualified else [],
               'profiles_dir': 'profiles', 'runs_dir': 'runs'}
        if server:
            cfg['server'] = {'address': 'h:1', 'logs': [str(self.tmp / 'log.txt')]}
        path = self.tmp / 'nwntf.json'
        path.write_text(json.dumps(cfg), encoding='utf-8')
        with mock.patch.object(doctor, 'answers', return_value=(True, 'ok')), \
                mock.patch.object(doctor, 'monitors', return_value=SHOWN), \
                mock.patch.object(doctor, 'volume', side_effect=volumes or (lambda p: 1)):
            return {item: (verdict, detail) for verdict, item, detail in doctor.items(path)}

    # FAILS WHEN: Python older than 3.10 or a 32-bit Python passes (the injector and the MCP server need both)
    def test_python_version_and_bits(self):
        self.assertEqual('PASS', self.items()['python'][0])
        for patch in (mock.patch.object(sys, 'version_info', (3, 9, 18)), mock.patch.object(sys, 'maxsize', 2 ** 31 - 1)):
            with patch:
                self.assertEqual('FAIL', self.items()['python'][0])

    # FAILS WHEN: a missing mcp package is not reported, or is a FAIL (the command lines work without it)
    def test_mcp_missing_is_warn(self):
        with mock.patch.dict(sys.modules, {'mcp': None}):
            verdict, detail = self.items()['mcp']
        self.assertEqual('WARN', verdict)
        self.assertIn('MCP server will not start', detail)

    # FAILS WHEN: no Python for the runner (no NWNTF_PYTHON, none on PATH) is only a WARN, NWNTF_PYTHON is ignored,
    # or an old runner Python passes
    def test_runner_python(self):
        env = {k: v for k, v in os.environ.items() if k != 'NWNTF_PYTHON'}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(doctor.shutil, 'which', return_value=None):
            self.assertEqual('FAIL', doctor.check_path_python()[0])
        with mock.patch.dict(os.environ, {'NWNTF_PYTHON': 'C:/py/python.exe'}), \
                mock.patch.object(doctor.shutil, 'which', return_value=None), \
                mock.patch.object(doctor, 'answers', return_value=(True, 'ok')) as asked:
            self.assertEqual(('PASS', 'C:/py/python.exe'), doctor.check_path_python())
        self.assertEqual('C:/py/python.exe', asked.call_args.args[0][0])
        with mock.patch.object(doctor, 'answers', return_value=(True, 'is 3.8, want 64-bit 3.10+')):
            self.assertEqual('WARN', doctor.check_path_python()[0])

    # FAILS WHEN: profiles_dir on another volume than nwn_home (hard links fail) gives no WARN
    def test_profiles_volume(self):
        self.assertNotIn('profiles_dir', self.items())
        verdict, detail = self.items(volumes=lambda p: 2 if 'profiles' in str(p) else 1)['profiles_dir']
        self.assertEqual('WARN', verdict)
        self.assertIn('-Hak', detail)

    # FAILS WHEN: a server block with an unqualified game build gives no WARN (server mode presses Play by injection)
    def test_server_needs_qualified_build(self):
        self.assertNotIn('server.qualified', self.items(server=True))
        self.assertNotIn('server.qualified', self.items(qualified=False))
        verdict, detail = self.items(server=True, qualified=False)['server.qualified']
        self.assertEqual('WARN', verdict)
        self.assertIn('data/mod', detail)

    # FAILS WHEN: a wrong nwn_root / nwn_home does not name the usual install folders found on this machine
    def test_install_hints(self):
        found = {'root': [self.tmp / 'Steam NWN'], 'home': [self.tmp / 'Docs NWN']}
        with mock.patch.object(doctor, 'usual_folders', lambda kind: found[kind]):
            got = self.items(root='nogame', home='nohome')
        self.assertIn(json.dumps(str(self.tmp / 'Steam NWN')), got['game_exe'][1])
        self.assertIn(json.dumps(str(self.tmp / 'Docs NWN')), got['nwn_home'][1])
        with mock.patch.object(doctor, 'usual_folders', return_value=[]):
            self.assertIn('none of the usual install folders', self.items(root='nogame')['game_exe'][1])

    # FAILS WHEN: the primary-monitor hint is not a JSON value that can be pasted into nwntf.json
    def test_monitor_hint_is_json(self):
        with mock.patch.object(doctor, 'monitors', return_value=SHOWN):
            detail = doctor.check_monitor('primary')[0][1]
        self.assertIn('"test_monitor": ' + json.dumps('\\\\.\\DISPLAY7'), detail)

    # FAILS WHEN: doctor prints the path of the CD key file
    def test_cdkey_path_not_printed(self):
        key = self.tmp / 'secret place' / 'nwncdkey.ini'
        key.parent.mkdir()
        key.write_text('x')
        for path in (key, self.tmp / 'missing.ini'):
            lines = doctor.check_server({'address': 'h:1', 'logs': [], 'cdkey': str(path)})
            detail = [d for _, item, d in lines if item == 'server.cdkey'][0]
            self.assertNotIn(str(path.parent), detail)
            self.assertTrue(detail.startswith('set'))


if __name__ == '__main__':
    unittest.main()
