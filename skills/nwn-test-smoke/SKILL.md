---
name: nwn-test-smoke
description: Writes, builds, runs and judges a smoke test of a Neverwinter Nights Enhanced Edition module with nwn-test-framework, from the module file to a PASS and a report. Use for "smoke test my module", "does the module load", "check that my scripts run without errors", "test this NWN module in the game", and as the first test of any module before window or input tests.
---

# nwn-test-smoke

Goal: prove the module loads in a real client, its entry script runs, the objects the request names exist, and the
log has no script errors. Commands run in PowerShell from the root of the framework clone.

## First run on a clean machine

Prove the setup on a stock module before touching the user's module (tell the user: `qualify` and the run start
the game). Stock modules: `<nwn_root>/data/mod/*.mod`. The path may contain spaces; `-Module` is a plain name.

```
copy nwntf.example.json nwntf.json   # set nwn_root, nwn_home, script_compiler (ask the user for the paths)
python tools/doctor.py               # until no DOCTOR FAIL; every line: ../nwn-test/references/doctor.md
$src = "<nwn_root>\data\mod\Contest Of Champions 0492.mod"
python tools/qualify.py --module $src   # once per game build; needed for -Clicks sdl and -Server
python tools/make_test_mod.py --module $src --bot examples/smoke-minimal/smoke_bot.nss --entry smoke_bot --out runs/mods/smoke.mod
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile smoke -Module smoke -Mod runs/mods/smoke.mod
$LASTEXITCODE                         # 0 = PASS; run folder: the runner's "out <folder>" line
# a folder of an older runner (no .nwntf-run marker) is refused: pass -Out runs/<new name>
```

## Steps for the user's module

With the `nwntf` MCP tools: `build_test_module`, `run_start` (`clicks`, `scale`, `profile`, `extra_args` map to the
runner parameters below), `run_status` until `VERDICT`, `run_frame` for every frame.

1. Copy `examples/smoke-minimal/smoke_bot.nss` to a work folder outside the module, rename it (a-z 0-9 _, <= 16 chars,
   for example `mymod_smoke.nss`).
2. Set your own prefix and write the checks: [writing-a-smoke-bot.md](references/writing-a-smoke-bot.md).
3. Build the test copy (the source module is never modified):

```
python tools/make_test_mod.py --module <src.mod> --bot <a.nss> [--bot <b.nss> ...] --entry <resref> --out <dst.mod>
```

   Expect `MAKE PASS <out> scripts=<n> entry=<resref> original=<resref|-> id=<build id> haks=<names|-> tlk=<name|->`;
   `original=-` means the module had no
   client-enter script. Includes inside HAKs: [config.md](../nwn-test/references/config.md#compilers).
4. Run it, with every HAK and the TLK the `MAKE PASS` line names (the runner stops at once when one is missing):

```
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile smoke -Module <name> -Mod <dst.mod> [-LinkHak a,b] [-Tlk t]
```

   `-LinkHak` / `-Tlk` hard-link from `nwn_home`; `-Hak <file>,..` copies HAK files. All options: config.md.
5. Judge: the runner's exit code is the verdict (skill `nwn-test`, step 4); `result.txt` and the FAIL lines say why.
   A module script error is a finding, not a framework bug; known missing-resource lines: `run.ps1 -Baseline <file>`
   ([fail-codes.md](../nwn-test/references/fail-codes.md#-baseline)).
6. Open every frame of the run folder (Read each PNG) and say what it shows.
7. Report in the format of skill `nwn-test`: first line every FAIL line (runner, `RESULT`, `LOGERR`, `POSTCHECK`) or
   exactly `FAIL: none`; then Checked (each check and how), Run (module, exe sha256, UI scale, window, `-Clicks`,
   run folder), NOT checked.

## When it fails

- `MAKE FAIL ...`, `no first signal code`, `FAIL runner_done`, `RESULT FAIL reason=...`: troubleshooting table in
  `../nwn-test/references/troubleshooting.md`.
- `LOGERR FAIL <line>: <kind>`: open that line. Report the script name.
- A FAIL check: fix the module or the bot only when the user asked for fixes; otherwise report it.

## What a smoke test does not prove

That windows look right, that controls react to the mouse, that game rules give correct results beyond what the checks
read, or anything in areas the bot never visited. List those under "NOT checked". One system of the module, driven
like a player: [system-test-bot.md](references/system-test-bot.md).

## References

- [writing-a-smoke-bot.md](references/writing-a-smoke-bot.md): bot layout, good and bad smoke checks, timing
- [system-test-bot.md](references/system-test-bot.md): a longer bot for one system of the module
- Bot functions: `../nwn-test/references/bot-api.md`
