"""config, erf, gff, make_test_mod and doctor. Run: python -B -m unittest discover tests"""
import contextlib
import hashlib
import io
import json
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from . import synth
import config  # noqa: E402  (synth puts tools/ on sys.path)
import doctor  # noqa: E402
import erf  # noqa: E402
import gff  # noqa: E402
import make_test_mod  # noqa: E402

GOOD = {'nwn_root': 'C:/Games/NWN', 'nwn_home': 'C:/Games/NWN-home', 'script_compiler': 'comp.exe',
        'test_monitor': 'primary', 'qualified_exe_sha256': ['A' * 64], 'profiles_dir': 'profiles', 'runs_dir': 'runs'}


def quiet(main, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(['tool', *map(str, args)])
    return code, out.getvalue()


class TmpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = synth.tmpdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class Config(TmpCase):
    # FAILS WHEN: a missing file, bad JSON, missing/empty key or bad SHA list loads without an error naming it
    def write(self, data):
        path = self.tmp / 'nwntf.json'
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding='utf-8')
        return path

    def test_errors_name_the_key(self):
        with self.assertRaisesRegex(config.ConfigError, 'config not found'):
            config.load(self.tmp / 'none.json')
        with self.assertRaisesRegex(config.ConfigError, 'not valid JSON'):
            config.load(self.write('{nope'))
        for key in config.KEYS:
            bad = dict(GOOD)
            del bad[key]
            with self.assertRaisesRegex(config.ConfigError, f'key missing: {key}'):
                config.load(self.write(bad))
        with self.assertRaisesRegex(config.ConfigError, 'empty or not a string: nwn_root'):
            config.load(self.write(dict(GOOD, nwn_root=' ')))
        with self.assertRaisesRegex(config.ConfigError, 'invalid: qualified_exe_sha256'):
            config.load(self.write(dict(GOOD, qualified_exe_sha256=['abc'])))
        self.assertEqual(quiet(config.main, '--config', self.tmp / 'none.json')[0], 2)

    def test_valid(self):
        cfg = config.load(self.write(GOOD))
        self.assertEqual(Path(cfg['runs_dir']), (self.tmp / 'runs').resolve())
        self.assertEqual(cfg['qualified_exe_sha256'], ['a' * 64])
        self.assertEqual(config.game_exe(cfg), Path('C:/Games/NWN/bin/win32/nwmain.exe'))
        exe = self.tmp / 'x.exe'
        exe.write_bytes(b'abc')
        self.assertEqual(config.exe_sha256(exe), hashlib.sha256(b'abc').hexdigest())

    # FAILS WHEN: a broken "server" block (runner/run.ps1 -Server) loads without an error naming the key, or a valid
    # one (with or without the optional keys) is refused
    def test_server_block(self):
        srv = {'address': '127.0.0.1:5121', 'logs': ['C:/srv/logs.0/nwserverLog1.txt']}
        full = dict(srv, host_command='hostname', status='st', start='go', stop='halt', ready_regex='Module loaded',
                    ready_timeout=600, module_dir='C:/srv/modules', module_name='test_mod', database_dir='C:/srv/database',
                    password='', character='C:/pc.bic', player_name='bot_1')
        run = dict(srv, start='go', stop='halt', ready_regex='Module loaded')
        for good in (srv, full, dict(run, deploy='copy {mod} x')):
            self.assertIn('server', config.load(self.write(dict(GOOD, server=good))))
        bad = {'address': dict(srv, address='127.0.0.1'), 'logs': dict(srv, logs=[]), 'colour': dict(srv, colour='x'),
               'ready_regex': dict(srv, start='go'), 'ready_timeout': dict(srv, ready_timeout='9'),
               'module_dir': dict(run, module_dir='C:/m'), 'module_name': dict(run, module_dir='m', module_name='a b'),
               'deploy': dict(run, deploy='copy x'), 'password': dict(srv, password='a b'), 'stop': dict(srv, stop=' '), 'player_name': dict(srv, player_name='a b'),
               'block': []}
        for key, block in bad.items():
            with self.assertRaisesRegex(config.ConfigError, f'invalid: server.{key}'):
                config.load(self.write(dict(GOOD, server=block)))
        with self.assertRaisesRegex(config.ConfigError, 'invalid: server.ready_regex: not a regex'):
            config.load(self.write(dict(GOOD, server=dict(srv, ready_regex='('))))

    # FAILS WHEN: a start without stop, a deploy or module copy without start, a ready_regex that matches empty text or
    # uses (?P<..>), or a path with one leading slash is accepted; or a relative path is not taken from the config folder
    def test_server_block_review_gaps(self):
        srv = {'address': '127.0.0.1:5121', 'logs': ['logs/a.txt', 'C:/srv/b.txt']}
        run = dict(srv, start='go', stop='halt', ready_regex='Module loaded')
        bad = {'stop': dict(srv, start='go', ready_regex='M'), 'deploy': dict(srv, deploy='copy {mod} x'),
               'module_dir': dict(srv, module_dir='m', module_name='t'), 'module_name': dict(srv, module_name='t'),
               'logs': dict(srv, logs=['/a']), 'cdkey': dict(srv, cdkey=chr(92) + 'host/k')}
        for key, block in bad.items():
            with self.assertRaisesRegex(config.ConfigError, f'invalid: server.{key}'):
                config.load(self.write(dict(GOOD, server=block)))
        for rx in ('.*', '^', 'a|', '(?P<x>Module)'):
            with self.assertRaisesRegex(config.ConfigError, 'invalid: server.ready_regex'):
                config.load(self.write(dict(GOOD, server=dict(run, ready_regex=rx))))
        got = config.load(self.write(dict(GOOD, server=dict(run, module_dir='mods', module_name='t', cdkey='k.ini',
                                                            database_dir='//host/db', character='pc.bic'))))['server']
        self.assertEqual(got['logs'], [str((self.tmp / 'logs/a.txt').resolve()), 'C:/srv/b.txt'])
        self.assertEqual([got['module_dir'], got['cdkey'], got['character']],
                         [str((self.tmp / n).resolve()) for n in ('mods', 'k.ini', 'pc.bic')])
        self.assertEqual(got['database_dir'], '//host/db')

    # FAILS WHEN: the config printout shows the server password or the CD key file path
    def test_printout_masks_secrets(self):
        srv = {'address': '127.0.0.1:5121', 'logs': ['C:/a.txt'], 'password': 'pw-SECRET', 'cdkey': 'C:/keys/KEYFILE.ini'}
        code, out = quiet(config.main, '--config', self.write(dict(GOOD, server=srv)))
        self.assertEqual(code, 0, out)
        self.assertNotIn('SECRET', out)
        self.assertNotIn('KEYFILE', out)
        self.assertEqual(json.loads(out)['server']['password'], '***')
        self.assertEqual(json.loads(out)['server']['cdkey'], 'set')


