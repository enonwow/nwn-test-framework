---
name: nwn-test-server
description: Runs a Neverwinter Nights Enhanced Edition module test on the user's own game server (nwserver in WSL, proven; Docker or a VM, untested examples; with or without NWNX and a database) instead of single player, with nwn-test-framework's run.ps1 -Server and the "server" block of nwntf.json. Use for "my module needs NWNX", "test on my persistent world server", "the module uses MySQL or NWNX plugins", "connect the test client to my server", and when single player cannot load the module.
---

# nwn-test-server

Goal: the same bot, checks and frames as a single-player run, but the module runs on the user's own server and the
framework's client joins it with `+connect`. The framework installs and configures nothing on the server: it runs the
user's own command lines, copies the test module where the server loads it, reads the server logs and stops only a
server it started itself.

Proven only on a WSL 2 server (plain, and with NWNX and MySQL). Docker and VM setups are untested examples: say so
to the user before they rely on one, and treat the first run there as a trial ([LIMITS](../../docs/LIMITS.md)).

## Steps

0. The game build must be qualified first: the runner presses Play through the input injector, so every `-Server`
   run of an unqualified build stops with `input injection refused`. Qualify once, single-player, with any stock
   module (it starts the game: tell the user): `python tools/qualify.py --module "<nwn_root>/data/mod/<any>.mod"`.
   `python tools/doctor.py` warns when a `server` block exists and the build is not qualified.
1. Add a `server` block to `nwntf.json`: [server-block.md](references/server-block.md) (keys, WSL and Docker
   examples); script templates: [server-scripts.md](references/server-scripts.md). `python tools/config.py` checks
   the block; `python tools/doctor.py` checks commands, folders and logs (it runs nothing).
2. Build the test copy with `make_test_mod.py` (skill `nwn-test-smoke`); keep its `<copy>.id` next to it. NWNX
   includes: pass them as extra `--bot` files. The runner deploys the copy under `server.module_name` (or
   `server.deploy`): the server must load that module name.
3. Run (the client needs the module's HAKs and TLK, as in single player):

```
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile <name> -Module <name> -Mod <test.mod> -Server
    [-LinkHak <hak>,..] [-Tlk <tlk>] [-Clicks sdl]
```

   MCP: `run_start(..., server=True)`. What the runner does, how it joins, the run folder files:
   [server-run.md](references/server-run.md).
4. Judge like any run: the runner's exit code is the verdict (skill `nwn-test`); the bot lines are in
   `nwserverLog1.txt`. Open every frame, `join_*.png` too. Report in the format of skill `nwn-test`.

## When it fails

| Line | Cause |
|---|---|
| `input injection refused: game exe sha256 ... is not in qualified_exe_sha256` | Step 0: qualify the build single-player |
| `FAIL server: start command exited with <n>` / `deploy command exited with <n>` | `server_start.log` / `server_deploy.log` |
| `no log line matched ready_regex within <n> s; status exit 0` | The server runs: the regex matched no line of `logs` |
| `...; status exit <n>: the server is not running` | It died while loading, or `start.sh` did not detach it |
| `FAIL server: runs another build (<id>)` | The server was up with another module: stop it, run again |
| `FAIL server: <address> in use by another run` (console only, no run folder) | One run per server at a time |
| `Could not translate address.` on every `join_*.png` | No player name, or no CD key outside Steam (`cdkey`) |
| `Your CD Key is still in use` on `join_*.png` | Another client holds the same key: close it, wait 5 minutes |
| `FAIL server: the client did not enter the module (join)` | `join_*.png`: address, password, missing HAKs (`-LinkHak`) |
| Bot lines missing | The bot log is not the first entry of `logs` |

## References

- [server-block.md](references/server-block.md): the `server` keys, WSL and Docker examples
- [server-scripts.md](references/server-scripts.md): start, status, stop scripts; database; vaults; client content
- [server-run.md](references/server-run.md): order of a run, joining, run folder files, judging by hand
