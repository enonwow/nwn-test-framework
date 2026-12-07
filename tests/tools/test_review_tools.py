"""Review gates: analysis_check, review_check. Run: python -B -m unittest discover tests"""
import contextlib
import hashlib
import io
import shutil
import unittest

from . import synth
import analysis_check  # noqa: E402  (synth puts tools/ on sys.path)
import review_check  # noqa: E402

FRAMES = ('sig_1.png', 'click_1_ok_before.png', 'click_1_ok.png', 'burst_0.png')
ANALYSIS = """FAIL: none

| frame | shows | verdict |
|---|---|---|
| sig_1.png | shop window, empty list | D1 |
| click_1_ok.png | confirm popup after OK | ok |
| burst_0.png | popup closed | ok |

## Defects

| id | frame | where | what |
|---|---|---|---|
| D1 | sig_1.png | top right, title | title cut after 12 characters |
"""
REVIEW = """# Review
Module sha256: {sha}

| frame | defects |
|---|---|
| sig_1.png | title cut at the top right |
| click_1_ok.png | none |
- burst_0.png: none

Verdict: ACCEPTED
"""


def run(main, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(['tool', *map(str, args)])
    return code, out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = synth.tmpdir()
        for name in FRAMES:
            (self.tmp / name).write_bytes(b'')
        self.mod = self.tmp / 'test.mod'
        self.mod.write_bytes(b'MOD V1.0 synthetic')
        self.sha = hashlib.sha256(self.mod.read_bytes()).hexdigest()
        self.result('RESULT PASS checks=2 fail=0')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def result(self, verdict):
        """result.txt as runner/run.ps1 writes it: the RESULT line with the module identity, then the FAIL lines."""
        (self.tmp / 'result.txt').write_text(f'{verdict} prefix=SMOKE module_sha256={self.sha} build=0123456789ab\n'
                                             + ('SMOKE FAIL a\n' if 'FAIL' in verdict else ''))


class AnalysisCheck(Base):
    def check(self, text):
        (self.tmp / 'ANALYSIS.md').write_text(text)
        return run(analysis_check.main, self.tmp)

    # FAILS WHEN: a complete, consistent analysis is refused (or *_before.png is required)
    def test_pass(self):
        code, out = self.check(ANALYSIS)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip(), 'ANALYSIS PASS frames=3 defects=1')

    # FAILS WHEN: a frame without a table row passes
    def test_missing_row(self):
        code, out = self.check(ANALYSIS.replace('| burst_0.png | popup closed | ok |\n', ''))
        self.assertEqual(code, 1)
        self.assertIn('ANALYSIS FAIL no row for frame burst_0.png', out)

    # FAILS WHEN: "FAIL: none" passes while result.txt says RESULT FAIL, or FAIL lines pass with RESULT PASS
    def test_fail_line_disagrees(self):
        self.result('RESULT FAIL checks=2 fail=1 reason=fail_lines')
        code, out = self.check(ANALYSIS)
        self.assertEqual(code, 1)
        self.assertIn('does not quote "RESULT FAIL"', out)
        self.result('RESULT PASS checks=2 fail=0')
        code, out = self.check(ANALYSIS.replace('FAIL: none', 'FAIL: SMOKE FAIL a'))
        self.assertEqual(code, 1)
        self.assertIn('result.txt says RESULT PASS', out)
        self.result('RESULT FAIL checks=2 fail=1 reason=fail_lines')
        code, out = self.check(ANALYSIS.replace('FAIL: none', 'FAIL: SMOKE FAIL a; RESULT FAIL checks=2 fail=1'))
        self.assertEqual(code, 0, out)

    # FAILS WHEN: "FAIL: none" passes while result.txt says PASS but the runner appended a FAIL line,
    # a POSTCHECK FAIL, or log_errors.py finds a script error (the bot's own quoting lines do not count)
    def test_runner_and_logerr_lines(self):
        log = self.tmp / 'nwclientLog1.txt'
        log.write_text('[10:00] SMOKE PASS a | Script error: quoted by the bot\n'
                       '[runner 10:01] POSTCHECK FAIL missing_shots: sig_2\n[runner 10:01] FAIL input_refused: 1 failed, 0 skipped\n')
        code, out = self.check(ANALYSIS)
        self.assertEqual(code, 1)
        self.assertIn('does not name missing_shots', out)
        self.assertIn('does not name input_refused', out)
        self.assertNotIn('LOGERR', out)
        (self.tmp / 'nwengineLog.txt').write_text('[10:00] Script st_boot, OID: 1, ERROR: TOO MANY INSTRUCTIONS\n')
        code, out = self.check(ANALYSIS.replace('FAIL: none', 'FAIL: POSTCHECK FAIL missing_shots; FAIL input_refused'))
        self.assertEqual(code, 1)
        self.assertIn('does not quote "LOGERR FAIL"', out)
        code, out = self.check(ANALYSIS.replace('FAIL: none', 'FAIL: missing_shots; input_refused; LOGERR FAIL 1: too_many_instructions'))
        self.assertEqual(code, 0, out)

    # FAILS WHEN: a RESULT line after line 1 (the bot's own tail) overrides the runner's verdict, or the prefix "-"
    # of a runner_error result is taken as the bot's prefix (its quoting lines become LOGERR hits)
    def test_runner_verdict_and_unknown_prefix(self):
        (self.tmp / 'result.txt').write_text(f'RESULT FAIL fails=1 prefix=- module_sha256={self.sha} build=-\n'
                                             'FAIL runner_error: boom\nSMOKE FAIL a\nRESULT PASS checks=1 fail=0\n')
        (self.tmp / 'nwclientLog1.txt').write_text('[10:00] SMOKE FAIL a | Script error: quoted by the bot\n')
        code, out = self.check(ANALYSIS)
        self.assertIn('does not quote "RESULT FAIL"', out)
        code, out = self.check(ANALYSIS.replace('FAIL: none', 'FAIL: RESULT FAIL; runner_error'))
        self.assertEqual(code, 0, out)

    # FAILS WHEN: a missing_resource line the run's -Baseline accepted still needs "LOGERR FAIL" in the analysis
    def test_baseline(self):
        (self.tmp / 'nwengineLog1.txt').write_text('[10:00] Unable to load texture tx_old\n')
        (self.tmp / 'ANALYSIS.md').write_text(ANALYSIS)
        self.assertEqual(run(analysis_check.main, self.tmp)[0], 1)
        (self.tmp / 'base.txt').write_text('tx_old\n')
        code, out = run(analysis_check.main, self.tmp, '--baseline', self.tmp / 'base.txt')
        self.assertEqual(code, 0, out)

    # FAILS WHEN: a table verdict naming a defect that is not in ## Defects passes
    def test_unknown_defect(self):
        code, out = self.check(ANALYSIS.replace('| popup closed | ok |', '| popup closed | D2 |'))
        self.assertEqual(code, 1)
        self.assertIn('burst_0.png: defect D2 is not in ## Defects', out)

    # FAILS WHEN: a defect in ## Defects that no table row references passes
    def test_unused_defect(self):
        code, out = self.check(ANALYSIS + '| D2 | burst_0.png | middle | stray debug window |\n')
        self.assertEqual(code, 1)
        self.assertIn('defect D2 is never used in the table', out)

    # FAILS WHEN: an analysis passes without result.txt in the run folder
    def test_missing_result(self):
        (self.tmp / 'result.txt').unlink()
        code, out = self.check(ANALYSIS)
        self.assertEqual(code, 1)
        self.assertIn('no result.txt: not a run folder that runner/run.ps1 finished', out)

    def test_usage(self):
        self.assertEqual(run(analysis_check.main)[0], 2)
        self.assertEqual(run(analysis_check.main, self.tmp / 'nope')[0], 2)
        self.assertIn('Usage:', run(analysis_check.main, '--help')[1])


