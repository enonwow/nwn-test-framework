---
name: nwn-test-window
description: Tests NUI windows of a Neverwinter Nights Enhanced Edition module with nwn-test-framework - opens each window state by script, checks the window was built and kept its size (StWindowOk), takes one shot per state with StShot at UI scale 1.0 and other scales, and requires opening every shot before any verdict. Use for "screenshot my NUI window", "check the window at UI scale 1.3", "does the window open", "verify the window layout".
---

# nwn-test-window

Prerequisite: a smoke bot of this module that reaches `RESULT PASS` (skill `nwn-test-smoke`).

## Plan the states first

List every state of each window in scope: opened, empty, filled, each tab, selected row, error or disabled state,
confirmation popup. One shot per state; at most 42 shots per run. Write the list down; it becomes the report's
checked / not checked part.

## Bot pattern

Open each state by script (call the module's own open function or `ExecuteScript` of its script; drive controls by
setting the binds or calling the event handler the window uses), then after a delay:

```
StShot("<state_name>", "<window id>");   // StWindowOk first, then shot line + code
```

- Wait >= 0.5 s after opening before `StShot` / `StWindowOk` (the geometry bind is filled by then); >= 1 s between shots.
- Shot names: 1..40 characters of `A-Z a-z 0-9 _ . -` (else `FAIL shot_valid`); log line `<P> shot <name> code <N>`.
- `StWindowOk` also catches a window that changed size between two checks of the same token
  (`FAIL window_fixed_size`). Call it before and after an action to prove the size stayed.
- End with `StDone()`.

Details and code: [nui-windows.md](references/nui-windows.md). A complete example: `examples/nui-window` (its README).

## Run at each scale

With the `nwntf` MCP tools: `build_test_module`, `run_start` (its `clicks`, `scale` and `extra_args` are the runner
parameters below), `run_status` until `VERDICT` (the runner's verdict), `run_frame` for every frame.

```
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile win -Module <name> -Mod <dst.mod> -Scale 1.0
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile win -Module <name> -Mod <dst.mod> -Scale 1.3
```

Each scale gets its own default run folder (`<module>_<profile>_ui<scale>_<w>x<h>`). `-Width` / `-Height` set the client size
(default 1280 x 960). Run the scales one after the other on one profile, or in parallel on two profiles.

## Judge

1. `result_from_log.py`, `log_errors.py` (client and engine logs), `shots_check.py` as in skill `nwn-test`.
2. Open every `sig_*.png` yourself (Read the file) before saying anything passed. A PASS line of `StWindowOk` says
   only that a geometry exists; the shot shows whether the window is really there and readable.
3. For each shot write what it shows and every defect you see: [screenshots.md](references/screenshots.md).
4. Compare the same state across scales: nothing cut off, overlapping or outside the window.

## Report

First line: FAIL lines or `FAIL: none`. Then a table `shot | state | scale | defects (or none)` for every shot,
then NOT checked: states without a shot, scales not run, anything only checked by script (no real mouse).

## References

- [nui-windows.md](references/nui-windows.md): driving NUI windows from the bot, window checks, limits
- [screenshots.md](references/screenshots.md): shot files, what to look for, burst and film
- Pixel codes and file names: `../nwn-test/references/pixel-protocol.md`
