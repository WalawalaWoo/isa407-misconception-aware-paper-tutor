# Two-reviewer manual validation handoff

**Status: complete.** Both reviewers annotated the same 12 cases independently and
`s3_annotation.csv` now carries the real labels in the `reviewer1_*` and `reviewer2_*`
columns. The agreement results are stored in `s3_agreement.json` and analysed in
`AGREEMENT_ANALYSIS.md`.

| Metric | Value |
|---|---:|
| Success raw agreement / Cohen's kappa | 8/12 (66.7%) / -0.20 |
| Unsupported-claim raw agreement / Cohen's kappa | 10/12 (83.3%) / 0.43 |
| Citation raw agreement / Cohen's kappa | 7/12 (58.3%) / -0.25 |
| Reviewer 1 vs automatic judge (success) | 8/12 (66.7%) |
| Reviewer 2 vs automatic judge (success) | 8/12 (66.7%) |

Earlier project material reported a kappa of 1.0. That number came from placeholder
second-reviewer rows and has been withdrawn.

## Remaining work

- Adjudicate the six disputed cases (03, 06, 07, 08, 11, 12) and record the ruling.
- Apply the rubric clarifications in `ANNOTATION_GUIDE.md` before the next round.
- Extend the review to all 30 locked-test questions if time allows.

## Who did what

- Reviewer 1 fills every `reviewer1_*` field.
- Reviewer 2 fills every `reviewer2_*` field.
- Both reviewers must assess the same 12 cases independently.
- Do not discuss verdicts until both reviewers have finished.

## Source of truth

Use the paper, reference answer and gold evidence. Do not copy the automatic judge.

For each case:

1. decide complete success with `yes` or `no`;
2. mark citation support as `supported`, `partial` or `unsupported`;
3. mark whether the response contains an unsupported substantive claim;
4. add a short note when the decision is not obvious.

The case-by-case instructions and rendered answers are in:

- `ANNOTATION_GUIDE.md`;
- `data/manual_review/s3_test_sample.md`;
- `data/manual_review/s3_annotation.csv`.

**Recommended workflow:** each reviewer fills a separate offline worksheet
(`reviewer1_worksheet.html` / `reviewer2_worksheet.html`), exports their own CSV,
and `scripts/merge_annotations.py` combines the two into `s3_annotation.csv`.
See `HOW_TO_ANNOTATE.md` for the full steps.

## Agreement analysis

After both reviewers finish:

```bash
python scripts/compute_manual_agreement.py data/manual_review/s3_annotation.csv
```

Save the command output and add the resulting Cohen's kappa values to the report.

## Integrity rule

Do not ask another model to invent the human labels. If a case is unclear, write a
reviewer note and ask the course instructor or group for clarification.
