---
name: nwn-test-input
description: Drives real mouse and keyboard input into the framework's own Neverwinter Nights client (click, hover, drag, wheel, typing, keys) through StClick requests and that client's SDL queue, never the user's mouse or keyboard, and verifies each effect. Use for "click the button in my NUI window", "type into the field", "test the tooltip on hover", "drag the slider", qualifying a new game build, or when a run reports input injection refused, input_touched_user or an sdl FAILED line.
---

# nwn-test-input

Prerequisite: a bot that reaches `RESULT PASS` and shows the window (skills `nwn-test-smoke`, `nwn-test-window`).

## Rule

A delivered event is not proof. The runner reports that events were queued; whether the control reacted is unknown
until the bot checks the effect (a bind value, a variable, an object, the window state) and a shot shows it. Every
`StClick` request is followed, after a delay, by a `StCheck` of its effect and usually a `StShot`.

Before promising that something can be driven, read `../nwn-test/references/capabilities.md`. It is proven only for
the setup in its header (exe sha256, UI scale, window, display scale); elsewhere, and for anything not PASS, say
"will try, effect checked by the bot", not "supported".

Template: `examples/nui-window` (button, checkbox, typing, `#key:Backspace`, every check reads the effect).

## Modes

| `-Clicks` | What happens per `StClick` request | `StClickDry()` |
|---|---|---|
| (none) | nothing; requests are not served | TRUE |
| `dry` | one shot `click_<id>_<name>.png`, no input | TRUE |
| `sdl` | frame before, events into this client's own SDL queue, wait, frame after | FALSE |

Start with `-Clicks dry` and `tools/click_marks.py` to prove every point is on its control, then run `-Clicks sdl`.
When `StClickDry()` is TRUE the bot performs the step by script so the rest of the run still works.

## Requests

`StClick(x, y, "<name>", "<txt>", nHover, x2, y2)`; forms and coordinates: [input-actions.md](references/input-actions.md).

| `sTxt` | Action |
|---|---|
| `""` | left click at x,y |
| `"#hover"` | move to x,y, wait max(nHover, 400) ms, shot |
| `"#drag"` | press at x,y, release at x2,y2; nHover = ms held |
| `"#wheel"` | wheel at x,y; nHover = wheel steps, -10..10, not 0 |
| `"#key:<name>"` | one key (names in input-actions.md) |
| any other text | click into the field, End, nHover x Backspace (0 = 12, at most 200), type the text |

## Game build qualification

`-Clicks sdl` runs only when the game exe's sha256 is in `qualified_exe_sha256` of `nwntf.json`; otherwise the runner
stops with `input injection refused: ...`. Qualify the installed build once:

```
python tools/qualify.py --module <src.mod> [--profile <name>]
```

It builds a test copy with `examples/nui-window`, makes one `-Clicks sdl` run (admitted for that run only), and appends
the sha256 to `qualified_exe_sha256` only when the run exits 0, the bot has no FAIL and the exe did not change:
`QUALIFY PASS added <sha>` / `QUALIFY PASS already listed` / `QUALIFY FAIL <reason>` (config untouched).
It starts a game client and edits `nwntf.json`: tell the user before running it. Never add a sha256 by hand.

## Run and judge

With the `nwntf` MCP tools: `build_test_module`, `run_start` (its `clicks`, `scale` and `extra_args` are the runner
parameters below), `run_status` until `VERDICT` (the runner's verdict), `run_frame` for every frame.

```
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile input -Module <name> -Mod <dst.mod> -Clicks dry
python tools/click_marks.py <run folder>
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile input -Module <name> -Mod <dst.mod> -Clicks sdl
```

Then the usual judges (skill `nwn-test`). Open `marks/sheet.png` after the dry run, and each `click_<id>_<name>_before.png`
and `click_<id>_<name>.png` pair after the sdl run. Runner lines `sdl <action> x,y queued ...` show cursor and focus of
the client before and after; `sdl ... FAILED: <code>` is a refusal: [sdl-guards.md](references/sdl-guards.md).

## FAIL input_touched_user

The runner checks on every poll of the run (every mode) and around each request that the test client is not the
foreground window; if it is, the user's keys could reach it, so the run stops: `FAIL input_touched_user: the test client
was the foreground window while the bot ran or input was injected (<where>; user: ...)`. Cause: someone clicked into
the test window, or it took focus. Ask the user to leave the test
window alone (or move it to a second monitor, `test_monitor`) and run again. Never work around it.

## Report

Per request: name, form, delivered (runner line), effect checked by (check name), result, shots opened.
A request without an effect check is reported as "delivered, effect not checked".

## References

- [input-actions.md](references/input-actions.md): request forms, coordinates, keys, timing, `-SdlPlan`
- [sdl-guards.md](references/sdl-guards.md): what the injector checks and its error codes
