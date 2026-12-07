# nui-window

A bot that opens a NUI window built in script and drives it with input requested from the runner.

## What it proves

- a window made with `nw_inc_nui` opens at a known place (100,100, 400x300 at UI scale 1.0) and is built;
- a click on the button reaches the module's NUI event script, which changes a module int and a label bind;
- a click on the checkbox flips its watched bind;
- a typing request fills the text edit, and a `#key:Backspace` request removes the last character;
- every check reads the effect (module int, bind value), not the request;
- the same bot passes with `-Clicks dry` and without `-Clicks`: then it makes each change by script
  (`StClickDry()`), so those modes prove the window and the checks, not the input.

## Files

| File | Content |
|---|---|
| `nui_win.nss` | Include: the window, its click points, the button effect `NuiExPress` |
| `nui_ev.nss` | The NUI event script: button click, watched bind changes |
| `nui_bot.nss` | The bot (client-enter entry), prefix `NUIEX` |

`tools/make_test_mod.py` hooks only the client-enter event, so the bot sets the module's OnNuiEvent
script to `nui_ev` at run time. This replaces the module's own NUI handler for the session of the
test copy; the source module is not changed.

## Build and run

```
python tools/make_test_mod.py --module <src.mod> --bot examples/nui-window/nui_win.nss
    --bot examples/nui-window/nui_ev.nss --bot examples/nui-window/nui_bot.nss --entry nui_bot --out runs/nuiex.mod
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile nuiex -Module nuiex -Mod runs/nuiex.mod -Clicks dry
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile nuiex -Module nuiex -Mod runs/nuiex.mod -Clicks sdl
```

`-Clicks sdl` needs a game exe listed in `qualified_exe_sha256` (see `python tools/qualify.py --help`).
Keep the default UI scale 1.0: the click points are client pixels at that scale.

## Expected

Log lines (`nwclientLog1.txt` in the run folder):

```
NUIEX mode input            (dry in -Clicks dry or without -Clicks)
NUIEX PASS window_built nuiex
NUIEX shot window_open code 1
NUIEX PASS button_effect | presses 1, label 'Clicked 1'
NUIEX shot after_button code 2
NUIEX PASS checkbox_flipped | bind 1, watch events 1
NUIEX PASS text_typed | bind 'hello nwn', want 'hello nwn', ...
NUIEX PASS key_backspace | bind 'hello nw', want 'hello nw', ...
NUIEX SUMMARY 6 checks, 0 FAIL
```

Files: `sig_1.png` (window open), `sig_2.png` (after the button), `click_<id>_<name>.png` per request
(button, checkbox, text, backspace) in dry and sdl mode; with `-Clicks sdl` also the `click_before`
frames and `sdl_requests.tsv`. The runner exits 0 and prints `POSTCHECK PASS missing_shots`.

If a click check fails in sdl mode only, compare the click points in `nui_win.nss` with the
`click_before` frames: they assume a title bar of about 33 px and 8 px padding and spacing.
