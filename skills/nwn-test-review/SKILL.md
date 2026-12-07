---
name: nwn-test-review
description: Reviews the frames of a nwn-test-framework run of a Neverwinter Nights module for UI and script defects - open every sig/click/burst frame, write ANALYSIS.md, gate it with analysis_check.py, hand the frames to a fresh independent reviewer that writes REVIEW.md, gate it with review_check.py. Use for "review the shots", "find UI defects in the screenshots", "check the window images from the test run", "independent review", before calling a run PASS.
---

# nwn-test-review

Prerequisite: a finished run folder (skill `nwn-test`, `nwn-test-window` or `nwn-test-input`) and the tested module file.
Frames to review: every `sig_*.png`, `click_*.png` (not `*_before.png`) and `burst_*.png` in the run folder.

## Steps

With the `nwntf` MCP tools: `run_status` shows the runner's verdict (step 1), `run_frames` and `run_frame` open the frames.

1. The runner's verdict in the run folder: `result.txt` line 1 and its FAIL lines
   ([fail-codes.md](../nwn-test/references/fail-codes.md)); the runner already ran the result tools. A run without
   frames cannot be reviewed (the gates refuse it).
2. Open EVERY frame with the Read tool, one by one, at full size. Zoom or crop small details with your own tools.
   Use [defect-checklist.md](references/defect-checklist.md) on each frame, the whole frame, not only the window asked about.
3. Write `<run folder>/ANALYSIS.md` exactly as in [analysis-template.md](references/analysis-template.md):
   first line FAIL lines or `FAIL: none`, one row per frame, every defect with its frame and place.
4. Gate it:

   ```
   python tools/analysis_check.py <run folder> [--baseline <the run's -Baseline file>]
   ```

   Fix ANALYSIS.md until `ANALYSIS PASS`. A defect found is fixed in the module, not argued away.
5. Copy the frames (every `sig_*.png`, `click_*.png` with their `*_before.png`, `burst_*.png`) and `result.txt`
   into a new folder outside the run folder, without ANALYSIS.md. Start a fresh agent that did not write the bot, the
   fix or the analysis. Give it [reviewer-brief.md](references/reviewer-brief.md) with that copy folder and the
   module path filled in. Nothing else: no ANALYSIS.md, no summary of your findings, no hint what to expect.
6. Gate its answer (REVIEW.md is in the copy folder):

   ```
   python tools/review_check.py <run folder> --module <tested .mod> --review <copy folder>/REVIEW.md
   ```

   `REVIEW PASS` needs `Verdict: ACCEPTED`, the tested module's sha256 and a line for every frame.
   A REJECTED review: fix every defect it names, rebuild, run again, analyse again, review again.
7. Report (format of skill `nwn-test`): first line every FAIL line (`RESULT`, `LOGERR`, `POSTCHECK`, `ANALYSIS`,
   `REVIEW`) or exactly `FAIL: none`; then what was checked and with what (bot check, log scan, frame opened by you,
   independent review), the defects with frame and place, and NOT checked: frames not opened, states without a frame,
   scales not run, anything only driven by script.

## Output lines

| Tool | Lines | Exit |
|---|---|---|
| `analysis_check.py` | `ANALYSIS FAIL <reason>`..., `ANALYSIS PASS\|FAIL frames=<n> defects=<n>` | 0 pass, 1 fail, 2 usage |
| `review_check.py` | `REVIEW FAIL <reason>`..., `REVIEW PASS\|FAIL frames=<n>` | 0 pass, 1 fail, 2 usage / module unreadable |

## Traps

- A bot PASS is not a look at the picture. `StWindowOk` proves a geometry exists, not that the window is readable.
- A frame you did not open is "not checked" in the report, never "ok". The gates check rows, not that you looked.
- The reviewer must not read ANALYSIS.md or your notes; a reviewer that knows your verdict only confirms it.
- A rebuilt module voids the review (`review_check.py` compares the sha256); review the frames of the new run.
- Never excuse a defect as "by design", "consistent", "minor" or "content": write it down with its place and fix it,
  or ask the user whether it may stay.

## References

- [analysis-template.md](references/analysis-template.md): ANALYSIS.md format with a filled example
- [reviewer-brief.md](references/reviewer-brief.md): the brief for the independent reviewer and the REVIEW.md format
- [defect-checklist.md](references/defect-checklist.md): what to look for in every game UI frame
