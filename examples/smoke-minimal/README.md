# smoke-minimal

The smallest complete test: one bot script, three checks, no module content of its own.

## What it proves

If this example passes, the whole chain works on your machine:

- the bot library in `nss/` compiles into a test copy of a module;
- the bot runs as the module's OnClientEnter script in a real client;
- `PASS` / `FAIL` lines and the `SUMMARY` line reach the client log;
- the done pixel code (24) reaches the runner, which closes the client and sets the exit code.

It does not prove anything about your module's own scripts or windows.

## Files

| File | Content |
|---|---|
| `smoke_bot.nss` | The bot: checks that the entering object is a PC, the module name is set and an area exists, then `StDone()` |

Expected log lines (prefix `SMOKE`):

```
SMOKE PASS entering_is_pc
SMOKE PASS module_name_set | <module name>
SMOKE PASS area_exists
SMOKE SUMMARY 3 checks, 0 FAIL
```

## Build and run

`tools/make_test_mod.py` builds a test copy of a module with the bot library and this bot set as
the OnClientEnter script; `runner/run.ps1` starts the client on an isolated profile, waits for the
done code and exits with the verdict (0 = PASS). PowerShell, from the clone root, with any module
(for example a stock one from `<nwn_root>/data/mod`; the path may contain spaces):

```
$src = "<nwn_root>\data\mod\Contest Of Champions 0492.mod"
python tools/make_test_mod.py --module $src --bot examples/smoke-minimal/smoke_bot.nss --entry smoke_bot --out runs/mods/smoke.mod
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile smoke -Module smoke -Mod runs/mods/smoke.mod
$LASTEXITCODE
```

The run folder is `runs/smoke_smoke_ui1.0_1280x960` (the runner prints it as `out <folder>`); `result.txt` there has
the `RESULT` line. Options: `--help` of each tool, and the first run in the top-level README.

## Use it as a template

Copy `smoke_bot.nss`, keep `#include "lib_selftest"`, set your own `ST_PREFIX`, replace the
three checks with your steps, and keep `StDone()` as the last call.
