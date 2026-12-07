# Capability suite

Proves, per capability, whether SDL input from the runner can drive that kind of element in a real client, and writes
the matrix `skills/nwn-test/references/capabilities.md`. It is a client of the framework: it uses only
`tools/make_test_mod.py`, `runner/run.ps1`, `#include "lib_selftest"`, `tools/result_from_log.py` and the log lines.

No testbed module is shipped. The bots run in a test copy of any module, create what they need by script (their own NUI
windows, a stock signpost `plc_signpost` and commoner `nw_commale` near the player) and never set the camera by script.

## Run

```
powershell -ExecutionPolicy Bypass -File suites/capability/run_suite.ps1 -Module <src.mod> [-Clicks sdl|dry] [-Profile capability]
```

`-Clicks sdl` (default) needs a qualified game exe (`python tools/qualify.py`); only it rewrites the committed matrix
(a dry run writes `capabilities.md` into its run folder). The test copy goes to `<runs_dir>/mods/cap.mod`. Start with `-Clicks dry` and
`python tools/click_marks.py <run folder>`: every cross on `marks/sheet.png` must sit on its target. All screen points are
first guesses for 1280x960 at UI scale 1.0, in one marked constants block per file (`cap_nui`, `cap_world`, `cap_panels`).

## Files

| File | Content |
|---|---|
| `cap_main.nss` | Entry (prefix `CAP`): sets the module NUI, GUI and chat events to `cap_ev`, runs the groups in order |
| `cap_inc.nss` | Result helpers (`CapResult`, `CapShotOnly`, `CapSkip`) and the group chain `CapNext` |
| `cap_ev.nss` | The one event script: NUI events, GUI events, chat, placeable used, creature conversation |
| `cap_nui.nss` | NUI group: one window `capwin`, rebuilt per control at the same geometry |
| `cap_world.nss` | World group: placeable, NPC, ground click, key W, wheel zoom |
| `cap_panels.nss` | Panel group (last): keys I, C, B, J, M, chat, Escape |
| `run_suite.ps1` | Build, one run, judge, matrix |
| `gen_caps.py` | Log to matrix (stdlib only); test `tests/suites/test_gen_caps.py` |

## Reading the matrix

| State | Meaning |
|---|---|
| PASS | input sent and its effect read back by script (event or bind value, position, chat text) |
| FAIL | the suite could not set up the check (window or object not made): fix the suite, not a capability gap |
| UNSUPPORTED | precondition fine, input sent, no effect; the note says what was sent |
| SHOT_ONLY | no readback exists (tooltip, wheel zoom, Escape menu): open the click frames |
| NOT_RUN | skipped, no result in the log, or a dry run (a dry run sends no input, so it proves nothing) |

The matrix holds the game exe sha256 it was made for; a new game build needs a new run. UNSUPPORTED can also mean a
wrong screen point: check the `click_<id>_<name>_before.png` frame before calling it a gap.

## Adding a capability

1. Add a step to the group file: a name `nui_*`, `world_*` or `panel_*`, the input (`StClick`), a wait, and a check that
   calls `CapResult(name, precondition, effect, what was sent, info)`; put new screen points in the constants block.
2. Without a readback use `CapShotOnly`; for a step that cannot run use `CapSkip`. Both work in dry mode.
3. Add the name and a short description to `CAPS` in `gen_caps.py` (`test_list_matches_bots` checks both lists).
4. Update the group's timeline comment; stay under 42 `StShot` calls in total.
