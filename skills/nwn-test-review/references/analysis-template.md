# ANALYSIS.md format

Written by the agent that ran the test, after opening every frame. Default path: `<run folder>/ANALYSIS.md`.
Checked by `python tools/analysis_check.py <run folder> [--analysis <file>]`.

## Rules

1. First non-empty line:
   - `FAIL: none` only when line 1 of `result.txt` is `RESULT PASS ...`, the runner appended no `FAIL <code>` /
     `POSTCHECK FAIL <code>` line to the bot log (`nwclientLog1.txt`; `nwserverLog1.txt` in server mode) and
     `tools/log_errors.py` finds nothing in any `nw*Log*.txt`
     (script errors land in `nwengineLog.txt`);
   - otherwise `FAIL: <the FAIL lines>`, separated by `; `: the bot's FAIL lines and the `RESULT FAIL ...` line,
     every runner code (`bot_checks`, `input_refused`, `client_exited`, `missing_shots`, ...) and `LOGERR FAIL ...`.
   - No `result.txt` (or one without `module_sha256=<64 hex>`) is a failure: run the test again with
     `runner/run.ps1`; `tools/result_from_log.py` writes only the bot's `bot_result.txt`. A run made with `-Baseline`:
     `analysis_check.py <run folder> --baseline <that file>`.
2. A run line (free text, not checked): date, module file and sha256, UI scale, client size, `-Clicks` mode.
3. A table with the header `frame | shows | verdict`:
   - one row per frame file in the run folder: `sig_*.png`, `click_*.png` except `*_before.png`, `burst_*.png`;
   - `frame`: the file name only (backticks allowed);
   - `shows`: the state of the module in the frame, in your words (window, tab, selected row, values seen);
   - `verdict`: `ok`, or the defect ids in this frame, comma separated (`D1, D3`).
4. A section `## Defects` with one line per defect: `D<n> | <frame> | <where in the picture> | <what is wrong>`,
   as table rows (`| D1 | ... |`) or bullets (`- D1 | ...`). A table header `id | frame | where | what` is allowed.
   - Every id in the table is defined here once, and every defect here is used in the table.
   - `where`: a place a reader can find (for example "top right, close button", "row 3, price column").
   - `what`: what is wrong, measured where possible ("text cut after 12 characters", "8 px over the border").
   - A defect seen in two frames gets one id per frame (the `frame` cell names one frame).

Other headings and text are allowed; only table rows, bullets and the `## Defects` section are read.
Put nothing after `## Defects` except defect lines (a later `#` heading ends the section).

## Example

```
FAIL: none
Run: shop_test.mod sha256 3f2a...c9, UI 1.0, 1280 x 960, -Clicks dry

| frame | shows | verdict |
|---|---|---|
| sig_1.png | shop window open, empty basket, 6 items in the list | ok |
| sig_2.png | item 2 selected, detail panel with price 40 | D1 |
| click_1_buy.png | confirmation popup after Buy | D2, D3 |
| burst_1.png | popup closed, basket shows 1 item | ok |

## Defects

| id | frame | where | what |
|---|---|---|---|
| D1 | sig_2.png | detail panel, description | last line cut at the panel bottom |
| D2 | click_1_buy.png | popup, Cancel button | button label in another language than the rest |
| D3 | click_1_buy.png | popup, top left | popup 10 px outside the parent window |
```

The example passes `analysis_check.py` with these four frames and a `result.txt` whose line 1 is
`RESULT PASS ... module_sha256=<64 hex> ...`.