class ReviewCheck(Base):
    def check(self, text):
        (self.tmp / 'REVIEW.md').write_text(text)
        return run(review_check.main, self.tmp, '--module', self.mod)

    # FAILS WHEN: a complete ACCEPTED review of the tested module is refused
    def test_pass(self):
        code, out = self.check(REVIEW.format(sha=self.sha))
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip(), 'REVIEW PASS frames=3')

    # FAILS WHEN: a review of another (rebuilt) module passes
    def test_wrong_sha(self):
        code, out = self.check(REVIEW.format(sha='0' * 64))
        self.assertEqual(code, 1)
        self.assertIn('rebuilt module: review again', out)

    # FAILS WHEN: a frame not named in any row or bullet passes
    def test_missing_frame(self):
        code, out = self.check(REVIEW.format(sha=self.sha).replace('- burst_0.png: none\n', ''))
        self.assertEqual(code, 1)
        self.assertIn('REVIEW FAIL no row or bullet for frame burst_0.png', out)

    # FAILS WHEN: a REJECTED verdict passes
    def test_rejected(self):
        code, out = self.check(REVIEW.format(sha=self.sha).replace('ACCEPTED', 'REJECTED'))
        self.assertEqual(code, 1)
        self.assertIn('REVIEW FAIL Verdict: REJECTED', out)

    # FAILS WHEN: a verdict that is not the last non-empty line passes
    def test_verdict_not_last(self):
        code, out = self.check(REVIEW.format(sha=self.sha) + '\nNotes: none\n')
        self.assertEqual(code, 1)
        self.assertIn('is not on the last line', out)

    def test_usage(self):
        self.assertEqual(run(review_check.main)[0], 2)
        self.assertEqual(run(review_check.main, self.tmp / 'nope')[0], 2)
        self.assertEqual(run(review_check.main, self.tmp, '--module', self.tmp / 'nope.mod')[0], 2)
        self.assertIn('Usage:', run(review_check.main, '--help')[1])


class EvalFixtures(unittest.TestCase):
    # FAILS WHEN: the synthetic run of the review evals is not what the gates expect of a real run: RESULT PASS from
    # its log, every frame a PNG, its ANALYSIS.md passing, its REVIEW.md refused only for the REJECTED verdict
    def test_shop_run(self):
        from . import eval_fixtures
        import result_from_log  # noqa: E402
        tmp = synth.tmpdir()
        self.addCleanup(shutil.rmtree, tmp, True)
        run_dir, mod = tmp / 'runs' / 'shop', tmp / 'build' / 'shop_test.mod'
        eval_fixtures.main(['shop-run', str(run_dir), '--module', str(mod), '--analysis', '--review'])
        self.assertEqual(0, run(result_from_log.main, run_dir / 'nwclientLog1.txt', '--prefix', 'SHOP')[0])
        self.assertEqual([f'sig_{n}.png' for n in range(1, 5)], sorted(analysis_check.list_frames(run_dir)))
        self.assertTrue(all((run_dir / f'sig_{n}.png').read_bytes()[:4] == b'\x89PNG' for n in range(1, 5)))
        code, out = run(analysis_check.main, run_dir)
        self.assertEqual((0, 'ANALYSIS PASS frames=4 defects=1'), (code, out.strip()))
        code, out = run(review_check.main, run_dir, '--module', mod)
        self.assertEqual((1, ['REVIEW FAIL Verdict: REJECTED', 'REVIEW FAIL frames=4']), (code, out.splitlines()))


if __name__ == '__main__':
    unittest.main()
