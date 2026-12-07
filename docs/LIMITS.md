# Limits

What the framework does not do, and what has not been proven. Tell the user when a request touches one of these.

## Proven and unproven setups

- Proven: Windows, single-player runs and server runs on a WSL 2 server (plain, and with NWNX and MySQL), on the game
  build named in [capabilities.md](../skills/nwn-test/references/capabilities.md), at display scale 100%, with the
  test window on a second monitor.
- Untested: a server in Docker or a VM (the examples in
  [server-block.md](../skills/nwn-test-server/references/server-block.md) were never run); a test monitor scaled above
  100% (runner and injector are per-monitor DPI aware, `doctor` warns); a single monitor (the test window on the
  primary display, where the user's real mouse also reaches the game); any other game build until the capability
  suite is rerun on it.

## Single player and server

- Without `-Server` the client loads the module single-player with `+TestNewModule`. A module that needs NWNX, a
  database or a persistent-world server runs under `-Server`
  ([skills/nwn-test-server](../skills/nwn-test-server/SKILL.md)): the user's own server, described by the `server`
  block of `nwntf.json`, which the framework starts, stops and reads but never installs or configures.
- Server mode needs a qualified game build (the runner presses Play through the input injector), a server the client
  reaches over UDP, a profile that may connect (player name, and the user's CD key file when the game is not started
  by Steam), and the server's `database` folder readable from Windows for input requests. One run per server address.

## Runs

- Every run starts with empty `database/`, `localvault/`, `servervault/`, `saves/`, `currentgame/`, `temp/`,
  `tempclient/`, `dmvault/` and `crashreport/` (a crash report found after the run is `FAIL client_crashed`) in its
  profile, and the input journal of an earlier run is removed: no persistence tests across runs. Kept:
  `settings.tml`, `nwn.ini`, `nwnplayer.ini`, `cryptographic_secret`, caches and the content folders
  (`modules/`, `hak/`, `tlk/`, `override/`, `development/`; put nothing stale there).
- `-LinkHak` / `-Tlk` hard-link from `nwn_home`: the profiles folder must be on the same volume as `nwn_home`
  (`doctor` warns, item `profiles_dir`); otherwise copy HAKs with `-Hak`.
- Every run needs `<mod>.id` next to `-Mod` (written by `tools/make_test_mod.py`); the client log must show the
  test copy's `NWNTF client entered <id>`, else `FAIL module_identity` (in server mode the join waits for that id).
- Single player: every HAK and the custom TLK that `module.ifo` names must be in the profile (given with `-Hak`,
  `-LinkHak`, `-Tlk`, or left there by an earlier run), else the run stops before the client starts.
- Parallel runs need different profiles (one lock per profile); the default run folder includes the profile name.
- At most 42 shots per run; at least 1 s between pixel codes.
- Input can drive only what the capability matrix lists as PASS; tooltips and camera zoom are SHOT_ONLY.

## Run folders

- `-Out` must be a folder below `runs_dir` (not `runs_dir` itself, no path part ending in `.` or a space).
- At start the runner empties it only when it is new, empty, or holds the marker file `.nwntf-run` (which the runner
  writes into every run folder). A folder with files and no marker (made by hand, by another tool, or by a runner
  older than the marker) is refused and left untouched: pick a new `-Out` (or MCP run name), or empty that folder
  yourself after keeping what you need. A link (junction) as `-Out` is refused; a file that cannot be deleted (held
  open) stops the run.
- A run that stops before its folder is ready writes no `runner.log` (MCP: `RUN DEAD`, reason in `<name>.mcp.log`).
