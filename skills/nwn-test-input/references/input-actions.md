# Input actions

## The request

```
void StClick(int x, int y, string sName, string sTxt = "", int nHover = 0, int x2 = 0, int y2 = 0)
```

Logs `<P> click <id> <name> at x,y[ <txt>][ to x2,y2]` and writes a row into the campaign database `st_click` of the
profile; the runner polls it every 250 ms. `sName`: 1..40 characters of
`A-Z a-z 0-9 _ . -` (it becomes part of a file name); else `FAIL click_valid <name>`.

| Form | `sTxt` | Uses | Runner (`-Clicks sdl`) |
|---|---|---|---|
| click | `""` | x, y | left button down and up at x,y |
| hover | `"#hover"` | x, y, nHover | move to x,y; wait nHover ms (at least 400) before the after-frame |
| drag | `"#drag"` | x, y, x2, y2, nHover | press at x,y, move in 8 steps, release at x2,y2; nHover = ms held (0..1500) |
| wheel | `"#wheel"` | x, y, nHover | one wheel event of nHover steps (-10..10, not 0; positive = up in SDL) |
| key | `"#key:<name>"` | x, y | key down and up; x,y must still be inside the client |
| text | any text not starting with `#` | x, y | click at x,y, `End`, nHover x `Backspace` (0 = 12, at most 200), then the text in chunks of 16 characters |

- Any other `#...` text is logged `sdl request <name> '<txt>' not supported: skipped`.
- Text: printable characters only (no control characters); use `#key:` for Enter, Tab, Escape. nHover characters
  are deleted first (12 when 0): pass the field's length, or clear it by script.
- Key names: `Backspace`, `Delete`, `Enter`, `Return`, `Tab`, `Escape`, `Space`, `Home`, `End`, `Left`, `Right`, `Up`,
  `Down`, `A`..`Z`, `0`..`9`, `F1`..`F12` (case as written). Any other name fails `virtual_sdl_key_not_allowed`.
- After each request the runner parks the client's virtual cursor near the right edge, so hover states end there.

## Coordinates

- Client pixels of the test window, origin top-left, inside the client (`0 <= x < width`, `0 <= y < height`);
  outside fails `virtual_sdl_outside_client`.
- At UI scale 1.0 a client pixel is a NUI pixel. At other scales convert yourself and prove the point with a dry run.
- Take positions from a shot of the same scale and size, or compute them from the window's geometry bind.
- Prove the points before real input:

```
python tools/click_marks.py <run folder> [--log <client log>]
```

It draws each point on `click_<id>_<name>.png`, writes `marks/<id, 2 digits>_<name>.png` and `marks/sheet.png` (200 x 120 crop
per point) and ends with `MARKS PASS|FAIL clicks=<n> marked=<n>`. Open `marks/sheet.png`: every cross must sit on its
control.

## Timing in the bot

The engine keeps campaign databases locked, so the bot cannot wait for the runner; it waits a fixed time:

```
StClick(412, 300, "ok_button");
DelayCommand(3.0, CheckOkEffect());   // StCheck of the effect, then StShot
```

`sdl_requests.tsv` in the run folder has `seen_ms`, `after_ms`, `end_ms` per request. Size each delay from a real run:
longer than `end_ms - seen_ms` plus the poll interval. A text request sends a click, `End`, nHover `Backspace` batches and its text chunks
(in one
injector process, about 0.1 s per key event and character), so it takes much longer than a click. Requests are
served in id order, one at a time.

## Dry fallback in the bot

```
if (StClickDry()) ExecuteScript("<handler>", oPC);   // same step by script
else StClick(x, y, "save_button");
```

Report which runs used real input and which used the script path.

## -SdlPlan (several steps for one request or one shot)

`-SdlPlan plan.json` replaces the default handling of a named request, or adds steps right after a shot:

```
{"<request name>": [{"do": "move", "rx": 0, "ry": 0, "wait": 600, "shot": "hover"},
                    {"do": "click", "rx": 10, "ry": 0}],
 "sig_3": [{"do": "wheel", "x": 400, "y": 300, "wheel_y": -2, "shot": "scrolled"}]}
```

- `do`: `move`, `click`, `drag` (`to_x`, `to_y`), `wheel` (`wheel_y`). No text or keys in a plan.
- `x`, `y` absolute, or `rx`, `ry` relative to the request point (for `sig_<code>` the base is 0,0).
- `wait` ms after the step (default 400); `shot` names the frames `<key>_<k>_<shot>_before.png` / `_after.png`.