class ErfGff(TmpCase):
    # FAILS WHEN: a module written and read back loses or changes a resource or a module.ifo field
    def test_round_trip(self):
        path = synth.make_module(self.tmp)
        mod = erf.read(path)
        self.assertEqual(mod.ftype, b'MOD ')
        raw = mod.find('module', erf.TYPES['ifo'])
        ftype, top = gff.parse(raw)
        self.assertEqual(gff.dump(ftype, top), raw)
        self.assertEqual(gff.get_resref(top, 'Mod_OnClientEntr'), 'orig_enter')
        self.assertEqual(gff.get_string(top, 'Mod_Tag'), 'SYNTH')
        self.assertEqual([gff.get_string(s, 'Mod_Hak') for s in top.field('Mod_HakList')[2]], ['h1', 'h2'])
        self.assertEqual(top.field('Mod_Inner')[2].field('A')[2], (-7).to_bytes(4, 'little', signed=True))
        gff.set_resref(top, 'Mod_OnClientEntr', 'st_boot')
        mod.put('module', erf.TYPES['ifo'], gff.dump(ftype, top))
        mod.put('extra', erf.TYPES['nss'], b'// x')
        mod.drop('orig_enter', erf.TYPES['nss'])
        erf.write(self.tmp / 'b.mod', mod)
        back = erf.read(self.tmp / 'b.mod')
        self.assertEqual([r[:2] for r in back.res], [['module', 2014], ['extra', 2009]])
        self.assertEqual(gff.get_resref(gff.parse(back.find('module', 2014))[1], 'Mod_OnClientEntr'), 'st_boot')

    def test_bad_input(self):
        with self.assertRaises(erf.ErfError):
            erf.parse(b'MOD V9.9' + bytes(200))
        with self.assertRaises(gff.GffError):
            gff.parse(b'IFO V1.0' + bytes(60))


def fake_nim(cmd, **_kw):
    """Stands in for nwn_script_comp: writes <name>.ncs into the -d folder; a source with 'nope' fails."""
    out = Path(cmd[cmd.index('-d') + 1])
    bad = [Path(c) for c in cmd if c.endswith('.nss') and b'nope' in Path(c).read_bytes()]
    for src in (Path(c) for c in cmd if c.endswith('.nss')):
        if src not in bad:
            (out / (src.stem + '.ncs')).write_bytes(b'NCS V1.0' + src.stem.encode())
    return subprocess.CompletedProcess(cmd, 1 if bad else 0, '', ''.join(f'{b.name}: ERROR\n' for b in bad))


