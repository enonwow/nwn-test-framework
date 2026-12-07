---
name: nwn-test
description: Entry point for testing Neverwinter Nights Enhanced Edition modules in a real game client with nwn-test-framework. Checks the setup, picks the right test skill and fixes the report format. Use for any request to test, smoke-test, verify, check in game or screenshot a NWN module, script system or NUI window, or when a run, a bot or the runner fails.
---

# nwn-test: start here

A test = a bot script inside a test copy of the module + the framework's own game client on an isolated profile.
The bot logs `<PREFIX> PASS|FAIL <name> | info`; the runner saves shots and exits 0/1; tools judge the log.
The user's mouse, keyboard and focus are never used for input; there is no fallback that uses them.

## Before you start

Prefer the `nwntf` MCP tools when the session has them: they run from the right folder and give one verdict.
Otherwise every command below runs from the root of a clone of the framework repository (the folder with
`nwntf.example.json`), not from the plugin's install folder. No clone yet: ask the user where to put one.

MCP tool `doctor`, or:

```
python tools/doctor.py
```

One `DOCTOR PASS|FAIL|WARN <item>: <detail>` line per item; exit 1 on any FAIL. WARN does not block.

| Item | FAIL / WARN means |
|---|---|
| config | `nwntf.json` missing, not JSON or a key missing/empty: copy `nwntf.example.json`, fill it ([config](references/config.md)) |
| game_exe | `nwn_root` does not hold `bin/win32/nwmain.exe` |
| exe_qualified | WARN: this game build is not in `qualified_exe_sha256`; real input (`-Clicks sdl`) is refused until `tools/qualify.py` (skill `nwn-test-input`) |
| script_compiler | `script_compiler` not found or prints nothing to `--help` |
| python | older than 3.8 |
| PIL, psutil | WARN: Pillow (click_marks.py) or psutil (input injector) missing: `pip install -r requirements.txt` |
| powershell | Windows PowerShell 5.1 not found (the runner needs it) |
| ffmpeg | WARN: only film (code 22 with `-Diag`) needs it |
| test_monitor | FAIL: display name not attached. WARN: it is the primary display (see [config](references/config.md)) |

Fix every FAIL before a run. Do not edit `nwntf.json` keys the user owns (game paths, monitor) without asking.

## Which skill next

| The request | Go to |
|---|---|
| "does the module load", "smoke test", "check my scripts run", a first test | `nwn-test-smoke` |
| "screenshot the window", "check the NUI", "UI scale 1.3" | `nwn-test-window` |
| "click the button", "type into the field", "drag", "hover tooltip", real input | `nwn-test-input` |
| "review the shots", "UI defects" | `nwn-test-review` |
| Needs NWNX, a DB or a server | `nwn-test-server` |
| A run failed, no shots, odd log line | [troubleshooting](references/troubleshooting.md) |

Always start a new module with a smoke test; window and input tests build on a bot that already reaches PASS.

## The pipeline (every skill uses it)

| Step | MCP tool | Command line |
|---|---|---|
| 1. Bot `.nss` ([bot API](references/bot-api.md)) | - | - |
| 2. Build the test copy | `build_test_module` | `python tools/make_test_mod.py --module <src> --bot <bot.nss> --entry <resref> --out <dst.mod>` |
| 3. Run | `run_start`, then `run_status` until finished | `powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile <name> -Module <name> -Mod <dst.mod>` |
| 4. Judge | last line of `run_status`: `VERDICT` | the three commands below, all of them |
| 5. Look | `run_frame` for every frame | Read every PNG of the run folder |

```
python tools/result_from_log.py <out>/nwclientLog1.txt --prefix <PREFIX>
python tools/log_errors.py <out>/nwclientLog1.txt --prefix <PREFIX>
python tools/log_errors.py <out>/nwengineLog.txt --prefix <PREFIX>
python tools/shots_check.py <out> <out>/nwclientLog1.txt --prefix <PREFIX>
```

Runner exit 0: bot done, no bot FAIL, every shot framed, no input refused, client alive. Script errors and
SUMMARY: the tools (errors land in `nwengineLog.txt`). [Limits](../../docs/ARCHITECTURE.md#limits).
Pixel codes and file names: [pixel protocol](references/pixel-protocol.md).

## Report format

First line: every FAIL line (runner, `RESULT`, `LOGERR`, `POSTCHECK`), or exactly `FAIL: none`.
Then:

- Checked: each check, how (bot check, log scan, shot opened by you, input with effect verified), and the result.
- Run: module, game exe sha256 (runner prints it), UI scale, window size, `-Clicks` mode, run folder.
- NOT checked: everything in scope that no check covered (states without a shot, controls not driven, scales not run).

Never write "works" or "passed" for something you did not check, and never for a shot you did not open.

## References

- [bot-api.md](references/bot-api.md): every bot library function and the log line it writes
- [pixel-protocol.md](references/pixel-protocol.md): signal codes, colours and file names
- [config.md](references/config.md): `nwntf.json`, profile, monitor, compilers, runner options
- [troubleshooting.md](references/troubleshooting.md): symptom, cause, fix
- [capabilities.md](references/capabilities.md): what the framework is proven to drive (generated)
