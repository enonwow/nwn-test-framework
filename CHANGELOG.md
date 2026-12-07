# Changelog

## 0.1.0 (unreleased)

First release. Proven on Windows 11, one game build (named in the header of
`skills/nwn-test/references/capabilities.md`), display scale 100%, test window on a second monitor. See `docs/LIMITS.md`.

- Runner (`runner/run.ps1`): its own game client on an isolated profile per run, window placement, pixel-code shots,
  bursts and films, HAK / TLK copy or hard link with a fast failure when the module needs one that was not given, a
  lock per profile, a run folder under `runs_dir`; its exit code is the verdict (bot checks, frames, input requests,
  engine and script errors in the logs), with `runner.log` and `result.txt` in the run folder.
- Bot API (`nss/lib_selftest`): checks, summary, shots, NUI window checks, input requests, TLK text checks.
- Module builder (`tools/make_test_mod.py`): a test copy with the bot on client enter, a build id, the HAKs and TLK
  the module needs; the source module is never modified.
- SDL input injector (`input/`): clicks, hover, drag, wheel, keys and typing into the runner's own client only, behind
  identity, profile, monitor, size, exe-hash and request guards; never the user's mouse or keyboard. Antivirus note
  in `skills/nwn-test-input/references/sdl-guards.md`.
- Game build qualification (`tools/qualify.py`): one passing input run admits a build for real input and server mode.
- Checks: `result_from_log`, `log_errors` (with a baseline of known lines), `shots_check`, `click_marks`, `doctor`,
  `config`; every tool prints its usage with `--help`.
- Examples: `examples/smoke-minimal` (the first run) and `examples/nui-window` (a NUI window driven by input).
- Capability suite (`suites/capability`): proves per kind of element what input can drive and writes the matrix,
  with the setup it is proven for. Proven: the NUI controls, world clicks and panel keys marked PASS there.
- Review gates: `analysis_check` for the agent's `ANALYSIS.md`, `review_check` for an independent `REVIEW.md`.
- Server mode (`run.ps1 -Server`, the `server` block of `nwntf.json`): the client joins the user's own server, the
  runner starts, deploys, reads and stops only what it started. Proven on a WSL 2 server, plain and with NWNX and
  MySQL; Docker and VM untested.
- MCP server (`mcp_server/`): doctor, build, run, status with the verdict, frames, the capability matrix; run state
  is in files and survives an MCP restart (a run still going is ended with the server: kill-on-close job).
- Verdict files (`skills/nwn-test/references/fail-codes.md`): `result.txt` line 1 `RESULT PASS|FAIL fails= prefix=
  module_sha256= build=` and one line per FAIL code, `runner.log` ending `RUNNER EXIT 0|1`; run folders carry a
  `.nwntf-run` marker and a folder without it is never emptied; `<mod>.id` is checked against the client log.
- Claude Code plugin with skills `nwn-test`, `nwn-test-smoke`, `nwn-test-window`, `nwn-test-input`, `nwn-test-review`,
  `nwn-test-server`, their references and eval cases (`docs/EVALS.md`).
- Docs for people in `docs/` (setup, configuration, limits, architecture, MCP, evals); MIT license.
- Repository gates: size check, secret scan, unit tests, runner tests, CI; in-game fault injection in `tests/faults`
  (bot FAIL, no done, script error, missing shot, missed click, refused click, unserved and badly named requests,
  stale build, old run folder, missing HAK).
