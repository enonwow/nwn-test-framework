"""A PASS of the tools must mean something was checked: config folder rules, shot and log checks that read nothing,
review gates on the tested module, the module's HAK / TLK list. Run: python -B -m unittest discover tests"""
import contextlib
import hashlib
import io
import json
import shutil
import unittest
from pathlib import Path
from unittest import mock

from . import synth
from .test_build_tools import fake_nim
import analysis_check  # noqa: E402  (synth puts tools/ on sys.path)
import config  # noqa: E402
import log_errors  # noqa: E402
import make_test_mod  # noqa: E402
import result_from_log  # noqa: E402
import review_check  # noqa: E402
import shots_check  # noqa: E402


def run(main, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(['tool', *map(str, args)])
    return code, out.getvalue()


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = synth.tmpdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class ConfigFolders(Tmp):
    # FAILS WHEN: runs_dir or profiles_dir may be a drive root, the same folder, one inside the other, or overlap the
    # game folders (the runner empties folders under them), or a separate layout is refused
    def load(self, **dirs):
        cfg = dict(nwn_root=str(self.tmp / 'game'), nwn_home=str(self.tmp / 'home'), script_compiler='c.exe',
                   test_monitor='primary', qualified_exe_sha256=[], profiles_dir='profiles', runs_dir='runs')
        cfg.update(dirs)
        path = self.tmp / 'nwntf.json'
        path.write_text(json.dumps(cfg), encoding='utf-8')
        return config.load(path)

    def test_folder_rules(self):
        self.load()
        anchor = Path(self.tmp.anchor)
        for dirs, want in ((dict(runs_dir=str(anchor)), 'runs_dir: a drive root'),
                           (dict(runs_dir='same', profiles_dir='same'), 'one inside the other'),
                           (dict(runs_dir='p/runs', profiles_dir='p'), 'one inside the other'),
                           (dict(runs_dir='runs', profiles_dir='runs. '), 'one inside the other'),
                           (dict(profiles_dir=str(self.tmp / 'home' / 'profiles')), 'profiles_dir: overlaps nwn_home'),
                           (dict(runs_dir=str(self.tmp / 'game')), 'runs_dir: overlaps nwn_root'),
                           (dict(profiles_dir=str(self.tmp)), 'profiles_dir: overlaps nwn_home')):
            with self.subTest(dirs=dirs), self.assertRaisesRegex(config.ConfigError, want):
                self.load(**dirs)


class ShotsNothingRead(Tmp):
    # FAILS WHEN: the shot check passes on a log it could not use (wrong prefix, empty log, a pattern matching nothing,
    # frames without shot lines), or a run with bot lines and no shots (smoke) fails
    def check(self, text, *more):
        log = self.tmp / 'log.txt'
        log.write_text(text)
        return run(shots_check.main, self.tmp, log, *more)

    def test_zero_shots(self):
        self.assertEqual(self.check('[t] SMOKE PASS a\n', '--prefix', 'SMOKE'),
                         (0, 'POSTCHECK PASS missing_shots: 0 shots (the bot logged no shot line)\n'))
        code, out = self.check('[t] SMOKE PASS a\n', '--prefix', 'OTHER')
        self.assertEqual((code, 'no line with the prefix OTHER' in out), (1, True), out)
        self.assertEqual(self.check('')[0], 1)
        code, out = self.check('[t] SMOKE PASS a\n', '--prefix', 'SMOKE', '--pattern', r'^NOPE (?P<code>\d+)')
        self.assertEqual((code, 'no line matches the shot pattern' in out), (1, True), out)
        (self.tmp / 'sig_1.png').write_bytes(b'')
        code, out = self.check('[t] SMOKE PASS a\n', '--prefix', 'SMOKE')
        self.assertEqual((code, '1 frame(s) (sig_1.png) but no shot line' in out), (1, True), out)

    def test_dotnet_pattern(self):
        (self.tmp / 'sig_3.png').write_bytes(b'')
        code, out = self.check('[t] SMOKE PASS a\n[t] SNAP 3 here\n', '--prefix', 'SMOKE', '--pattern', r'^SNAP (?<code>\d+)')
        self.assertEqual(code, 0, out)


class LogNothingRead(Tmp):
    # FAILS WHEN: log_errors passes an empty log or a NUL-byte log, misses an error in a UTF-16 log, baselines another
    # kind than missing_resource, or does not baseline an accepted missing resource
    def check(self, data, *more):
        log = self.tmp / 'log.txt'
        log.write_bytes(data)
        return run(log_errors.main, log, *more)

    def test_empty_and_unreadable(self):
        self.assertEqual(self.check(b'')[0], 1)
        self.assertEqual(self.check(b'\r\n  \n')[0], 1)
        code, out = self.check('Script error: x\n'.encode('utf-16-le'))
        self.assertEqual((code, 'unreadable log' in out), (1, True), out)
        code, out = self.check('[t] ok\n[t] Script st_x, OID: 1, ERROR: TOO MANY INSTRUCTIONS\n'.encode('utf-16'))
        self.assertEqual((code, 'LOGERR FAIL 2: too_many_instructions' in out), (1, True), out)
        self.assertEqual(self.check(b'[t] loading module\n')[0], 0)

    def test_baseline(self):
        base = self.tmp / 'base.txt'
        base.write_text('# accepted\nUnable to load texture tx_old\n')
        log = b'[t] Unable to load texture tx_old\n[t] Unable to load texture tx_new\n[t] Script error: tx_old\n'
        code, out = self.check(log, '--baseline', base)
        self.assertEqual(code, 1)
        self.assertEqual([ln for ln in out.splitlines() if ln.startswith('LOGERR FAIL ')],
                         ['LOGERR FAIL 2: missing_resource', 'LOGERR FAIL 3: script_error', 'LOGERR FAIL lines=3 hits=2 baselined=1'])
        self.assertIn('--baseline', run(log_errors.main, '--help')[1])
        self.assertEqual(self.check(log, '--baseline', self.tmp / 'none.txt')[0], 2)


class ResultFile(Tmp):
    # FAILS WHEN: result_from_log writes result.txt by default (it would overwrite the runner's verdict)
    def test_default_out(self):
        log = self.tmp / 'nwclientLog1.txt'
        log.write_text('[t] SMOKE PASS a\n[t] SMOKE SUMMARY 1 checks, 0 FAIL\n')
        (self.tmp / 'result.txt').write_text('RESULT FAIL fails=1\n')
        self.assertEqual(run(result_from_log.main, log, '--prefix', 'SMOKE')[0], 0)
        self.assertEqual((self.tmp / 'result.txt').read_text(), 'RESULT FAIL fails=1\n')
        self.assertEqual((self.tmp / 'bot_result.txt').read_text().splitlines()[-1], 'RESULT PASS checks=1 fail=0')


class ReviewIdentity(Tmp):
    # FAILS WHEN: an analysis or review of a folder without frames passes, the tested module is not taken from the
    # runner's result.txt, a review passes without it, or --module of another build passes
    def setUp(self):
        super().setUp()
        self.mod = self.tmp / 't.mod'
        self.mod.write_bytes(b'MOD')
        self.sha = hashlib.sha256(b'MOD').hexdigest()
        (self.tmp / 'result.txt').write_text(f'RESULT PASS fails=0 prefix=SMOKE module_sha256={self.sha} build=abc\n')
        (self.tmp / 'REVIEW.md').write_text(f'Module sha256: {self.sha}\n\n- sig_1.png: none\n\nVerdict: ACCEPTED\n')
        (self.tmp / 'ANALYSIS.md').write_text('FAIL: none\n\n| frame | shows | verdict |\n|---|---|---|\n| sig_1.png | x | ok |\n')

    def test_zero_frames(self):
        code, out = run(analysis_check.main, self.tmp)
        self.assertEqual((code, 'no frame in the run folder' in out), (1, True), out)
        code, out = run(review_check.main, self.tmp)
        self.assertEqual((code, 'no frame in the run folder' in out), (1, True), out)

    def test_module_from_result(self):
        (self.tmp / 'sig_1.png').write_bytes(b'')
        self.assertEqual(run(review_check.main, self.tmp), (0, 'REVIEW PASS frames=1\n'))
        self.assertEqual(run(analysis_check.main, self.tmp), (0, 'ANALYSIS PASS frames=1 defects=0\n'))
        self.assertEqual(run(review_check.main, self.tmp, '--module', self.mod)[0], 0)
        other = self.tmp / 'o.mod'
        other.write_bytes(b'OTHER')
        code, out = run(review_check.main, self.tmp, '--module', other)
        self.assertEqual((code, 'is not the tested module' in out), (1, True), out)
        (self.tmp / 'result.txt').write_text('RESULT PASS checks=1 fail=0\n')   # result_from_log, not the runner
        for main in (review_check.main, analysis_check.main):
            code, out = run(main, self.tmp)
            self.assertEqual((code, 'no module_sha256' in out), (1, True), out)


class ModuleContent(Tmp):
    # FAILS WHEN: the MAKE PASS line or --content does not name the HAKs and custom TLK the module loads
    def test_haks_and_tlk(self):
        src = synth.make_module(self.tmp)
        bot = self.tmp / 'my_bot.nss'
        bot.write_bytes(b'void main() { }\n')
        (self.tmp / 'nwn_script_comp.exe').write_bytes(b'')
        cfg = synth.write_config(self.tmp, self.tmp / 'nwn_script_comp.exe')
        out = self.tmp / 'out' / 't.mod'
        with mock.patch.object(make_test_mod.subprocess, 'run', side_effect=fake_nim):
            code, text = run(make_test_mod.main, '--module', src, '--bot', bot, '--entry', 'my_bot', '--out', out, '--config', cfg)
        self.assertEqual(code, 0, text)
        self.assertRegex(text, r'^MAKE PASS .* id=[0-9a-f]{12} haks=h1,h2 tlk=-$')
        self.assertEqual(run(make_test_mod.main, '--content', out), (0, 'CONTENT haks=h1,h2 tlk=-\n'))
        ifo = make_test_mod.gff.parse(synth.module_ifo())[1]
        ifo.fields.append(['Mod_CustomTlk', make_test_mod.gff.EXOSTRING, make_test_mod.gff.exostring('mytlk')])
        self.assertEqual(make_test_mod.module_content(ifo), (['h1', 'h2'], 'mytlk'))


if __name__ == '__main__':
    unittest.main()
