# NUI windows in a bot

## Open and drive a window by script

The bot runs inside the module, so it can call what the player's action would call:

- `ExecuteScript("<open script>", oPC)` or the module's own open function from an include passed with `--bot`.
- `NuiFindWindow(oPC, "<window id>")` gives the token; `NuiGetBind` reads a bind; `NuiSetBind` writes one.
- A bind the window watches (`NuiSetBindWatch`) raises a watch event in the window's event script when the bot sets it.
- Buttons and other click events: call the module's event handler with the values it reads, or use real input
  (skill `nwn-test-input`). Report which one you used: "driven by script" is not "clicked".

Use the first PC: `object oPC = GetFirstPC();`.

## Window checks

| Call | Passes when | Fails with |
|---|---|---|
| `StWindowOk("<id>")` | the window exists and its `geometry` bind has w, h > 0 | `FAIL window_built <id> \| window not built (token t, geometry WxH)` |
| same, second call on the same token | the size did not change | `FAIL window_fixed_size <id> \| WxH -> WxH` |
| `StWindowOkAfter("<id>", 0.6)` | as above, after the delay | as above |
| `StShot("<name>", "<id>")` | runs `StWindowOk` first, then the shot | as above |

Pass `sGeom` when the window keeps its geometry in a bind with another name.

Limit: when the window's own script writes the geometry bind, `StWindowOk` passes even if the engine did not build the
window. Only the shot proves the window is on screen.

## Example timeline

```
void ShotOpen()  { StShot("inventory_open", "my_inventory"); }
void ShotTab2()  { StShot("inventory_tab2", "my_inventory"); }
void Finish()    { StWindowOk("my_inventory"); StDone(); }

void SelectTab2()
{
    object oPC = GetFirstPC();
    NuiSetBind(oPC, NuiFindWindow(oPC, "my_inventory"), "tab", JsonInt(1));
}

void main()
{
    SetLocalString(GetModule(), "ST_PREFIX", "WIN");
    object oPC = GetEnteringObject();
    DelayCommand(3.0, ExecuteScript("my_inv_open", oPC));
    DelayCommand(4.0, ShotOpen());
    DelayCommand(5.0, SelectTab2());
    DelayCommand(6.0, ShotTab2());
    DelayCommand(7.5, Finish());
}
```

The window id, script name and bind name above are placeholders; read the module's code for the real ones.

## UI scale

- `-Scale 1.3` sets the client's UI scale for the run; the first `StShot` logs `<P> STSCALE <gui scale> <w>x<h>`,
  which proves what the client really used.
- The signal square is 50 x 50 GUI px at (0,0) at every scale; the code pixel (25,25) stays inside it.
- Shots are client pixels, so a window at 1.3 is larger in the PNG than at 1.0.

## Signal window and other windows

- The signal window `st_sig` is created by the library; a window opened after it is drawn above it. When a module window
  covers the top-left corner, set `SetLocalInt(GetModule(), "ST_SIG_TOP", TRUE)` so each code re-creates the signal
  window on top. `StDone()` always does this.
- A translucent window over the corner tints the code colour; the runner then searches the frame for the square.

## Limits

- No real input here: clicks, hover tooltips, drag and typing need skill `nwn-test-input`.
- 42 shots per run; split large windows into several runs (different `-Out` folders).
