# A server run: what the runner does and leaves

## Order of a `-Server` run

- runs `status`; when it fails, deploys the test copy, runs `start` and waits for `ready_regex` in any server log
  (`ready_timeout` seconds). A server that is already up is used as it is: nothing is deployed to it;
- writes the player name into the profile, copies `character` to `localvault/` and `cdkey` to `cdkey.ini`;
- starts its own client with `+connect <address>` (and `+password`), then joins (below);
- at the end ends the client at once (no WM_CLOSE: nwmain crashes on that exit while joined, which would be
  `FAIL client_crashed`) and runs `stop` only when this run started the server.

## Joining

After `+connect` the client shows the server's character list and waits for Play. A bot cannot press it. The runner
pushes join attempts, the first after 10 s, then every 12 s, in the order plain click, plain click, window events and
a click (twice), window events and Enter (twice), and stops when
`st_boot` logs `NWNTF client entered <id>` with the build id of `-Mod`. It never takes the foreground. In the proof
runs the first plain click entered. These clicks go through the input injector: that is why server mode needs a
qualified game build even without `-Clicks`.

## Run folder files

| File | What |
|---|---|
| `nwserverLog<i>.txt` | What server log `i` of `logs` got during this run (1 = the bot log) |
| `server_<what>.log` | Output of each command line (`status`, `start`, `deploy`, `host`, `stop`) |
| `join_<k>_<kind>.png` | The client before join attempt `k` (`plain`, `window`, `key`) |
| `runner.log`, `result.txt`, `bot_result.txt` | The runner's output (last line `RUNNER EXIT <code>`), its verdict, the bot's tally; the runner's lines are also appended to `nwserverLog1.txt` |
| `nwclientLog1.txt`, `nwengineLog.txt` | The client's own logs; the first is empty (0 bytes) in server mode |

`log_errors.py` reports NWNX errors as `nwnx_error` and NWNX_SQL warnings and errors as `sql_error` (not the
reconnect warning of every first connect). `StClick` requests go through the server's campaign database:
`database_dir` in [server-block.md](server-block.md).

## Judging a folder again by hand

The bot runs on the server, so its `PASS` / `FAIL` / `shot` lines are in the server log (the first entry of `logs`):

```
python tools/result_from_log.py <out>/nwserverLog1.txt --prefix <PREFIX>
python tools/log_errors.py <out>/nwserverLog1.txt --prefix <PREFIX>
```

Run `log_errors.py` on every `nwserverLog<i>.txt` and on `nwengineLog.txt` too (not on the empty `nwclientLog1.txt`,
which it fails as an empty log).
