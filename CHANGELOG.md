# Changelog

## 0.1.0 (unreleased)

- Repository skeleton: plugin manifest, size gate, secret scan, unit tests, CI.
- Server mode, proven on a WSL 2 server, plain and with NWNX and MySQL (UI 1.0 with SDL clicks, UI 1.3 dry): optional
  `server` block in `nwntf.json`, `run.ps1 -Server` (status, start with a ready regex, deploy, `+connect`, join
  without focus, stop only what the run started), server log slices `nwserverLog<i>.txt`, `log_errors` kinds
  `nwnx_error` / `sql_error`, `StClick` through the server's database folder (no SQLite locks), the injector admits
  `+connect` command lines, MCP `run_start(server=True)`, `doctor` checks the block, skill `nwn-test-server`.
- Server mode hardening: a failed or hung `deploy` or module copy stops the run before `start`; each test copy has a
  build id (`st_boot` marker and `<copy>.id`) and the join refuses a server that runs another build; `-Mod` / `-Out`
  with cmd.exe syntax are refused and `{mod}` is quoted; command timeouts and the stop end whole process trees; the
  run's server state exists before `start` (a throw or Ctrl+C still stops it) and a failing stop keeps the verdict;
  one run per server address; `start` needs `stop`, `deploy` / `module_dir` need `start`; `ready_regex` must not
  match empty text or use `(?P<`; relative server paths; `config.py` masks `password` and `cdkey`; `log_errors`
  reads coloured and `docker compose` prefixed lines and level `F`; a recreated log is read from its start;
  `input_touched_user` names where it tripped; `runner.log` in the run folder.
