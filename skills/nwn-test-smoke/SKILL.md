---
name: nwn-test-smoke
description: Writes, builds, runs and judges a smoke test of a Neverwinter Nights Enhanced Edition module with nwn-test-framework, from the module file to a PASS and a report. Use for "smoke test my module", "does the module load", "check that my scripts run without errors", "test this NWN module in the game", and as the first test of any module before window or input tests.
---

# nwn-test-smoke

Goal: prove the module loads in a real client, its entry script runs, the objects the request names exist, and the
log has no script errors. Run `python tools/doctor.py` first (skill `nwn-test`).

## Steps

With the `nwntf` MCP tools: `build_test_module`, `run_start` (its `clicks`, `scale` and `extra_args` are the runner
parameters below), `run_status` until `VERDICT` (it runs the judge commands), `run_frame` for every frame.

1. Copy `examples/smoke-minimal/smoke_bot.nss` to a work folder outside the module, rename it (a-z 0-9 _, <= 16 chars,
   for example `mymod_smoke.nss`).
2. Set your own prefix and write the checks: [writing-a-smoke-bot.md](references/writing-a-smoke-bot.md).
3. Build the test copy (the source module is never modified):

```
python tools/make_test_mod.py --module <src.mod> --bot <a.nss> [--bot <b.nss> ...]
                              --entry <script resref> --out <dst.mod> [--config <nwntf.json>]
```

   Expect `MAKE PASS <out> scripts=<n> entry=<resref> original=<resref|-> id=<build id>`. `original=-` means the
   module had no client-enter script; otherwise that handler runs first, then the bot.
4. Run it in the framework's own client:

```
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile smoke -Module <name> -Mod <dst.mod>
```

   Add `-Hak a.hak,b.hak` (copied) or `-LinkHak name,..` / `-Tlk name,..` (from `nwn_home`) when the module needs them.
   The runner prints the game exe sha256, the window, `finished done=True|False`, its result lines and `out <folder>`.
5. Judge the run folder `<out>`:

```
python tools/result_from_log.py <out>/nwclientLog1.txt --prefix <PREFIX>
python tools/log_errors.py <out>/nwclientLog1.txt --prefix <PREFIX>
python tools/log_errors.py <out>/nwengineLog.txt --prefix <PREFIX>
```

   Run `log_errors.py` on each `nwengineLog*.txt` present. PASS needs: runner exit 0, `RESULT PASS`, `LOGERR PASS`
   on every log. The runner's exit code alone is not a PASS: it does not look for script errors in the logs.
6. If a shot was taken, open it (Read the PNG) and say what it shows.
7. Report in the format of the `nwn-test` skill: first line the FAIL lines or `FAIL: none`, then checked / not checked.

## When it fails

- `MAKE FAIL ...`, `no first signal code`, `FAIL runner_done`, `RESULT FAIL reason=...`: troubleshooting table in
  `../nwn-test/references/troubleshooting.md`.
- `LOGERR FAIL <line>: <kind>`: open that line. Report the script name; a module error is a finding, not a framework bug.
- A FAIL check: fix the module or the bot only when the user asked for fixes; otherwise report it.

## What a smoke test does not prove

That windows look right, that controls react to the mouse, that game rules give correct results beyond what the checks
read, or anything in areas the bot never visited. List those under "NOT checked".

## References

- [writing-a-smoke-bot.md](references/writing-a-smoke-bot.md): bot layout, good and bad smoke checks, timing
- Bot functions: `../nwn-test/references/bot-api.md`
