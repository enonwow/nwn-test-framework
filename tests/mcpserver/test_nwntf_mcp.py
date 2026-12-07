"""MCP server without the game: names, run states and the verdict. Run: python -B -m unittest discover tests"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / 'tests' / 'fixtures'
sys.path.insert(0, str(ROOT / 'mcp_server'))
try:
    import nwntf_mcp
except ImportError:   # the mcp package is not installed
    nwntf_mcp = None


@unittest.skipIf(nwntf_mcp is None, 'mcp package not installed')
class Server(unittest.TestCase):
    def setUp(self):
        self.runs = Path(tempfile.mkdtemp())
        self.old, self.old_home = nwntf_mcp._runs, nwntf_mcp._home
        nwntf_mcp._runs = lambda: self.runs
        nwntf_mcp._home = lambda: nwntf_mcp.ROOT

    def tearDown(self):
        nwntf_mcp._runs, nwntf_mcp._home = self.old, self.old_home
        shutil.rmtree(self.runs, ignore_errors=True)

    def finished(self, fixture, exit_code=0):
        (self.runs / 'r').mkdir()
        shutil.copy(FIX / fixture, self.runs / 'r' / 'nwclientLog1.txt')
        (self.runs / 'r' / 'sig_1.png').write_bytes(b'')
        (self.runs / 'r.runner.log').write_text(f'finished done=True\n{nwntf_mcp.EXIT_LINE}{exit_code}\n', encoding='utf-8')
        return nwntf_mcp.run_status('r', 'SMOKE')

    # FAILS WHEN: a name with a path part reaches the file system
    def test_rejects_paths_as_names(self):
        for bad in ('..', '../x', 'a/b', 'C:\\x', ''):
            with self.assertRaises(nwntf_mcp.ToolError):
                nwntf_mcp.run_frames(bad)
            with self.assertRaises(nwntf_mcp.ToolError):
                nwntf_mcp.run_frame('r', bad)

    # FAILS WHEN: a server without a configured clone runs a tool instead of saying how to set it up
    def test_no_clone_is_explained(self):
        old, nwntf_mcp.ROOT, nwntf_mcp._home = nwntf_mcp.ROOT, self.runs, self.old_home
        try:
            with self.assertRaises(nwntf_mcp.ToolError) as caught:
                nwntf_mcp.doctor()
        finally:
            nwntf_mcp.ROOT = old
        self.assertIn('NWNTF_HOME', str(caught.exception))

    # FAILS WHEN: a run without its exit line is reported as finished, or an unknown run as known
    def test_unknown_and_running(self):
        self.assertTrue(nwntf_mcp.run_status('r').startswith('RUN UNKNOWN'))
        (self.runs / 'r.runner.log').write_text('client started\n', encoding='utf-8')
        self.assertTrue(nwntf_mcp.run_status('r').startswith('RUN RUNNING'))
        self.assertTrue(nwntf_mcp.run_start('r', str(self.runs / 'x.mod')).startswith('RUN BUSY'))

    # FAILS WHEN: run name mods/qualify (the runner would empty built modules) or a relative path is accepted
    def test_reserved_names_and_relative_paths(self):
        for bad in ('mods', 'MODS', 'qualify'):
            with self.assertRaises(nwntf_mcp.ToolError):
                nwntf_mcp.run_start(bad, str(self.runs / 'x.mod'))
        with self.assertRaises(nwntf_mcp.ToolError) as caught:
            nwntf_mcp.run_start('r', 'x.mod')
        self.assertIn('absolute path', str(caught.exception))
        for module, bots in (('src.mod', [str(self.runs / 'b.nss')]), (str(self.runs / 'src.mod'), ['b.nss'])):
            with self.assertRaises(nwntf_mcp.ToolError):
                nwntf_mcp.build_test_module(module, bots, 'b', 'm')

    # FAILS WHEN: the runner process does not get NWNTF_PYTHON = the server's own interpreter
    def test_runner_gets_python(self):
        with mock.patch.object(nwntf_mcp.subprocess, 'Popen') as popen, mock.patch.object(nwntf_mcp.threading, 'Thread'):
            self.assertTrue(nwntf_mcp.run_start('r2', str(self.runs / 'x.mod')).startswith('RUN STARTED'))
        popen.call_args.kwargs['stdout'].close()
        self.assertEqual(sys.executable, popen.call_args.kwargs['env']['NWNTF_PYTHON'])
        self.assertIn(str(self.runs / 'r2'), popen.call_args.args[0])

    # FAILS WHEN: the verdict is PASS although the bot failed, the runner failed or the log has a script error
    def test_verdict(self):
        text = self.finished('log_pass.txt')
        self.assertIn('VERDICT PASS', text)
        self.assertIn('frames: sig_1.png', text)
        for fixture, code in (('log_fail.txt', 0), ('log_pass.txt', 1), ('log_errors.txt', 0), ('log_no_summary.txt', 0)):
            shutil.rmtree(self.runs / 'r')
            self.assertIn('VERDICT FAIL', self.finished(fixture, code), fixture)

    # FAILS WHEN: run_start(server=True) does not pass -Server to the runner, or passes it by default
    def test_server_flag(self):
        for name, server in (('s1', True), ('s2', False)):
            with mock.patch.object(nwntf_mcp.subprocess, 'Popen') as popen, mock.patch.object(nwntf_mcp.threading, 'Thread'):
                nwntf_mcp.run_start(name, str(self.runs / 'x.mod'), server=server)
            popen.call_args.kwargs['stdout'].close()
            self.assertEqual(server, '-Server' in popen.call_args.args[0], name)

    # FAILS WHEN: in server mode the verdict reads the bot result from the client log (the bot writes into the server
    # log slice nwserverLog1.txt), or an NWNX SQL error in a server log slice leaves the verdict PASS
    def test_server_verdict(self):
        (self.runs / 'r').mkdir()
        (self.runs / 'r' / 'nwclientLog1.txt').write_text('[t] client only\n', encoding='utf-8')
        shutil.copy(FIX / 'log_pass.txt', self.runs / 'r' / 'nwserverLog1.txt')
        (self.runs / 'r' / 'nwserverLog2.txt').write_text('I [2026-01-01 10:00:00] [NWNX_Core] [x.cpp:1] loaded\n', encoding='utf-8')
        (self.runs / 'r.runner.log').write_text(f'{nwntf_mcp.EXIT_LINE}0\n', encoding='utf-8')
        self.assertIn('VERDICT PASS', nwntf_mcp.run_status('r', 'SMOKE'))
        (self.runs / 'r' / 'nwserverLog2.txt').write_text('W [2026-01-01 10:00:00] [NWNX_SQL] [x.cpp:1] Query failed\n', encoding='utf-8')
        text = nwntf_mcp.run_status('r', 'SMOKE')
        self.assertIn('sql_error', text)
        self.assertIn('VERDICT FAIL', text)


if __name__ == '__main__':
    unittest.main()
