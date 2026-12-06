---
name: nwn-test-review
description: Reviews the screenshots of a nwn-test-framework run of a Neverwinter Nights module for UI defects. The review tools are not available yet, so it tells the agent to open every shot itself and list defects. Use for "review the shots", "find UI defects in the screenshots", "check the window images from the test run".
---

# nwn-test-review

The review tools (automatic shot checks and an independent reviewer flow) are not available yet.

Until then:

1. Run `python tools/shots_check.py <run folder> <client log> --prefix <PREFIX>`; it only proves the files exist.
2. Open every `sig_*.png` (and `click_*`, `burst_*` files the request is about) with the Read tool. No exceptions.
3. For each shot write: file, state it shows, and every defect with its place in the picture, or "no defect seen".
4. Apply "What to look for in each shot" from skill `nwn-test-window`: window present and in the expected state,
   text not cut and readable, no overlap, images loaded, the same elements at every UI scale, no stray windows.
5. A shot you did not open is "not checked" in the report. Never call a run PASS from logs alone.

Report format: skill `nwn-test` (first line FAIL lines or `FAIL: none`).
