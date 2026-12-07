---
name: nwn-test
description: Entry point for testing Neverwinter Nights Enhanced Edition modules in a real game client with nwn-test-framework. Checks the setup, picks the right test skill and fixes the report format. Use for any request to test, smoke-test, verify, check in game or screenshot a NWN module, script system or NUI window, or when a run, a bot or the runner fails.
---

# nwn-test: start here

A test = a bot script inside a test copy of the module + the framework's own game client on an isolated profile.
The bot logs `<PREFIX> PASS|FAIL <name> | info`; the runner saves shots and its exit code is the verdict.
The user's mouse, keyboard and focus are never used for input; there is no fallback that uses them.

## Before you start

Prefer the `nwntf` MCP tools when the session has them (doctor, build, run, status with verdict, frames). Qualify,
click marks and the review gates are command line only. Commands run from the root of a clone of the framework (the
folder with `nwntf.example.json`), not from the plugin's folder. No clone yet: ask the user where to put one; a clean
machine follows the first run in skill `nwn-test-smoke`.

1. MCP tool `doctor`, or `python tools/doctor.py`. Fix every FAIL: [doctor.md](references/doctor.md) lists every line.
2. Does the module need a server? Look for `#include "nwnx_*"`, `NWNX_` calls, SQL to an external database
   (`NWNX_SQL_*`), or a persistent world that loads characters from a server vault. If yes, skill `nwn-test-server`.
3. Does it need HAKs or a TLK? `make_test_mod.py` names them (`haks=... tlk=...`); pass them to every run.

## Which skill next

| The request | Go to |
|---|---|
| "does the module load", "smoke test", "check my scripts run", a first test | `nwn-test-smoke` |
| "test my shop / crafting / quest system", one system of the module | `nwn-test-smoke`, then its [system-test-bot.md](../nwn-test-smoke/references/system-test-bot.md) |
| "screenshot the window", "check the NUI", "UI scale 1.3" | `nwn-test-window` |
| "click the button", "type into the field", "drag", "hover tooltip", real input | `nwn-test-input` |
| "review the shots", "UI defects" | `nwn-test-review` |
| Needs NWNX, an external database or a server (step 2) | `nwn-test-server` |
| A run failed, no shots, odd log line | [troubleshooting](references/troubleshooting.md) |

Always start a new module with a smoke test; system, window and input tests build on a bot that reaches PASS.

## The pipeline (every skill uses it)

| Step | MCP tool | Command line |
|---|---|---|
| 1. Bot `.nss` ([bot API](references/bot-api.md)) | - | - |
| 2. Build the test copy | `build_test_module` | `python tools/make_test_mod.py --module <src> --bot <bot.nss> --entry <resref> --out <dst.mod>` |
| 3. Run | `run_start`, then `run_status` until finished | `powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile <name> -Module <name> -Mod <dst.mod>` |
| 4. Judge | last line of `run_status`: `VERDICT` | the runner's exit code (below) |
| 5. Look | `run_frame` for every frame | Read every PNG of the run folder |

Runner exit 0 = PASS: bot done without FAIL, every shot has its frame, every input request reconciled with its
frame, no engine or script error in the logs. The run folder holds `runner.log` (last line `RUNNER EXIT <code>`)
and `result.txt` (line 1 `RESULT PASS|FAIL ...`, then every FAIL line: [fail-codes.md](references/fail-codes.md)).
To see why a run failed, or to judge a folder again, the same checks one by one:

```
python tools/result_from_log.py <out>/nwclientLog1.txt --prefix <PREFIX>
python tools/log_errors.py <out>/nwclientLog1.txt --prefix <PREFIX>     (and every nwengineLog*.txt)
python tools/shots_check.py <out> <out>/nwclientLog1.txt --prefix <PREFIX>
```

Known missing-resource lines of a real module: `run.ps1 -Baseline <file>`. Options, `-Out`, HAKs:
[config.md](references/config.md). [Limits](../../docs/LIMITS.md). Pixel codes: [pixel protocol](references/pixel-protocol.md).

## Report format

First line: every FAIL line (runner, `RESULT`, `LOGERR`, `POSTCHECK`), or exactly `FAIL: none`.
Then:

- Checked: each check, how (bot check, log scan, shot opened by you, input with effect verified), and the result.
- Run: module, game exe sha256 (runner prints it), UI scale, window size, `-Clicks` mode, run folder.
- NOT checked: everything in scope that no check covered (states without a shot, controls not driven, scales not run).

Never write "works" or "passed" for something you did not check, and never for a shot you did not open.

## References

- [doctor.md](references/doctor.md): every `doctor` line and its fix
- [bot-api.md](references/bot-api.md): every bot library function and the log line it writes
- [pixel-protocol.md](references/pixel-protocol.md): signal codes, colours and file names
- [config.md](references/config.md): `nwntf.json`, profile, monitor, compilers, every runner option
- [troubleshooting.md](references/troubleshooting.md): symptom, cause, fix
- [capabilities.md](references/capabilities.md): what input is proven to drive, and on which setup (generated)