class MakeTestMod(TmpCase):
    # FAILS WHEN: the copy is not hooked through st_boot, misses compiled scripts, keeps a failed build, or the source changes
    def build(self, bot_text=b'#include "lib_selftest"\nvoid main() { StDone(); }\n', on_enter='orig_enter', comp='nwn_script_comp.exe',
              runner=fake_nim):
        src = synth.make_module(self.tmp, on_enter)
        bot = self.tmp / 'my_bot.nss'
        bot.write_bytes(bot_text)
        (self.tmp / comp).write_bytes(b'')
        cfg = synth.write_config(self.tmp, self.tmp / comp)
        before = hashlib.sha256(src.read_bytes()).hexdigest()
        out = self.tmp / 'out' / 'test.mod'
        with mock.patch.object(make_test_mod.subprocess, 'run', side_effect=runner):
            code, text = quiet(make_test_mod.main, '--module', src, '--bot', bot, '--entry', 'my_bot', '--out', out, '--config', cfg)
        self.assertEqual(hashlib.sha256(src.read_bytes()).hexdigest(), before)
        return code, text, out

    def test_builds_and_hooks(self):
        code, text, out = self.build()
        self.assertEqual(code, 0, text)
        self.assertIn('MAKE PASS', text)
        self.assertIn('original=orig_enter', text)
        mod = erf.read(out)
        self.assertEqual(gff.get_resref(gff.parse(mod.find('module', 2014))[1], 'Mod_OnClientEntr'), 'st_boot')
        boot = mod.find('st_boot', 2009).decode()
        self.assertLess(boot.index('"orig_enter"'), boot.index('"my_bot"'))
        # FAILS WHEN: st_boot does not log the entry marker before anything else (server mode waits for it)
        bid = (out.parent / 'test.mod.id').read_text(encoding='ascii').strip()
        self.assertRegex(bid, r'^[0-9a-f]{12}$')
        self.assertIn(f'id={bid}', text)
        self.assertLess(boot.index(f'WriteTimestampedLogEntry("NWNTF client entered {bid}")'), boot.index('"orig_enter"'))
        for name in ('st_boot', 'my_bot'):
            self.assertIsNotNone(mod.find(name, 2010), name)
        self.assertIsNone(mod.find('st_core', 2010))   # include-only files are not compiled
        for name in ('lib_selftest', 'st_core', 'st_shot', 'my_bot', 'orig_enter'):
            self.assertIsNotNone(mod.find(name, 2009), name)

    def test_no_original_handler(self):
        code, text, out = self.build(on_enter='')
        self.assertEqual(code, 0, text)
        self.assertEqual(erf.read(out).find('st_boot', 2009).decode().count('ExecuteScript'), 1)

    # FAILS WHEN: two test copies made from other bot sources get the same build id (a server running the old copy
    # would pass as the new one), the same sources get another id, or a failed build leaves an old <out>.id behind
    def test_build_id_per_build(self):
        ids = []
        for text in (b'void main() { }\n', b'void main() { }\n', b'void main() { int i; }\n'):
            code, out_text, out = self.build(bot_text=text)
            self.assertEqual(code, 0, out_text)
            ids.append(Path(str(out) + '.id').read_text(encoding='ascii').strip())
        self.assertEqual(ids[0], ids[1])
        self.assertNotEqual(ids[1], ids[2])
        code, _, out = self.build(bot_text=b'void main() { nope; }\n')
        self.assertEqual(code, 1)
        self.assertFalse(Path(str(out) + '.id').exists())

    def test_compile_error_fails(self):
        code, text, out = self.build(bot_text=b'void main() { nope; }\n')
        self.assertEqual(code, 1)
        self.assertIn('my_bot.nss: ERROR', text)
        self.assertFalse(out.exists())

    # FAILS WHEN: a module script named like a framework library, the bot or st_boot is silently replaced,
    # or a module that already is a test copy is built again
    def test_name_collision_refused(self):
        for taken in ('st_core', 'my_bot'):
            code, text, out = self.build(on_enter=taken)
            self.assertEqual(code, 1, text)
            self.assertIn(f'the module already has a script named {taken}', text)
            self.assertFalse(out.exists())
        code, text, _ = self.build(on_enter='st_boot')
        self.assertEqual(code, 1, text)
        self.assertIn('already a test copy', text)

    def test_mg_report(self):
        def fake_mg(cmd, **kw):
            self.assertEqual(cmd[1:3], ['--json', 'compile'])
            self.assertIn('NWN_ROOT', kw['env'])
            return subprocess.CompletedProcess(cmd, 0, json.dumps({'failed': 1, 'errors': ['my_bot.nss(1): ERROR']}), '')
        code, text, out = self.build(comp='mg.exe', runner=fake_mg)
        self.assertEqual(code, 1)
        self.assertIn('my_bot.nss(1): ERROR', text)

    def test_usage(self):
        self.assertEqual(quiet(make_test_mod.main)[0], 2)
        src = synth.make_module(self.tmp)
        self.assertEqual(quiet(make_test_mod.main, '--module', src, '--bot', src, '--entry', 'x', '--out', src)[0], 2)


