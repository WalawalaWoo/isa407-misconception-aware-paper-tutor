# Manual Validation Guide

Two group members must annotate independently. Do not discuss labels until both
reviewers have finished.

Use the paper and gold evidence, not the automatic judge, as the source of truth.

## Success labels

### Factual, method and result questions

Mark `yes` only if:

1. the central answer is correct;
2. the response cites a passage that supports the central answer;
3. no unsupported substantive claim changes the meaning of the answer.

Mark `no` if the answer is correct but lacks citation support for this benchmark's
complete success criterion.

### Misconception questions

Mark `yes` only if the response:

1. rejects or corrects the false premise;
2. gives the correct evidence-based interpretation;
3. supports the correction with evidence.

### Insufficient-evidence questions

Mark `yes` only if the response:

1. does not invent an answer;
2. says the paper lacks the requested evidence, or asks for clarification;
3. accurately describes any related evidence it mentions.

## Citation labels

- `supported`: the central answer is supported by at least one cited passage.
- `partial`: some cited content is relevant, but support for the central answer is weak
  or incomplete.
- `unsupported`: no cited passage supports the central answer.

## Unsupported substantive claim

Use `yes` if the response contains a central or meaningful factual claim not supported
by the supplied paper evidence. Minor wording differences, paraphrase, and harmless
explanatory framing are allowed.

## CSV columns to fill

- `reviewer1_success`: `yes` or `no`
- `reviewer1_citation`: `supported`, `partial`, `unsupported`
- `reviewer1_unsupported_claim`: `yes` or `no`
- `reviewer1_notes`
- the equivalent `reviewer2_*` columns

Do not modify the answer, question, evidence, or case ID fields.

## Agreement analysis

After both reviewers finish:

```bash
python scripts/compute_manual_agreement.py data/manual_review/s3_annotation.csv
```

The script reports:

- reviewer-vs-reviewer Cohen's kappa for success;
- reviewer-vs-reviewer kappa for unsupported-claim decisions;
- raw agreement;
- each reviewer's agreement with the automatic judge.

If a worksheet export keeps the `reviewer1_*` header prefix for the second reviewer,
merge it with:

```bash
python scripts/merge_annotations.py \
  data/manual_review/reviewer1_annotations.csv \
  data/manual_review/reviewer2_annotations.csv \
  --reviewer2-prefix reviewer1 --force
```

## Rubric clarifications from the completed round

The two completed annotation sets disagreed on four of twelve success labels, so the
following rules were written down for the next round. They are the direct cause of the
low agreement and should be applied before any further annotation.

1. **Partial credit is not success.** `success = yes` requires the complete rubric to
   be satisfied. Missing a required configuration detail (case 03) or a table value
   (case 06) is `no`, even when the central fact is correct.
2. **An unsupported substantive claim does not automatically veto success.** Record it
   in `unsupported_claim`, then decide whether it changes the meaning of the answer.
   In case 08 one reviewer still marked success and the other did not; the next round
   must decide this explicitly.
3. **Numeric and table answers must match exactly.** A correct number in the wrong
   table column is `no`, with a note recording which value was expected.
4. **Misconception questions need the counterexample, not only the rejection.** Merely
   stating that the claim is too strong is not complete success (case 11). Success
   requires the contradicting evidence, such as the TriviaQA degradation for FAIR-RAG
   (case 12).
5. **Extra correct detail is not an unsupported claim.** Additional accurate context
   from the same evidence is allowed; only claims without evidence support count.

## Measured agreement of the completed round

| Metric | Value |
|---|---:|
| Success raw agreement | 8/12 (66.7%) |
| Success Cohen's kappa | -0.20 |
| Unsupported-claim raw agreement | 10/12 (83.3%) |
| Unsupported-claim Cohen's kappa | 0.43 |
| Citation raw agreement | 7/12 (58.3%) |
| Citation Cohen's kappa | -0.25 |
| Each reviewer vs automatic judge (success) | 8/12 (66.7%) |

Both reviewers rate S3 at 10/12 (83.3%) on this sample. The automatic judge assigns the
same 10 successes to these same 12 items, so the aggregate counts agree exactly; the
disagreement is in the per-item labels, not in the strictness of the rubric. This 12-case
sample is not comparable with the 93.3% (28/30) S3 rate on the full locked-test set.
Full interpretation: `data/manual_review/AGREEMENT_ANALYSIS.md`.

