# Changelog

## 0.1.0 (unreleased)

- Repository skeleton: plugin manifest, size gate, secret scan, unit tests, CI.
- Server mode (not yet proven in a game): optional `server` block in `nwntf.json`, `run.ps1 -Server` (status, start
  with a ready regex, deploy, `+connect`, join without focus, stop only what the run started), server log slices
  `nwserverLog<i>.txt`, `log_errors` kinds `nwnx_error` / `sql_error`, `StClick` through the server's database
  folder (no SQLite locks), the injector admits `+connect` command lines, MCP `run_start(server=True)`, `doctor`
  checks the block, skill `nwn-test-server`.
