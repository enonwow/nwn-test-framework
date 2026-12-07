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

1. Add a `server` block to `nwntf.json`: [server-block.md](references/server-block.md) (keys, a WSL and a Docker example).
   `python tools/config.py` checks it; `python tools/doctor.py` checks commands, folders and logs (it runs nothing).
2. Build the test copy as usual (`make_test_mod.py`, skill `nwn-test-smoke`). The contract is the same; the runner
   deploys it under `server.module_name` (or through `server.deploy`), so the server must load that module name.
3. Run:

```
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile <name> -Module <name> -Mod <test.mod> -Server [-Clicks sdl]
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
| `server_status.log`, `server_start.log`, `server_deploy.log`, `server_host.log`, `server_stop.log` | Output of each command line |
| `join_<k>_<kind>.png` | The client before join attempt `k` (`plain`, `window`, `key`) |
| `nwclientLog1.txt`, `nwengineLog*.txt` | The client's own logs |

`log_errors.py` reports NWNX errors (`E [..] [NWNX_..]`) as `nwnx_error` and NWNX_SQL warnings and errors as
`sql_error` (not the reconnect warning NWNX_SQL logs on every first connect), next to script errors. NWNX and a
database: [server-block.md](references/server-block.md#nwnx-and-a-database).

## Input

`StClick` works the same: the bot queues requests in the campaign database `st_click`, which the server writes into
its own `database/` folder. Set `database_dir` to that folder as Windows sees it; the runner opens it without file
locks (`nolock`), because SQLite locks do not work over a WSL or network share. `-Clicks` without `database_dir` stops.

## Joining

After `+connect` the client shows the server's character list and waits for Play. A bot cannot press it. The runner
pushes, every 12 s, a plain SDL click on Play, then SDL window events (shown, exposed, enter, focus gained) and a
click, then Enter, and stops when `st_boot` logs `NWNTF client entered` on the server (or a pixel code appears).
It never takes the foreground. In the proof runs the first plain click entered; the `join_*.png` frames show where it
stopped when none does.

## When it fails

| Line | Cause |
|---|---|
| `FAIL server: start exit <n>` / `not ready after <n> s` | `server_start.log`; the regex never matched a line of `logs` |
| `Could not translate address.` on every `join_*.png` | The client may not connect: no player name, or no CD key outside Steam (`cdkey`) |
| `FAIL server: the client did not enter the module (join)` | Open the `join_*.png` frames: wrong address, password, missing HAKs (`-LinkHak`), or Play never accepted |
| Bot lines missing | The bot log is not the first entry of `logs`, or the server writes it elsewhere |

## References

- [server-block.md](references/server-block.md): every key, a WSL and a Docker example
- Runner options: `../nwn-test/references/config.md`
