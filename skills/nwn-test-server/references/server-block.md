# The "server" block of nwntf.json

Optional. Only `run.ps1 -Server` reads it. Command lines run through `cmd.exe /c` with no window; their output goes to
`<out>/server_<what>.log`. Paths are as Windows sees them (for WSL: `\\wsl.localhost\<distro>\...`); relative paths
are taken from the folder of `nwntf.json`. One run per `address` at a time (a lock under `runs_dir`).

| Key | Required | Meaning |
|---|---|---|
| `address` | yes | `host:port` the client connects to |
| `host_command` | no | Command whose first printed word replaces the host of `address` (an address that changes per boot) |
| `logs` | yes | Server log files; the first holds the bot lines (`WriteTimestampedLogEntry`), all are sliced into the run folder |
| `status` | no | Exit 0 = the server is up. Without it the server counts as up when there is no `start` |
| `start` | no | Starts the server and may return at once; needs `ready_regex` |
| `ready_regex` | with `start` | Line that says the module is loaded; it must appear in a file listed in `logs`. .NET regex (no `(?P<..>)`), must not match empty text |
| `ready_timeout` | no | Seconds to wait for `ready_regex`, 1..3600, default 300 |
| `stop` | with `start` | Stops the server; run only when this run started it. Then the `start` process tree is ended if it still runs |
| `module_dir` + `module_name` | no, needs `start` | Copy the test module to `<module_dir>/<module_name>.mod` before `start`; `module_name` is 1..16 of letters, digits, `_ . -`; not together with `deploy` |
| `deploy` | no, needs `start` | Instead of `module_dir`: a command line with `{mod}`, replaced by the quoted test module path (passed as `%NWNTF_MOD%`, so `& \| < > ^ ( )` and brackets are safe). Only a `-Mod` or `-Out` with a quote `"` is refused |
| `database_dir` | with `-Clicks` | The server's campaign database folder as Windows sees it, for `StClick` requests (opened without SQLite locks: they do not work over a WSL or network share) |
| `password` | no | The server's player password (its `-playerpassword`), given to the client as `+password` (no spaces or quotes). Printed as `***` |
| `player_name` | no | Player name written into the profile, default `nwntf` |
| `character` | no | A `.bic` copied into the profile's `localvault/` (server vault: [server-scripts.md](server-scripts.md)) |
| `cdkey` | no | Path of the user's own `cdkey.ini`, copied into the profile (a client not started by Steam may need it to connect). Printed only as `set`. Never commit it |

The framework never installs or configures the server: the user's own scripts do that
([server-scripts.md](server-scripts.md): minimal WSL `start.sh` / `status.sh` / `stop.sh`). The client reaches a WSL 2
server over UDP only at the WSL address (NAT mode forwards TCP alone to `localhost`), hence `host_command`.

`make_test_mod.py` writes the build id of each test copy into `st_boot` and into `<copy>.id`; every run needs that
file next to `-Mod`, and the join accepts only this build: `FAIL server: runs another build (<id>), not this test module` means the
server was already up with another module (nothing is deployed to a running server). Stop it and run again.

## WSL example (placeholder paths)

```
"server": {
  "address": "wsl:5121",
  "host_command": "wsl -d <distro> -- hostname -I",
  "status": "wsl -d <distro> -- bash <server-home>/status.sh",
  "start": "wsl -d <distro> -- bash <server-home>/start.sh",
  "stop": "wsl -d <distro> -- bash <server-home>/stop.sh",
  "ready_regex": "Module loaded",
  "logs": ["\\\\wsl.localhost\\<distro>\\<server-home>\\logs.0\\nwserverLog1.txt",
           "\\\\wsl.localhost\\<distro>\\<server-home>\\nwserver.out"],
  "module_dir": "\\\\wsl.localhost\\<distro>\\<server-home>\\modules",
  "module_name": "testmod",
  "database_dir": "\\\\wsl.localhost\\<distro>\\<server-home>\\database"
}
```

`start.sh` starts `nwserver-linux -module testmod -port 5121 ...` fully detached with `setsid -f` and returns;
`status.sh` exits 0 when that pid runs; `stop.sh` ends it. Templates: [server-scripts.md](server-scripts.md).

## NWNX and a database

- `start.sh` also starts the database the module needs (or checks it runs) before `nwserver-linux`; `stop.sh` stops
  what `start.sh` started. The framework has no separate key for it.
- NWNX writes its log to the server's standard output: redirect it into a file listed in `logs`, so `log_errors.py`
  sees `nwnx_error` and `sql_error` lines.
- A bot that calls NWNX functions needs the NWNX include files (`nwnx_core.nss`, `nwnx_sql.nss`, ...) of the NWNX
  build the server runs: pass them to `make_test_mod.py` as extra `--bot` files. They come from the user's NWNX
  install; the framework does not ship them.
- Wrong database credentials do not stop the server: NWNX_SQL retries for minutes before the module loads, so the run
  ends with `no log line matched ready_regex within <n> s` and `E [..] [NWNX_SQL] ... Reconnect attempt ... failed` lines in the log.

## Docker example (placeholder paths, untested)

No Docker setup has been run with the framework. Tell the user this is a starting point, not a proven setup.

```
"server": {
  "address": "127.0.0.1:5121",
  "status": "docker inspect -f {{.State.Running}} nwserver-test | findstr true",
  "start": "docker compose -f <compose-dir>/compose.yml up -d",
  "stop": "docker compose -f <compose-dir>/compose.yml down",
  "ready_regex": "Module loaded",
  "logs": ["<server-home>/logs.0/nwserverLog1.txt"],
  "deploy": "copy /y {mod} \"<server-home>\\modules\\testmod.mod\"",
  "database_dir": "<server-home>/database"
}
```

`<server-home>` is the folder bind-mounted as the server's home, publishing UDP 5121. `nwserver-test` in `status` is
the `container_name:` of the service in `compose.yml`. The compose file sets the module the server loads to
`testmod` (for example an environment variable of the image such as `NWN_MODULE=testmod`), the name `deploy` writes.
The runner puts `{mod}` in quotes itself (a line that already has `"{mod}"` works too). A container that prints
"Module loaded" only to its console needs `docker logs` redirected into a file listed in `logs`.
