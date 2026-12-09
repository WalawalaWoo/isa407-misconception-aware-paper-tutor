# How to complete the two-reviewer annotation (task #4)

**Status: complete.** Reviewer 1 exported `reviewer1_annotations.csv` and reviewer 2
exported `reviewer2_annotations.csv`; the second export kept the `reviewer1_*` header
prefix, so it was merged with `--reviewer2-prefix reviewer1`. The merged table is
`s3_annotation.csv`, the agreement summary is `s3_agreement.json`, and the analysis is
`AGREEMENT_ANALYSIS.md`. The steps below document how the round was completed and how
to repeat it if the case set changes.

Two offline worksheets have been generated from `s3_annotation.csv`:

- `reviewer1_worksheet.html` — open this one as **Reviewer 1**
- `reviewer2_worksheet.html` — open this one as **Reviewer 2**

Each file only exposes its own reviewer's name and stores labels under its own
browser-local key. Neither worksheet can show the other reviewer's decisions.

**Language:** both worksheets open in Chinese by default. Click the
"Switch to English" button in the top-right corner to switch the interface to
English (and back). Only the interface language changes — the questions,
evidence and system responses stay in English because judgments must be made
on the original text. Switching language never clears your labels.

If you want the worksheets to open in English from the start, regenerate them:

```bash
python scripts/build_annotation_sheets.py --lang en
```

## Steps

1. **Reviewer 1** opens `reviewer1_worksheet.html` in a browser, reads the decision
   rules at the top, and labels all 12 cases. Click **Export reviewer 1 CSV** and
   send the downloaded `reviewer1_annotations.csv` to the person merging.
2. **Reviewer 2** independently opens `reviewer2_worksheet.html` and does the same,
   producing `reviewer2_annotations.csv`. Do not discuss verdicts before both finish.
3. Put both exported CSVs in the same folder, then merge:

```bash
python scripts/merge_annotations.py \
  data/manual_review/reviewer1_annotations.csv \
  data/manual_review/reviewer2_annotations.csv
```

If the second export still uses the `reviewer1_*` header prefix, add
`--reviewer2-prefix reviewer1`. The completed round also needed `--force`, because the
canonical table already contained the merged labels.

4. Compute agreement and paste the output into the report appendix:

```bash
python scripts/compute_manual_agreement.py data/manual_review/s3_annotation.csv
```

5. Verify the final submission package:

```bash
python scripts/validate_submission.py
```

## Regenerating the worksheets

If the case set changes, rebuild both sheets from the canonical CSV:

```bash
python scripts/build_annotation_sheets.py
```

## Integrity rules (unchanged)

- Use the paper, reference answer and gold evidence as source of truth — **not** the
  automatic judge's verdict.
- Labels must be entered by the two human reviewers. Do not generate them with a model.
- If a case is unclear, write a reviewer note and ask the instructor or group.
- The canonical `s3_annotation.csv` must stay blank until both exports exist.
  `merge_annotations.py` refuses to overwrite a filled file unless `--force` is used.
- Apply the rubric clarifications in `ANNOTATION_GUIDE.md` in the next round; the
  completed round disagreed on four of twelve success labels.
