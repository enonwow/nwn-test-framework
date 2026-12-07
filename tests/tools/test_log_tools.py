"""Log checks: log_errors, result_from_log, shots_check, click_marks. Run: python -B -m unittest discover tests"""
import contextlib
import importlib.util
import io
import shutil
import unittest

from . import synth
import click_marks  # noqa: E402  (synth puts tools/ on sys.path)
import log_errors  # noqa: E402
import result_from_log  # noqa: E402
import shots_check  # noqa: E402

FIX = synth.FIXTURES


def run(main, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(['tool', *map(str, args)])
    return code, out.getvalue()


class LogErrors(unittest.TestCase):
    # FAILS WHEN: a script error, too many instructions, stack underflow or missing resource line passes
    def test_errors_fail(self):
        code, out = run(log_errors.main, FIX / 'log_errors.txt', '--prefix', 'SMOKE')
        self.assertEqual(code, 1)
        self.assertIn('LOGERR FAIL 2: too_many_instructions', out)
        self.assertIn('LOGERR FAIL 3: script_error', out)
        self.assertIn('LOGERR FAIL 4: stack_underflow', out)
        self.assertIn('LOGERR FAIL 5: missing_resource', out)
        self.assertIn('hits=4', out)

    # FAILS WHEN: an NWNX SQL warning/error or another NWNX error line in a server log passes, or an NWNX info line
    # (a successful query may quote any text) fails
    def test_server_nwnx_lines(self):
        text = ('I [2026-01-01 10:00:00] [NWNX_SQL] [SQL.cpp:1] Successful SQL query. Query: "select error"\n'
                'W [2026-01-01 10:00:01] [NWNX_SQL] [MySQL.cpp:2] Failed to prepare statement: syntax\n'
                'E [2026-01-01 10:00:02] [NWNXLib] [ScriptAPI.cpp:3] Plugin X is not loaded\n'
                'W [2026-01-01 10:00:03] [NWNX_Tweaks] [T.cpp:4] a warning of another plugin\n')
        self.assertEqual([(2, 'sql_error'), (3, 'nwnx_error')], log_errors.hits(text))

    # FAILS WHEN: the reconnect warning NWNX_SQL logs on every good first connect fails a clean server log, or a
    # failed reconnect (E line) passes. Line shapes from a real NWNX 8193.37 server log.
    def test_nwnx_sql_first_connect(self):
        warn = 'W [15:34:28] [NWNX_SQL] [SQL.cpp:105] Database connection lost. Reconnecting..\n'
        self.assertEqual([], log_errors.hits(warn + 'N [15:34:28] [NWNX_SQL] [SQL.cpp:112] Reconnect successful.\n'))
        bad = "E [15:31:04] [NWNX_SQL] [SQL.cpp:117] Reconnect attempt 1 out of 19 failed: Access denied for user 'x'\n"
        self.assertEqual([(2, 'sql_error')], log_errors.hits(warn + bad))

    # FAILS WHEN: an NWNX error hides behind a terminal colour code or a docker compose "name | " prefix, a fatal (F)
    # line passes, or the first-connect warning in that dress fails a clean log
    def test_nwnx_lines_coloured_or_prefixed(self):
        esc = '\x1b'
        text = (f'{esc}[31mE [10:00:02] [NWNXLib] [x.cpp:3] Plugin X is not loaded{esc}[0m\n'
                'nwserver-1  | E [10:00:03] [NWNX_SQL] [SQL.cpp:117] Reconnect attempt 1 out of 19 failed\n'
                'F [10:00:04] [NWNXLib] [x.cpp:9] Fatal: cannot continue\n'
                f'srv | {esc}[33mW [10:00:05] [NWNX_SQL] [SQL.cpp:105] Database connection lost. Reconnecting..{esc}[0m\n'
                'srv | STLOG FAIL quoted E [x] [NWNX_SQL] text\n')
        self.assertEqual([(1, 'nwnx_error'), (2, 'sql_error'), (3, 'nwnx_error')], log_errors.hits(text))

    def test_clean_log_passes_and_skips_bot_lines(self):
        code, out = run(log_errors.main, FIX / 'log_pass.txt', '--prefix', 'SMOKE')
        self.assertEqual(code, 0, out)
        self.assertIn('LOGERR PASS', out)
        self.assertEqual(log_errors.hits((FIX / 'log_pass.txt').read_text(), 'OTHER'), [(4, 'script_error')])

    def test_usage(self):
        self.assertEqual(run(log_errors.main)[0], 2)
        self.assertEqual(run(log_errors.main, FIX / 'missing.txt')[0], 2)


class ResultFromLog(unittest.TestCase):
    # FAILS WHEN: a FAIL line, a missing SUMMARY, zero checks or a wrong SUMMARY gives exit 0
    def setUp(self):
        self.tmp = synth.tmpdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_fail_line(self):
        out = self.tmp / 'r.txt'
        code, text = run(result_from_log.main, FIX / 'log_fail.txt', '--prefix', 'SMOKE', '--out', out)
        self.assertEqual(code, 1)
        self.assertIn('RESULT FAIL checks=2 fail=1 reason=fail_lines', text)
        lines = out.read_text().splitlines()
        self.assertEqual(lines[1], 'SMOKE FAIL window_built my_window | window not built (token 0, geometry 0x0)')
        self.assertFalse(any('OTHER' in ln for ln in lines))

    def test_no_summary_and_zero_checks(self):
        code, text = run(result_from_log.main, FIX / 'log_no_summary.txt', '--prefix', 'SMOKE', '--out', self.tmp / 'r.txt')
        self.assertEqual(code, 1)
        self.assertIn('no_summary', text)
        code, text = run(result_from_log.main, FIX / 'log_pass.txt', '--prefix', 'NOBOT', '--out', self.tmp / 'r.txt')
        self.assertEqual(code, 1)
        self.assertIn('zero_checks', text)

    def test_summary_mismatch(self):
        log = self.tmp / 'log.txt'
        log.write_text('[0] SMOKE PASS a\n[1] SMOKE SUMMARY 3 checks, 0 FAIL\n')
        code, text = run(result_from_log.main, log, '--prefix', 'SMOKE')
        self.assertEqual(code, 1)
        self.assertIn('summary_mismatch_3_0', text)
        self.assertTrue((self.tmp / 'bot_result.txt').is_file())   # result.txt is the runner's verdict
        self.assertFalse((self.tmp / 'result.txt').exists())

    def test_pass(self):
        out = self.tmp / 'r.txt'
        code, text = run(result_from_log.main, FIX / 'log_pass.txt', '--prefix', 'SMOKE', '--out', out)
        self.assertEqual(code, 0, text)
        self.assertEqual(out.read_text().splitlines()[-1], 'RESULT PASS checks=2 fail=0')


class ShotsCheck(unittest.TestCase):
    # FAILS WHEN: a logged shot without its sig_<code>.png, or a code used twice, passes
    def setUp(self):
        self.tmp = synth.tmpdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_missing_frame(self):
        (self.tmp / 'sig_1.png').write_bytes(b'')
        code, out = run(shots_check.main, self.tmp, FIX / 'log_pass.txt', '--prefix', 'SMOKE')
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith('POSTCHECK FAIL missing_shots: 1 of 2 shots without a frame: closed (sig_2.png)'), out)

    def test_code_twice(self):
        (self.tmp / 'sig_1.png').write_bytes(b'')
        code, out = run(shots_check.main, self.tmp, FIX / 'log_no_summary.txt', '--prefix', 'SMOKE')
        self.assertEqual(code, 1)
        self.assertIn('codes used twice: 1 x2', out)

    def test_pass(self):
        for n in (1, 2):
            (self.tmp / f'sig_{n}.png').write_bytes(b'')
        code, out = run(shots_check.main, self.tmp, FIX / 'log_pass.txt', '--prefix', 'SMOKE')
        self.assertEqual(code, 0, out)
        self.assertIn('POSTCHECK PASS missing_shots: 2 shots', out)


