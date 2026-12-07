# MCP server

`mcp_server/nwntf_mcp.py` offers the framework's command line tools to any MCP client (stdio). It adds no
logic: every tool calls the same script an agent would run by hand. The skills still explain how to write a bot.

## Register

The server works on a clone of this repository: the folder with `nwntf.json`, the profiles and the run folders.

- Claude Code plugin: the plugin starts the server by itself. Set the environment variable `NWNTF_HOME` to the
  clone and restart Claude Code. Without it every tool answers how to set it up.
- Any other client, or no plugin: start the server from the clone, no variable needed:

```
pip install -r requirements.txt
claude mcp add nwntf -- python <clone>/mcp_server/nwntf_mcp.py
```

Other clients: a stdio server with command `python` and argument `<clone>/mcp_server/nwntf_mcp.py`.

## What MCP covers

- MCP tools: setup check, building the test copy, starting a run, status and verdict, listing and opening frames,
  the capability matrix.
- Command line only: qualifying a game build (`tools/qualify.py`), click marks (`tools/click_marks.py`), the review
  gates (`tools/analysis_check.py`, `tools/review_check.py`), the capability suite, `-ShotPattern`.

## Tools

| Tool | Does |
|---|---|
| `doctor` | `tools/doctor.py`: the setup check; call it first |
| `build_test_module` | `tools/make_test_mod.py`: test copy in `<runs_dir>/mods/<name>.mod`; `MAKE PASS` names its HAKs and TLK |
| `run_start` | starts `runner/run.ps1` in the background and returns `RUN STARTED` at once (`RUN BUSY` while that name runs) |
| `run_status` | the run state (table below); when finished, the runner's verdict |
| `run_frames` | the file names of every `.png` of a run |
| `run_frame` | one frame as a picture: JPEG; `png=True` lossless; `crop=[x, y, width, height]` in frame pixels |
| `capabilities` | the capability matrix |

## A run

1. `build_test_module(module, bots, entry, name)`; paths are absolute. The module name the client loads is `name`.
2. `run_start(name, mod, clicks, scale, timeout, profile, server, extra_args)`:
   - `clicks`: `""`, `"dry"` or `"sdl"`; `scale`: UI scale such as `"1.3"`; `timeout`: seconds (default 300). A
     timeout other than 300 is passed as `-Timeout`, which also bounds the wait for the first pixel code (else 120 s).
   - `profile`: the test profile folder; default: the run name, so two runs with different names never share a profile.
   - `server=True` adds `-Server`: the module runs on the user's own server from the `server` block of `nwntf.json`
     (skills/nwn-test-server); the runner then reads the bot lines from `nwserverLog1.txt`.
   - `extra_args`: more runner parameters from an allow-list: `-Hak -SdlPlan -Baseline -LinkHak -Tlk -Language -Width
     -Height -X -Y -Frames -Record -Every -Diag` (for example `["-LinkHak", "a,b", "-Tlk", "t", "-Width", "1920"]`);
     relative paths are taken from the clone. Anything else is refused and named in the answer.
     Every runner parameter: skills/nwn-test/references/config.md.
   - The run folder is `<runs_dir>/<name>`. A folder that is not empty and has no `.nwntf-run` marker is refused
     and nothing in it is deleted ([LIMITS.md](LIMITS.md#run-folders)).
3. `run_status(name)` every 10 to 20 seconds until it no longer starts with `RUN RUNNING`.
4. Read the last line: `VERDICT PASS|FAIL`. PASS needs both the last line of `runner.log`, `RUNNER EXIT 0`, and line 1
   of `result.txt`, `RESULT PASS ...` (the runner's own verdict; nothing is recomputed). The FAIL codes:
   [fail-codes.md](../skills/nwn-test/references/fail-codes.md).
5. `run_frame` for every frame before saying anything about how a window looks.

## Run states

| `run_status` answer | Means |
|---|---|
| `RUN UNKNOWN <name>` | no such run: no `runner.log` and no `<runs_dir>/<name>.mcp.json` |
| `RUN RUNNING` | the runner process of `<name>.mcp.json` (same pid and start time) is alive; the last runner lines follow |
| `RUN FINISHED` | the last line of `runner.log` is `RUNNER EXIT <n>`: runner lines, `result.txt`, frames, `VERDICT PASS|FAIL` |
| `RUN DEAD <name>` | the runner is gone without a `RUNNER EXIT` line; the last lines of `runner.log` and of `<name>.mcp.log` follow |

`RUN DEAD` causes: the runner stopped before its run folder was ready (configuration, a missing `<mod>.id`, a busy
profile or server, a refused `-Out`: then there is no `runner.log` and the reason is in `<name>.mcp.log`, the
runner's console); it was ended at timeout + 300 s (+ 3600 s with `server=True`); or the MCP server that started it
stopped. Fix the cause, then `run_start` the same name again.

## Limits

- Names (`name`, `profile`, `frame`) are plain folder or file names; paths are refused. `mods` and `qualify` are
  reserved run names.
- One run per name at a time: `run_start` answers `RUN BUSY` while the earlier run is alive.
- The runner runs in a kill-on-close job of the MCP server: when the server stops (for example the MCP client was
  restarted), its runs and their game clients end and show `RUN DEAD`. The state files (`runner.log`, `result.txt`,
  `<name>.mcp.json`, `<name>.mcp.log`) stay, so a finished run is still `RUN FINISHED` after a restart.
- Input is still requested by the bot (`StClick`); there is no "click at x,y" tool.
