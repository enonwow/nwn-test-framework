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

## Tools

| Tool | Does |
|---|---|
| `doctor` | `tools/doctor.py`: the setup check; call it first |
| `build_test_module` | `tools/make_test_mod.py`: test copy of a module, written to `<runs_dir>/mods/<name>.mod` |
| `run_start` | starts `runner/run.ps1` in the background and returns at once |
| `run_status` | `RUN RUNNING` with the last runner lines, or `RUN FINISHED` with the verdict |
| `run_frames` | frame file names of a run |
| `run_frame` | one frame as a picture (JPEG) |
| `capabilities` | the capability matrix |

## A run

1. `build_test_module(module, bots, entry, name)`; the `MAKE PASS` line names the test module.
2. `run_start(name, mod, clicks)`; `clicks` is `""`, `"dry"` or `"sdl"`. `server=True` adds `-Server`: the module runs
   on the user's own server from the `server` block of `nwntf.json` (skills/nwn-test-server); `doctor` checks that block.
   The verdict then reads the bot lines from `nwserverLog1.txt` and runs `log_errors` on every server log slice too.
3. `run_status(name, prefix)` every 10 to 20 seconds until it no longer starts with `RUN RUNNING`.
4. Read the last line: `VERDICT PASS` needs runner exit 0, `RESULT PASS` and no `LOGERR FAIL` in any log.
5. `run_frame` for every frame before saying anything about how a window looks.

## Limits

- Names (`name`, `profile`, `frame`) are plain folder or file names; paths are refused.
- One run per name at a time: `run_start` answers `RUN BUSY` while the earlier run has no exit line.
- A server stopped in the middle of a run leaves that run without an exit line; start the next run under a new name.
- Input is still requested by the bot (`StClick`); the server has no "click at x,y" tool.
