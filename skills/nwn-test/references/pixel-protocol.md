# Pixel protocol

The bot cannot talk to the runner directly, so it paints a colour. `StSig` opens a 50 x 50 NUI window `st_sig` at GUI (0,0)
filled with one colour; the runner reads the client pixel (25,25) about every 40 ms.

## Codes

| Code | Colour (R, G, B) | Runner action | File |
|---|---|---|---|
| 1..21 | (255, code * 10, 255) | one shot | `sig_<code>.png` |
| 101..121 | (255, (code - 100) * 10, 128) | one shot (page 2: shots 22..42) | `sig_<code>.png` |
| 22 | (255, 220, 255) | video of `-Record` s (default 10) at 30 fps, only with `-Diag`; else logged `video skipped (no -Diag)` | `film.mp4` |
| 23 | (255, 230, 255) | burst: `-Frames` frames (default 40) with `-Diag`, one frame without | `burst_<k>.png`, `burst.log` |
| 24 | (255, 240, 255) | done: the runner closes the client | none |

- Only exact palette colours count: R >= 245, G within 2 of a non-zero multiple of 10 (and <= 242), and B >= 245 or
  B in 118..138. Any other colour (for example while the signal window fades in) is no code; a new code must read the
  same twice about 80 ms apart.
- When the corner pixel is not a code, the runner searches the whole frame for a 3 x 3 grid of the same code colour
  (the engine may place the window elsewhere); code 24 is accepted there only after earlier codes.
- A code equal to the previous one is ignored: two shots need two different codes (`StShot` does this for you).
- A code whose `sig_<code>.png` already exists is logged `code <N> again at <s>s ignored (misread pixel)`.
- The signal square is in the top-left corner of every `sig_*.png`; it is not part of the module's UI.
- Keep >= 1 s between codes. No first code within 120 s (or within `-Timeout` s when it is passed) ends the run early.

## Files in the run folder

Default folder: `<runs_dir>/<module>_<profile>_ui<scale>_<width>x<height>`, emptied at the start of every run when it
is new, empty or holds the runner's marker `.nwntf-run` (else refused: docs/LIMITS.md, Run folders).

| File | Written when |
|---|---|
| `sig_<code>.png` | a shot code arrives (client area only, full resolution) |
| `burst_<k>.png`, `burst.log` | code 23 |
| `film.mp4` | code 22 with `-Diag` (needs ffmpeg) |
| `periodic_<s>.png` | every `-Every` s (default 15) with `-Diag` |
| `click_<id>_<name>.png` | one per `StClick` request with `-Clicks dry`; the after-frame with `-Clicks sdl` |
| `click_<id>_<name>_before.png` | the frame before the events, `-Clicks sdl` |
| `<key>_<k>_<shot>_before.png`, `..._after.png` | each step of an `-SdlPlan` batch |
| `sdl_requests.tsv` | `-Clicks sdl`: id, name, seen_ms, after_ms, end_ms per request |
| `nwclientLog1.txt`, `nwengineLog*.txt` | copied from the profile at the end; the runner appends its result lines to the bot log |
| `nwserverLog<i>.txt`, `server_<what>.log`, `join_<k>_<kind>.png` | server mode: log slices (1 = bot log), command output, join frames |
| `result.txt`, `runner.log` | the runner's verdict and output ([fail-codes.md](fail-codes.md)) |
| `bot_result.txt` | the bot's tally (`tools/result_from_log.py`, run by the runner) |
| `.nwntf-run` | the run folder marker |
| `marks/` | written by `tools/click_marks.py` |

Runner result lines (also appended to the bot log as `[runner hh:mm:ss] ...`): `POSTCHECK PASS|FAIL missing_shots: ...`
and one `FAIL <code>: ...` per failure; any FAIL line = exit 1. Every code: [fail-codes.md](fail-codes.md).

## Custom shot lines

`-ShotPattern '<regex with (?<code>\d+)>'` replaces the default `^<PREFIX> shot (?P<name>\S+) code (?P<code>\d+)\b` when a bot writes its
own shot lines; a Python-style `(?P<code>...)` group is accepted too.
