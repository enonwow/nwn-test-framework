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
done code and reports the result. For their options see `--help`.

## Use it as a template

Copy `smoke_bot.nss`, keep `#include "lib_selftest"`, set your own `ST_PREFIX`, replace the
three checks with your steps, and keep `StDone()` as the last call.
