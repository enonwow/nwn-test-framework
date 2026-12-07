# nui-window
A bot that opens a NUI window built in script and drives it with input requested from the runner.

## What it proves

- a window made with `nw_inc_nui` opens at a known place (100,100, 400x300 at UI scale 1.0) and is built;
- a button click reaches the module's NUI event script (module int, label bind); a checkbox click flips its bind;
- a typing request fills the text edit, and a `#key:Backspace` request removes the last character;
- every check reads the effect, not the request; the bot also passes with `-Clicks dry` and without `-Clicks`, making
  each change by script (`StClickDry()`): those modes prove the window and the checks, not the input.

## Files

| File | Content |
|---|---|
| `nui_win.nss` | Include: the window, its click points, the button effect `NuiExPress` |
| `nui_ev.nss` | The NUI event script: button click, watched bind changes |
| `nui_bot.nss` | The bot (client-enter entry), prefix `NUIEX` |

`tools/make_test_mod.py` hooks only the client-enter event, so the bot sets the module's OnNuiEvent script to `nui_ev`
at run time; this replaces the module's own NUI handler in the test copy (the source module is not changed).

## Build and run

PowerShell, from the clone root; `$src` is any module (a stock one from `<nwn_root>/data/mod` works):

```
$src = "<src.mod>"; $ex = "examples/nui-window"
$bots = "--bot", "$ex/nui_win.nss", "--bot", "$ex/nui_ev.nss", "--bot", "$ex/nui_bot.nss"
python tools/make_test_mod.py --module $src @bots --entry nui_bot --out runs/mods/nuiex.mod
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile nuiex -Module nuiex -Mod runs/mods/nuiex.mod -Clicks dry
python tools/click_marks.py runs/nuiex_nuiex_ui1.0_1280x960
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile nuiex -Module nuiex -Mod runs/mods/nuiex.mod -Clicks sdl
```

`-Clicks sdl` needs a qualified game exe (`python tools/qualify.py --help`). Keep UI scale 1.0: the click points are
client pixels at that scale.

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

A click check that fails in sdl mode only: compare the click points in `nui_win.nss` (title bar about 33 px, 8 px
padding and spacing) with the `click_before` frames.
