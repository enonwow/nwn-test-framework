# Bot API (nss/)

One include gives everything: `#include "lib_selftest"`. The library is for test copies only, never for a shipped module.
`<P>` below is the log prefix (module string `ST_PREFIX`, default `STLOG`). Every bot line goes to the client log
through `WriteTimestampedLogEntry`, so in the file it starts with a `[timestamp]`.

## st_core: log and checks

| Signature | Meaning | Log line |
|---|---|---|
| `string StPrefix()` | Prefix of this run | none |
| `void StLog(string s)` | Free text line | `<P> <s>` |
| `void StNote(string s)` | Same as `StLog` (older name) | `<P> <s>` |
| `void StCheck(string sName, int bOk, string sInfo = "")` | One check, counted | `<P> PASS <name>` or `<P> FAIL <name>`, then ` \| <info>` when given |
| `void StSummary()` | Totals, no done signal | `<P> SUMMARY <n> checks, <f> FAIL` |

Set the prefix once, first thing in the bot: `SetLocalString(GetModule(), "ST_PREFIX", "MYBOT");`.
Check names must not contain spaces (the tools read the name as one token). Shot and click names are 1..40 characters
of `A-Z a-z 0-9 _ . -` (`StNameOk`): they become file names. The test copy's `st_boot` logs `NWNTF client entered <build
id>` before the bot runs; the runner checks it against `<mod>.id` (`FAIL module_identity`). `sInfo` is printed after ` | ` when not empty,
for PASS too.

## st_shot: pixel codes, shots, windows, done

| Signature | Meaning | Log line |
|---|---|---|
| `void StSig(int nCode)` | Show pixel code `nCode` in the signal window | none |
| `void StShot(string sName, string sWin = "")` | Next shot (1..42); runs `StWindowOk(sWin)` first when `sWin` is given | `<P> shot <name> code <N>` |
| `int StWindowOk(string sWin, string sGeom = "geometry")` | Window `sWin` exists, its geometry bind has w, h > 0, and it kept its size since the last check of the same token | `<P> PASS window_built <win>`; on change also `<P> FAIL window_fixed_size <win> \| WxH -> WxH` |
| `void StWindowCheck(string sWin, string sGeom = "geometry")` | `StWindowOk` as a void call (for `DelayCommand`) | as `StWindowOk` |
| `void StWindowOkAfter(string sWin, float fDelay = 0.6, string sGeom = "geometry")` | `StWindowOk` after `fDelay` s (at least 0.5) | as `StWindowOk` |
| `void StDone()` | `StSummary`, then done code 24 above every window | `<P> SUMMARY ...` |
| `int StSigWindow(object oPC, string sId = "st_sig", int bTop = FALSE)` | Token of the signal window (created when missing) | none |
| `json StSigColor(int nCode)` | Colour of a code | none |

Also public but internal: `StSigGeom`, `StSigPlace` (logs `<P> STSIG <id> off corner <geometry>, geometry sent again`),
`StSigAgain`. Constants: `ST_CODE_FILM` 22, `ST_CODE_BURST` 23, `ST_CODE_DONE` 24.

- `StShot` numbers shots itself: shot n is code n for 1..21 and code 100 + n - 21 for 22..42. A 43rd shot, or a shot or click
  name that is not 1..40 characters of `A-Z a-z 0-9 _ . -`, fails the check `shot_valid <name>` / `click_valid <name>`
  and sends nothing.
- The first `StShot` logs `<P> STSCALE <gui scale> <width>x<height>` of the client.
- `StWindowOk` failure: `<P> FAIL window_built <win> | window not built (token <t>, geometry WxH)`. Limit: a window whose
  own script writes its geometry bind passes even when the engine did not build it; the shot is the proof.
- Keep at least 1 s between two codes (`StShot`, `StSig`, `StDone`); use `DelayCommand` for the timeline.
- Module int `ST_SIG_TOP` = TRUE makes every `StSig` re-create the signal window above newer windows.

## st_click: real input requests

| Signature | Meaning | Log line |
|---|---|---|
| `void StClick(int x, int y, string sName, string sTxt = "", int nHover = 0, int x2 = 0, int y2 = 0)` | Queue one input request for the runner | `<P> click <id> <name> at x,y[ <txt>][ to x2,y2]` |
| `int StClickDry()` | TRUE when the runner will not deliver input (dry mode or no `-Clicks`) | none |

Request forms (`sTxt`) and timing: see the `nwn-test-input` skill. When `StClickDry()` is TRUE, do the step by script.

## st_text: text against the loaded TLK

| Signature | Meaning | Log line |
|---|---|---|
| `string StTlk(int nRow)` | Row `nRow` of the module's custom TLK (StrRef 0x01000000 + row) | none |
| `void StCheckText(string sName, string sGot, string sWant, int nStrRef = -1)` | `sGot` equals TLK `nStrRef` (when >= 0), else `sWant`; an empty expected text is a FAIL | `<P> PASS\|FAIL <name> \| got "...", want "..."` |
| `void StCheckTlk(string sName, string sGot, int nRow)` | `sGot` equals custom TLK row `nRow`, which must not be empty | `<P> PASS\|FAIL <name> \| got "...", custom TLK row <n> "..."` |

Constant: `ST_TLK_CUSTOM` = 0x01000000.

## Rules for a bot

- `make_test_mod.py` sets the generated `st_boot` as the client-enter script; it runs the module's original handler first,
  then your `--entry` script. Script names: a-z 0-9 _, at most 16 characters; `st_boot` is reserved.
- End every path of the bot with `StDone()`, also after a failed check; without it the runner waits and reports
  `FAIL runner_done`.
