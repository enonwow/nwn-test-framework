# Verdict files and FAIL codes

The one place for what `runner/run.ps1` writes as its verdict. The exit code is the verdict: 0 = PASS, 1 = FAIL.

## Files

- `<Out>\result.txt` (UTF-8, no BOM), written by the runner at the end of every run:
  - line 1: `RESULT PASS|FAIL fails=<n> prefix=<P> module_sha256=<64 hex|-> build=<12 hex|->` (`fails` counts the
    runner's FAIL lines below; `prefix` is the bot's log prefix, `-` when the run stopped before it was known);
  - then one runner line per failure: `FAIL <code>: ...` or `POSTCHECK FAIL missing_shots: ...`;
  - then the bot's own `<P> FAIL <name> | <info>` lines (from `bot_result.txt`).
- `<Out>\runner.log` (UTF-8 with BOM, CRLF): the runner's output; the last line is exactly `RUNNER EXIT 0` or
  `RUNNER EXIT 1`. The MCP server reads only this line and line 1 of `result.txt`.
- `<Out>\bot_result.txt`: the bot's PASS / FAIL / SUMMARY lines and their tally `RESULT PASS|FAIL checks=<n>
  fail=<f>[ reason=...]` (`tools/result_from_log.py`, which the runner runs).
- The runner's lines are also appended to the bot log (`nwclientLog1.txt`; `nwserverLog1.txt` in server mode) as
  `[runner hh:mm:ss] ...`; `tools/analysis_check.py` reads them there.

## When the runner itself stops

- Before the run folder is ready (configuration, `-Module` / `-Scale`, a missing `<mod>.id`, a busy profile or server,
  a refused `-Out`): only a console error, no `runner.log`, no `result.txt` (MCP: `RUN DEAD`, see `<name>.mcp.log`).
- After it (for example a HAK the module names is missing): `result.txt` gets `FAIL runner_error: <msg>`, `runner.log`
  ends with `ERROR: <msg>` and `RUNNER EXIT 1`.
- A throw while the client runs (`ERROR: no window`, `input_touched_user: ...`) ends the client and the run goes on
  to the normal verdict below.

## FAIL codes

| Line in result.txt | Means | Look at |
|---|---|---|
| `POSTCHECK FAIL missing_shots: ...` | a bot shot line has no `sig_<code>.png`, codes clash, frames without shot lines, wrong prefix, empty bot log | the runner lines around the code |
| `FAIL bot_checks: RESULT FAIL checks=.. reason=..` | the bot logged FAIL lines, no SUMMARY, zero checks or a mismatch | the bot lines that follow; troubleshooting.md, Judging tools |
| `FAIL log_errors: <log>: LOGERR FAIL <line>: <kind>` | an engine or script error in any `nw*Log*.txt` of the run folder | that line of that log |
| `FAIL runner_done: bot did not signal the end` | no done code (24) before `-Timeout` | `StDone()` on every path |
| `FAIL module_identity: st_boot logged build X, want Y` | the client did not run this build (`<mod>.id`); single player | an old or hand-copied module; rebuild with `make_test_mod.py` |
| `FAIL input_unserved: ...` | a bot `click <id> <name> at` line the runner never served (no `-Clicks`, or not read) | `-Clicks dry` or `sdl` |
| `FAIL missing_click_frame: ...` | a request without its `click_<id>_<name>.png` | the `FAILED` lines above it |
| `FAIL input_pending: <n> request(s) still queued` | requests left when the bot signalled done | wait for the click frame before `StDone()` |
| `FAIL input_db_unreadable: ...` | the request database could not be read (20 times in a row, or after done) | the profile's `database/` folder |
| `FAIL input_refused: <n> failed, <m> skipped` | an injector batch failed, or a request was unreadable, badly named or unsupported | the `sdl ... FAILED` / `click <id> FAILED` lines |
| `FAIL input_touched_user: ...` | the test client was the foreground window while the bot ran (every mode) | skill `nwn-test-input`; a user's click on the test window also does it |
| `FAIL frame_save: ...` | a frame could not be saved | do not minimise or move the test window |
| `FAIL client_exited: ...` | the game client closed before done | `nwclientLog1.txt`, `nwengineLog*.txt` |
| `FAIL client_crashed: ...` | a new crash report in the profile's `crashreport/` | the report named |
| `FAIL server: ...` | server mode: start, ready, join or build check failed | skill `nwn-test-server` |
| `FAIL runner_error: ...` | the runner stopped after the run folder was ready | the message |

## Zero shots

`POSTCHECK PASS missing_shots: 0 shots` is accepted when the bot logged lines with its prefix, made no shot and no
`sig_*.png` exists (a smoke test). The review gates (`analysis_check.py`, `review_check.py`) refuse a run folder
without frames (`sig_*`, `click_*` except `*_before`, `burst_*`): a run without shots cannot be reviewed.

## -Baseline

`run.ps1 -Baseline <file>` (also `log_errors.py --baseline`, `analysis_check.py --baseline`): UTF-8, one Python regex
per line, blank lines and `#` lines skipped. A `missing_resource` line of any log that a pattern matches (searched
in the line, timestamp included) is no hit; other kinds are never baselined. A bad file fails the run (`log_errors`).
