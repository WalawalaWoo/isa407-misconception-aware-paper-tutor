# Submission checklist

## Completed

- [x] Benchmark validation: 40 items and all gold quotes match their cited pages.
- [x] Four main systems use the same generator and Top-5 retrieval where applicable.
- [x] Original S1/S2 answers preserved after the evidence-alignment correction.
- [x] All four systems rejudged under the corrected evidence protocol.
- [x] Primary analysis copied to `data/system_runs/test_comparison_evidencefix.json`.
- [x] Strict-prompt ablations run on development data only.
- [x] Current results, limitations and negative result documented in `RESULTS.md`.
- [x] Technical report updated and compiled.
- [x] Final 11-slide presentation rebuilt and visually inspected.
- [x] Submission validation script added.
- [x] Public repository excludes API keys, `.env` files and third-party PDFs.

## Required before group submission

- [x] Reviewer 1 filled all `reviewer1_*` fields in `s3_annotation.csv`.
- [x] Reviewer 2 independently filled all `reviewer2_*` fields.
- [x] Ran `python scripts/compute_manual_agreement.py data/manual_review/s3_annotation.csv`.
- [x] Added the agreement result to the report (`report/ISA407_Project_Report.tex`,
      `RESULTS.md` and `data/manual_review/AGREEMENT_ANALYSIS.md`).
- [ ] Adjudicate the six disputed cases (03, 06, 07, 08, 11, 12) and tighten the rubric.
- [ ] Extend the manual review to all 30 locked-test questions.
- [ ] Each student adds an accurate individual contribution statement.
- [ ] Every presenter can explain the evidence-alignment correction and negative result.

## Manual review outcome

| Metric | Value |
|---|---:|
| Success raw agreement / Cohen's kappa | 8/12 (66.7%) / -0.20 |
| Unsupported-claim raw agreement / Cohen's kappa | 10/12 (83.3%) / 0.43 |
| Reviewer 1 vs automatic judge | 8/12 (66.7%) |
| Reviewer 2 vs automatic judge | 8/12 (66.7%) |
| Human success rate per reviewer | 10/12 (83.3%) |

The earlier kappa of 1.0 came from placeholder reviewer 2 rows and has been withdrawn.
The review does not validate the automatic judge; it shows that partial credit,
unsupported-claim thresholds and numeric precision still need an explicit rubric.

## Commands

```bash
python scripts/validate_benchmark.py
python scripts/validate_submission.py
```

The first command validates benchmark structure and gold-quote page alignment. The second
checks final artifact presence, system counts, primary success rates and the strict
development ablation files.

## Submission principle

Do not restore the earlier 23.3% / 16.7% S1/S2 results. Those judgments used a different
evidence set from the generator. The current conclusion is that standard RAG, beginner
RAG and the proposed agent perform similarly, with no evidence-gating advantage.
