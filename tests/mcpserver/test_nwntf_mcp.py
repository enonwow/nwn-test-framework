"""MCP server without the game: names, arguments, run states from files and the verdict.
Run: python -B -m unittest discover tests"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'mcp_server'))
try:
    import nwntf_mcp
except ImportError:   # the mcp package is not installed
    nwntf_mcp = None


@unittest.skipIf(nwntf_mcp is None, 'mcp package not installed')
class Server(unittest.TestCase):
    def setUp(self):
        self.runs = Path(tempfile.mkdtemp())
        self.mod = self.runs / 'mods' / 'x.mod'
        self.mod.parent.mkdir()
        self.mod.write_bytes(b'MOD ')
        self.old, self.old_home = nwntf_mcp._runs, nwntf_mcp._home
        nwntf_mcp._runs = lambda: self.runs
        nwntf_mcp._home = lambda: nwntf_mcp.ROOT

    def tearDown(self):
        nwntf_mcp._runs, nwntf_mcp._home = self.old, self.old_home
        shutil.rmtree(self.runs, ignore_errors=True)

    def runner_files(self, log, result=None, name='r'):
        """What the runner itself leaves in its run folder: runner.log (last line RUNNER EXIT <code>) and result.txt."""
        (self.runs / name).mkdir(exist_ok=True)
        (self.runs / name / '.nwntf-run').write_text('x')
        (self.runs / name / 'runner.log').write_text(log, encoding='utf-8')
        if result is not None:
            (self.runs / name / 'result.txt').write_text(result, encoding='utf-8')

    def record(self, pid, created, name='r'):
        (self.runs / f'{name}.mcp.json').write_text(json.dumps({'pid': pid, 'created': created}), encoding='utf-8')

    def start(self, name='r2', **kw):
        """run_start with the runner process faked as this test process (alive)."""
        with mock.patch.object(nwntf_mcp.subprocess, 'Popen') as popen, mock.patch.object(nwntf_mcp, '_job'), \
                mock.patch.object(nwntf_mcp.threading, 'Thread') as thread:
            popen.return_value.pid = os.getpid()
            text = nwntf_mcp.run_start(name, str(self.mod), **kw)
        if thread.called:
            thread.call_args.kwargs['args'][3].close()
        return text, popen

    # FAILS WHEN: a name with a path part reaches the file system
    def test_rejects_paths_as_names(self):
        for bad in ('..', '../x', 'a/b', 'C:\\x', ''):
            for call in (lambda: nwntf_mcp.run_frames(bad), lambda: nwntf_mcp.run_frame('r', bad),
                         lambda: nwntf_mcp.run_status(bad)):
                with self.assertRaises(nwntf_mcp.ToolError):
                    call()

    # FAILS WHEN: a server without a configured clone runs a tool instead of saying how to set it up
    def test_no_clone_is_explained(self):
        old, nwntf_mcp.ROOT, nwntf_mcp._home = nwntf_mcp.ROOT, self.runs, self.old_home
        try:
            with self.assertRaises(nwntf_mcp.ToolError) as caught:
                nwntf_mcp.doctor()
        finally:
            nwntf_mcp.ROOT = old
        self.assertIn('NWNTF_HOME', str(caught.exception))

    # FAILS WHEN: the verdict is not the runner's own: last runner.log line RUNNER EXIT <code> and result.txt's first line
    def test_verdict_from_runner_files(self):
        (self.runs / 'r').mkdir()
        (self.runs / 'r' / 'sig_1.png').write_bytes(b'')
        self.runner_files('finished done=True\nRUNNER EXIT 0\n', 'RESULT PASS checks=3 fail=0\n')
        text = nwntf_mcp.run_status('r')
        self.assertTrue(text.startswith('RUN FINISHED'), text)
        self.assertIn('frames: sig_1.png', text)
        self.assertEqual('VERDICT PASS', text.splitlines()[-1])
        for log, result in (('RUNNER EXIT 1\n', 'RESULT PASS checks=3 fail=0\n'),
                            ('RUNNER EXIT 0\n', 'RESULT FAIL checks=3 fail=1\nFAIL bot_checks: 1\n'),
                            ('RUNNER EXIT 0\n', None)):
            (self.runs / 'r' / 'result.txt').unlink(missing_ok=True)
            self.runner_files(log, result)
            self.assertEqual('VERDICT FAIL', nwntf_mcp.run_status('r').splitlines()[-1], (log, result))

    # FAILS WHEN: a run whose runner is gone without an exit line stays RUNNING forever (also after a server restart),
    # a live runner is not RUNNING, or a dead run's name cannot be started again
    def test_running_dead_and_restart(self):
        self.assertTrue(nwntf_mcp.run_status('r').startswith('RUN UNKNOWN'))
        self.runner_files('client started\n')
        me = nwntf_mcp.psutil.Process(os.getpid())
        self.record(os.getpid(), me.create_time())
        self.assertTrue(nwntf_mcp.run_status('r').startswith('RUN RUNNING'))
        self.assertTrue(self.start('r')[0].startswith('RUN BUSY'))
        self.record(os.getpid(), me.create_time() - 100)   # the pid now belongs to another process
        self.assertTrue(nwntf_mcp.run_status('r').startswith('RUN DEAD'))
        ended = subprocess.Popen([sys.executable, '-c', 'pass'])
        ended.wait()
        self.record(ended.pid, 1.0)
        self.assertTrue(nwntf_mcp.run_status('r').startswith('RUN DEAD'))
        text, _ = self.start('r')
        self.assertTrue(text.startswith('RUN STARTED'), text)
        self.assertFalse((self.runs / 'r' / 'runner.log').exists())   # an old exit line cannot finish the new run

    # FAILS WHEN: runner.log as the runner writes it (UTF-8 BOM, CRLF) does not finish the run, or a runner that died
    # before its run folder was ready (no runner.log) is not DEAD with its console (.mcp.log) lines
    def test_runner_log_bom_crlf_and_early_death(self):
        (self.runs / 'r').mkdir()
        (self.runs / 'r' / 'runner.log').write_bytes(b'\xef\xbb\xbfgame exe sha256 x\r\nout y\r\nRUNNER EXIT 0\r\n')
        (self.runs / 'r' / 'result.txt').write_bytes(b'RESULT PASS fails=0 prefix=X module_sha256=- build=-\r\n')
        self.assertEqual('VERDICT PASS', nwntf_mcp.run_status('r').splitlines()[-1])
        ended = subprocess.Popen([sys.executable, '-c', 'pass'])
        ended.wait()
        self.record(ended.pid, 1.0, 'early')
        (self.runs / 'early.mcp.log').write_text('no build id in x.mod.id: build the test module\n', encoding='utf-8')
        text = nwntf_mcp.run_status('early')
        self.assertTrue(text.startswith('RUN DEAD'), text)
        self.assertIn('no build id in x.mod.id', text)

    # FAILS WHEN: run_start deletes files in a folder the runner would refuse (non-empty, no .nwntf-run marker), so an
    # old folder loses its evidence; or a marked run folder keeps an old RUNNER EXIT line
    def test_unmarked_folder_untouched(self):
        self.runner_files('RUNNER EXIT 0\n', 'RESULT PASS\n', name='old')
        (self.runs / 'old' / '.nwntf-run').unlink()   # a folder of an older runner, or of anything else
        with self.assertRaises(nwntf_mcp.ToolError) as caught:
            self.start('old')
        self.assertIn('.nwntf-run', str(caught.exception))
        self.assertTrue((self.runs / 'old' / 'runner.log').is_file())
        (self.runs / 'old' / '.nwntf-run').write_text('x')
        self.assertTrue(self.start('old')[0].startswith('RUN STARTED'))
        self.assertFalse((self.runs / 'old' / 'runner.log').exists())

    # FAILS WHEN: the default timeout is passed as -Timeout (the runner then waits 300 s for the first code, not 120)
    # or a given one is not
    def test_timeout_passed_only_when_given(self):
        cmd = self.start('t1')[1].call_args.args[0]
        self.assertNotIn('-Timeout', cmd)
        cmd = self.start('t2', timeout=90)[1].call_args.args[0]
        self.assertEqual('90', cmd[cmd.index('-Timeout') + 1])

    # FAILS WHEN: run names mods/qualify or a relative or missing mod path are accepted
    def test_reserved_names_and_paths(self):
        for bad in ('mods', 'MODS', 'qualify'):
            with self.assertRaises(nwntf_mcp.ToolError):
                nwntf_mcp.run_start(bad, str(self.mod))
        with self.assertRaises(nwntf_mcp.ToolError) as caught:
            nwntf_mcp.run_start('r', 'x.mod')
        self.assertIn('absolute path', str(caught.exception))
        with self.assertRaises(nwntf_mcp.ToolError):
            nwntf_mcp.run_start('r', str(self.runs / 'none.mod'))
        for module, bots in (('src.mod', [str(self.runs / 'b.nss')]), (str(self.runs / 'src.mod'), ['b.nss'])):
            with self.assertRaises(nwntf_mcp.ToolError):
                nwntf_mcp.build_test_module(module, bots, 'b', 'm')

    # FAILS WHEN: the runner does not get NWNTF_PYTHON, its run folder, the run name as default profile, or -Server
    def test_runner_command(self):
        for name, kw in (('s1', {'server': True}), ('s2', {}), ('s3', {'profile': 'p9'})):
            text, popen = self.start(name, **kw)
            cmd = popen.call_args.args[0]
            self.assertEqual(sys.executable, popen.call_args.kwargs['env']['NWNTF_PYTHON'])
            self.assertIn(str(self.runs / name), cmd)
            self.assertEqual(kw.get('profile', name), cmd[cmd.index('-Profile') + 1], name)
            self.assertEqual(kw.get('server', False), '-Server' in cmd, name)

    # FAILS WHEN: extra_args can override -Out / -Profile / -Mod / -Module / -ShotPattern or pass an unknown switch,
    # or a relative -Hak path is passed on unresolved
    def test_extra_args(self):
        for bad in (['-ShotPattern', 'x'], ['-Out', 'C:\\'], ['-profile', 'p'], ['-Mod', 'm'], ['-Module', 'm'],
                    ['-Width'], ['-Width', '-Out'], ['-Language', 'en;x'], ['-Hak:a.hak'], ['x.hak']):
            with self.assertRaises(nwntf_mcp.ToolError, msg=bad):
                self.start(extra_args=bad)
        _, popen = self.start(extra_args=['-Hak', 'a.hak,' + str(self.mod), '-X', '-1900', '-Diag', '-Tlk', 'a,b'])
        cmd = popen.call_args.args[0]
        self.assertEqual(f'{(nwntf_mcp.ROOT / "a.hak").resolve()},{self.mod.resolve()}', cmd[cmd.index('-Hak') + 1])
        self.assertEqual(['-X', '-1900', '-Diag', '-Tlk', 'a,b'], cmd[cmd.index('-Hak') + 2:])
        _, popen = self.start('r5', extra_args=['-LinkHak', 'my-hak,b', '-Baseline', 'base.txt'])   # names with '-' as the runner takes them
        cmd = popen.call_args.args[0]
        self.assertEqual('my-hak,b', cmd[cmd.index('-LinkHak') + 1])
        self.assertEqual(str((nwntf_mcp.ROOT / 'base.txt').resolve()), cmd[cmd.index('-Baseline') + 1])

    # FAILS WHEN: a runner that outlives its limit is left running (headless orphan) or its end is not logged
    @unittest.skipUnless(os.name == 'nt', 'Windows job object')
    def test_overdue_runner_is_ended(self):
        proc = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
        job = nwntf_mcp._job(proc)
        console = io.StringIO()
        console.close = lambda: None
        t0 = time.monotonic()
        nwntf_mcp._watch(proc, job, 0.5, console)
        self.assertLess(time.monotonic() - t0, 20)
        self.assertIsNotNone(proc.poll())
        self.assertIn('ended with its job', console.getvalue())

    # FAILS WHEN: run_frame cannot return a lossless or cropped frame, or accepts a bad crop
    def test_frame_png_and_crop(self):
        from PIL import Image as Picture
        (self.runs / 'r').mkdir()
        Picture.new('RGB', (40, 30), (10, 20, 30)).save(self.runs / 'r' / 'sig_1.png')
        jpeg = nwntf_mcp.run_frame('r', 'sig_1.png')
        png = nwntf_mcp.run_frame('r', 'sig_1.png', png=True, crop=[5, 5, 10, 8])
        self.assertTrue(png.data.startswith(b'\x89PNG'))
        self.assertEqual((10, 8), Picture.open(io.BytesIO(png.data)).size)
        self.assertTrue(jpeg.data.startswith(b'\xff\xd8'))
        with self.assertRaises(nwntf_mcp.ToolError):
            nwntf_mcp.run_frame('r', 'sig_1.png', crop=[0, 0, 0, 5])


if __name__ == '__main__':
    unittest.main()
