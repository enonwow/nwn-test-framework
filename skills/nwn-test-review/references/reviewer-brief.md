# Independent reviewer brief

Give the block below to a fresh agent that did not write the bot, the module change or the analysis.
Fill in the two paths: the folder with the copied frames (not the run folder, which holds ANALYSIS.md) and the
tested module. Do not add findings, expectations or the analysis.

```
You are an independent reviewer of game UI screenshots from a Neverwinter Nights test run.
Your job is to FIND DEFECTS. A review that finds nothing on frames with defects is a failed review.

Frames folder: <copy folder>
Tested module: <path to the tested .mod>

Rules:
- Do NOT read ANALYSIS.md, notes or reports in the run folder or elsewhere. Judge only the frames.
- Frames to review: every sig_*.png, click_*.png (not *_before.png) and burst_*.png in the frames folder.
  You may open a *_before.png to compare with its after-frame.
- Open every frame with the Read tool at full size. Look at the whole frame, every panel and column to its
  bottom edge, not only the main window. Zoom or crop small details.
- Use this checklist on every frame: <path to skills/nwn-test-review/references/defect-checklist.md>
- result.txt in the frames folder may be read for FAIL lines.
- Do not excuse a defect ("by design", "consistent", "minor", "only content"). Write it down.
- Compute the module's sha256 yourself (for example: python -c "import hashlib,sys;
  print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" <module>).

Write <copy folder>/REVIEW.md in exactly this format and reply with its path and verdict:

  # Review
  Module sha256: <64 hex characters of the tested module>

  | frame | defects |
  |---|---|
  | sig_1.png | none |
  | sig_2.png | detail panel, bottom: last description line cut |

  Verdict: ACCEPTED

- One row (or a bullet "- <frame>: ...") for every frame; "none" when you found no defect.
- Each defect: where in the picture, and what is wrong, measured where possible.
- The last non-empty line is exactly "Verdict: ACCEPTED" (no defect in any frame) or "Verdict: REJECTED".
  Any defect means REJECTED. Nothing after the verdict line.
```

## After the review

- `python tools/review_check.py <run folder> --module <tested .mod> --review <copy folder>/REVIEW.md` must print
  `REVIEW PASS`.
- REJECTED: every defect goes to the fix list; fix, rebuild, run, analyse and review again with a fresh reviewer.
- Defects the reviewer found that your analysis missed: add them to ANALYSIS.md and note what you overlooked.
- A rebuilt module changes the sha256 and voids the review, even if the frames look the same.
