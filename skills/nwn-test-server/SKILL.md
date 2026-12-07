---
name: nwn-test-server
description: Runs a Neverwinter Nights Enhanced Edition module test on the user's own game server (nwserver in WSL, Docker or a VM, with or without NWNX and a database) instead of single player, with nwn-test-framework's run.ps1 -Server and the "server" block of nwntf.json. Use for "my module needs NWNX", "test on my persistent world server", "run the bot against my local server", "the module uses MySQL or NWNX plugins", "connect the test client to my server", and when single player cannot load the module.
---

# nwn-test-server

Goal: the same bot, checks and frames as a single-player run, but the module runs on the user's own server and the
framework's client joins it with `+connect`. Run `python tools/doctor.py` first (skill `nwn-test`).

The framework installs and configures nothing on the server. It runs the user's own command lines, copies the test
module where the server loads it, reads the server logs and stops only a server it started itself.

## Steps

1. Add a `server` block to `nwntf.json`: [server-block.md](references/server-block.md) (keys, WSL and Docker
   examples); script templates: [server-scripts.md](references/server-scripts.md). `python tools/config.py` checks
   the block; `python tools/doctor.py` checks commands, folders and logs (it runs nothing).
2. Build the test copy with `make_test_mod.py` (skill `nwn-test-smoke`); keep its `<copy>.id` next to it. The
   runner deploys it under `server.module_name` (or `server.deploy`): the server must load that module name.
3. Run (the client needs the module's HAKs and TLK, as in single player):

```
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile <name> -Module <name> -Mod <test.mod> -Server
    [-LinkHak <hak>,..] [-Tlk <tlk>] [-Clicks sdl]
```

   MCP: `run_start(..., server=True)`. The runner:
   - runs `status`; when it fails, deploys the test copy, runs `start` and waits for `ready_regex` in any server log
     (`ready_timeout` seconds). A server that is already up is used as it is: nothing is deployed to it;
   - writes the player name into the profile, copies `character` to `localvault/` and `cdkey` to `cdkey.ini`;
   - starts its own client with `+connect <address>` (and `+password`), then joins (below);
   - at the end closes the client and runs `stop` only when this run started the server.
4. Judge the run folder like any run, plus the server slices:

```
python tools/result_from_log.py <out>/nwserverLog1.txt --prefix <PREFIX>
python tools/log_errors.py <out>/nwserverLog1.txt --prefix <PREFIX>      (and every nwserverLog<i>.txt, nwclientLog1.txt)
```

   The bot runs on the server, so its `PASS`/`FAIL`/`shot` lines are in the server log (the first entry of `logs`).

## Run folder files

| File | What |
|---|---|
| `nwserverLog<i>.txt` | What server log `i` of `logs` got during this run (1 = the bot log) |
| `server_<what>.log` | Output of each command line (`status`, `start`, `deploy`, `host`, `stop`) |
| `join_<k>_<kind>.png` | The client before join attempt `k` (`plain`, `window`, `key`) |
| `runner.log`, `nwclientLog1.txt` | The runner's output; the client's own log |

`log_errors.py` reports NWNX errors as `nwnx_error` and NWNX_SQL warnings and errors as `sql_error` (not the
reconnect warning of every first connect). `StClick` requests go through the server's campaign database:
`database_dir` in [server-block.md](references/server-block.md).

## Joining

After `+connect` the client shows the server's character list and waits for Play. A bot cannot press it. The runner
pushes, every 12 s, a plain SDL click on Play, then SDL window events and a click, then Enter, and stops when
`st_boot` logs `NWNTF client entered <id>` with the build id of `-Mod`. It never takes the foreground. In the proof
runs the first plain click entered.

## When it fails

| Line | Cause |
|---|---|
| `FAIL server: start command exited with <n>` / `deploy command exited with <n>` | `server_start.log` / `server_deploy.log` |
| `no log line matched ready_regex within <n> s; status exit 0` | The server runs: the regex matched no line of `logs` |
| `...; status exit <n>: the server is not running` | It died while loading, or `start.sh` did not detach it |
| `FAIL server: runs another build (<id>)` | The server was up with another module: stop it, run again |
| `FAIL server: <address> in use by another run` | One run per server at a time |
| `Could not translate address.` on every `join_*.png` | No player name, or no CD key outside Steam (`cdkey`) |
| `Your CD Key is still in use` on `join_*.png` | Another client holds the same key: close it, wait 5 minutes |
| `FAIL server: the client did not enter the module (join)` | `join_*.png`: address, password, missing HAKs (`-LinkHak`) |
| Bot lines missing | The bot log is not the first entry of `logs` |