class Doctor(TmpCase):
    # FAILS WHEN: a missing config or test monitor passes, or a primary test monitor gives no WARN
    def test_missing_config_fails(self):
        with mock.patch.object(doctor, 'answers', return_value=(True, '5.1.0')):
            code, out = quiet(doctor.main, '--config', self.tmp / 'none.json')
        self.assertEqual(code, 1)
        self.assertIn('DOCTOR FAIL config: config not found', out)
        self.assertRegex(out.splitlines()[-1], r'^DOCTOR FAIL pass=\d+ warn=\d+ fail=1$')

    def test_monitor(self):
        shown = [('\\\\.\\DISPLAY1', True, 2560, 1440, 100), ('\\\\.\\DISPLAY2', False, 1920, 1080, 100),
                 ('\\\\.\\DISPLAY3', False, 1280, 720, 150)]
        with mock.patch.object(doctor, 'monitors', return_value=shown):
            self.assertEqual([v for v, _ in doctor.check_monitor('primary')], ['WARN'])
            self.assertEqual([v for v, _ in doctor.check_monitor('\\\\.\\DISPLAY2')], ['PASS'])
            self.assertEqual([v for v, _ in doctor.check_monitor('\\\\.\\DISPLAY9')], ['FAIL'])
            # FAILS WHEN: a scaled or too small test monitor gives no WARN
            lines = doctor.check_monitor('\\\\.\\DISPLAY3')
        self.assertEqual([v for v, _ in lines], ['PASS', 'WARN', 'WARN'])
        self.assertIn('display scale 150%', lines[1][1])
        self.assertIn('1280x720 px is smaller', lines[2][1])

    # FAILS WHEN: a PATH python without psutil/Pillow gives no WARN, or no python (none on PATH, no NWNTF_PYTHON) no FAIL
    def test_path_python(self):
        with mock.patch.object(doctor.shutil, 'which', return_value=None), mock.patch.dict(doctor.os.environ, {'NWNTF_PYTHON': ''}):
            self.assertEqual(doctor.check_path_python()[0], 'FAIL')
        with mock.patch.object(doctor.shutil, 'which', return_value='py.exe'), \
                mock.patch.object(doctor, 'answers', return_value=(True, "ModuleNotFoundError: No module named 'psutil'")):
            self.assertIn('lacks psutil or Pillow', doctor.check_path_python()[1])
        with mock.patch.object(doctor.shutil, 'which', return_value='py.exe'), \
                mock.patch.object(doctor, 'answers', return_value=(True, 'ok')):
            self.assertEqual(doctor.check_path_python()[0], 'PASS')

    # FAILS WHEN: a server command that is not found, a missing module/database folder or character passes, or a log
    # that is not there yet (the server makes it at its first start) fails instead of WARN
    def test_server_block(self):
        (self.tmp / 'logs.txt').write_text('x')
        srv = {'address': 'h:1', 'logs': [str(self.tmp / 'logs.txt'), str(self.tmp / 'later.txt')], 'start': 'cmd /c start.cmd',
               'stop': '"C:/no/such/stop.exe" --now', 'module_dir': str(self.tmp), 'database_dir': str(self.tmp / 'nodb'),
               'character': str(self.tmp / 'pc.bic'), 'cdkey': str(self.tmp / 'logs.txt')}
        got = {(item, verdict) for verdict, item, _ in doctor.check_server(srv)}
        self.assertEqual({('server.start', 'PASS'), ('server.stop', 'FAIL'), ('server.module_dir', 'PASS'),
                          ('server.database_dir', 'FAIL'), ('server.character', 'FAIL'), ('server.cdkey', 'PASS'), ('server.logs', 'PASS'),
                          ('server.logs', 'WARN'), ('server.status', 'WARN')}, got)

    # FAILS WHEN: a deploy or other command line that starts with a cmd.exe built-in (copy, move, del) FAILs as not found
    def test_server_cmd_builtins(self):
        srv = {'address': 'h:1', 'logs': [], 'status': 'exit /b 1', 'deploy': 'copy /y "{mod}" x.mod', 'stop': 'del x.pid',
               'start': 'move a b'}
        got = {(item, verdict) for verdict, item, _ in doctor.check_server(srv)}
        self.assertEqual({('server.status', 'PASS'), ('server.deploy', 'PASS'), ('server.stop', 'PASS'), ('server.start', 'PASS')}, got)