@unittest.skipUnless(importlib.util.find_spec('PIL'), 'needs Pillow')
class ClickMarks(unittest.TestCase):
    # FAILS WHEN: a click line without its click_<id>_<name>.png passes, or a present shot is not marked
    def setUp(self):
        self.tmp = synth.tmpdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def shot(self, name):
        from PIL import Image
        Image.new('RGB', (120, 100), (0, 0, 0)).save(self.tmp / name)

    def test_parse(self):
        rows = click_marks.parse((FIX / 'log_clicks.txt').read_text())
        self.assertEqual(rows, [(1, 'ok_button', 40, 30, '', 0, 0), (2, 'name_field', 60, 50, 'hello', 0, 0),
                                (3, 'slider', 20, 70, '#drag', 80, 70)])

    def test_missing_shot_fails(self):
        self.shot('click_1_ok_button.png')
        code, out = run(click_marks.main, self.tmp, '--log', FIX / 'log_clicks.txt')
        self.assertEqual(code, 1)
        self.assertIn('MARKS MISSING click_2_name_field.png', out)

    def test_all_marked(self):
        from PIL import Image
        for name in ('click_1_ok_button.png', 'click_2_name_field.png', 'click_3_slider.png'):
            self.shot(name)
        code, out = run(click_marks.main, self.tmp, '--log', FIX / 'log_clicks.txt')
        self.assertEqual(code, 0, out)
        self.assertTrue((self.tmp / 'marks' / 'sheet.png').is_file())
        self.assertNotEqual(Image.open(self.tmp / 'marks' / '01_ok_button.png').getpixel((40, 30)), (0, 0, 0))
