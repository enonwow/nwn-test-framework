# Screenshots

## Files

- `sig_<code>.png`: one per `StShot`; the log line `<P> shot <name> code <N>` maps the name to the file.
  Shots 1..21 are `sig_1.png`..`sig_21.png`, shots 22..42 are `sig_101.png`..`sig_121.png`.
- Client area only, full resolution, taken with PrintWindow: a window covered by other windows still renders.
- The top-left 50 x 50 square is the signal window, not module UI.
- `burst_<k>.png` (code 23): one frame without `-Diag`, `-Frames` frames with `-Diag`; `burst.log` has a microsecond
  time per frame. `film.mp4` (code 22) only with `-Diag` and ffmpeg. `periodic_<s>.png` only with `-Diag`.
- The run folder is emptied at the start of the next run with the same `-Out`; copy shots you must keep.

## Before any verdict

`shots_check.py` proves that every shot line has its file:

```
python tools/shots_check.py <run folder> <client log> [--prefix <PREFIX>]
```

It does not look at the pictures. Open every `sig_*.png` with the Read tool. A shot you did not open is "not checked".

## What to look for in each shot

- The window is there, in the expected state (the tab, row, text the bot set).
- Text: not cut off, not overflowing its control, readable against its background, no placeholder or raw StrRef.
- Layout: controls inside the window, no overlap, aligned edges, no empty strip where content should be.
- Images: loaded (no blank or default texture), not stretched.
- Scale: at 1.3 the same elements as at 1.0, nothing moved outside or clipped.
- Unexpected windows, error popups or other systems' UI in the frame.
- Values match what the bot logged (counts, names, amounts).

Write each defect with the shot file, the place in it (for example "top right, close button") and what is wrong.
Crop or zoom with your own tools when a detail is small; describe what the crop shows.

## Common traps

- A black or sky-only frame: the PC was not in an area yet; take the shot later.
- The same picture in two shots: the state did not change; check the bot's bind or script call.
- A frame missing: `POSTCHECK FAIL missing_shots`; the runner output names the code.
