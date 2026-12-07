# Troubleshooting

Only messages the code can print. Find the line in the runner output, the run folder's `nwclientLog1.txt` or the tool output.

## Setup and build

| Symptom | Cause | Fix |
|---|---|---|
| `config not found: ...` | no `nwntf.json` | copy `nwntf.example.json` to `nwntf.json`, fill it |
| `config key missing\|empty\|invalid: <key>` | bad key | fix that key (see config.md) |
| `game exe not found: ...` | wrong `nwn_root` | point it at the folder that holds `bin/win32/nwmain.exe` |
| `test_monitor '<name>' not found; displays: ...` | display renamed or detached | use one of the listed names, or `primary` |
| `MAKE FAIL script_compiler not found` | wrong `script_compiler` | fix the path; `doctor.py` checks it |
| `MAKE FAIL script name is not a valid resref` | bot file name has capitals, spaces or > 16 chars | rename the `.nss` |
| `MAKE FAIL --entry X is not one of the --bot scripts` | `--entry` is not a bot's file stem | pass the stem of one `--bot` file |
| `MAKE FAIL the module is already a test copy` | `--module` is a previous output | build from the original module |
| `MAKE FAIL the module already has a script named X` | a bot or framework script (`nss/*.nss`, `st_boot`) has the name of a module script | rename the bot `.nss`; a module script named like a framework file blocks the module |
| `MAKE FAIL module.ifo not found in the module` | not a module file | pass a `.mod` |
| `MAKE FAIL compile failed ...` | the bot or an include does not compile | read the compiler lines below it, fix the bot |
| `MAKE FAIL --out must differ from --module` | same path | write the test copy elsewhere |

## Runner

| Symptom | Cause | Fix |
|---|---|---|
| `profile in use by another run: ...` | another run holds the profile lock | wait, or use another `-Profile` |
| `ui scale line not found once in ...settings.tml` | the profile's `settings.tml` was edited | delete it; the template is copied again |
| `input injection refused: game exe sha256 ... not in qualified_exe_sha256` | `-Clicks sdl` on an unqualified build | `python tools/qualify.py --module <src.mod>` (skill `nwn-test-input`); `-Clicks dry` meanwhile |
| `ERROR: no window` | the client did not open a window in 30 s | check the profile's logs in the run folder; is `nwn_root` the right install |
| `no first signal code within N s` (120, or an explicit `-Timeout`) | the bot never ran or never signalled | module did not load (log), entry script not reached, or the first `StShot` / `StDone` is missing |
| `FAIL runner_done: bot did not signal the end (codes read: N)` | `StDone()` not reached or timeout | end every bot path with `StDone()`; raise `-Timeout` for long bots |
| `code(s) a..b never seen before code n` | codes changed faster than the runner captured | keep >= 1 s between codes |
| `code N again ... ignored (misread pixel)` | the same code twice, or a misread | one code per shot; let `StShot` number them |
| `shot code N ... FAILED (window rect)` | the client window was resizing or minimised | do not touch the test window; rerun |
| `STSIG st_sig off corner ...` (bot line) | the engine moved the signal window | logged and corrected by the library; frequent = a module window forces positions |
| `POSTCHECK FAIL missing_shots: ...without a frame` | a shot line had no saved frame | see the line above it in the output (missed code, timeout) |
| `POSTCHECK FAIL missing_shots: codes used twice` | two shot lines share a code | let `StShot` number shots; do not call `StSig` with shot codes |
| `POSTCHECK SKIP missing_shots: no shot line matches` | the bot made no shots | fine for a smoke test |
| `video skipped (no -Diag)` | code 22 without `-Diag` | add `-Diag` (and ffmpeg) if a film is needed |
| `FAIL input_touched_user: ...` | the test client was the foreground window during input | see the `nwn-test-input` skill |
| `sdl <action> x,y FAILED: <code>` | the injector refused or failed | see the `nwn-test-input` skill, `sdl-guards.md` |
| `FAIL input_refused: <n> failed, <m> skipped` (exit 1) | an SDL batch was refused or a request skipped | the `FAILED` / `skipped` lines above it name the request |
| `FAIL client_exited: ...` | the game client crashed or closed itself | read `nwclientLog1.txt` / `nwengineLog.txt` in the run folder |
| `FAIL bot_checks: <n> FAIL line(s)` (exit 1) | the bot logged FAIL lines | read them in `result.txt` |
| `-Module is a plain module name` / `-Scale is a number like 1.0` | a path or `1,3` was passed | the module's file stem; a dot decimal |
| `click DB not created` | Python could not write the profile's `database/` | check Python on PATH and the profile folder |

## Judging tools

| Symptom | Cause | Fix |
|---|---|---|
| `RESULT FAIL ... reason=fail_lines` | the bot logged FAIL lines | read them in `result.txt` |
| `reason=no_summary` | `StDone()` / `StSummary()` not reached, or wrong `--prefix` | pass the bot's `ST_PREFIX` |
| `reason=zero_checks` | no PASS/FAIL line with that prefix | wrong `--prefix`, or the bot never ran |
| `reason=summary_mismatch_<n>_<f>` | lines and SUMMARY disagree | a FAIL logged outside `StCheck`, or two bot runs in one log |
| `LOGERR FAIL <line>: script_error\|too_many_instructions\|stack_overflow\|stack_underflow\|missing_resource` | engine error | open that line in the log (script errors are in `nwengineLog.txt`); it may come from the module, not the bot |
| `MARKS MISSING <file>` | no click shot for a request | run with `-Clicks dry` or `sdl`; without `-Clicks` requests are not served |
