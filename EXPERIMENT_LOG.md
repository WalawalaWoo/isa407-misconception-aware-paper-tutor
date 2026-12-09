# Experiment Log

## 2026-12-03

- Created the Option X scope.
- Downloaded and processed five 2025 open-access papers.
- Created 40 benchmark questions with page-grounded gold evidence.
- Built TF-IDF Standard-RAG retrieval baseline.
- Implemented S0-S3 and the strict judge.

## 2026-12-04

### Development run

- Ran 10 development questions through all four systems.
- Inspected claim extraction and response completeness.
- Strengthened claim extraction to avoid treating every ordinary factual question
  as several claims.
- Updated the judge to audit extra claims against the evidence supplied to the
  system rather than only the minimal gold quote.

### Pre-fix locked test

- Ran all four systems on the 30-question locked test.
- Detected a response-completeness bug: non-empty truncated content was accepted
  when `finish_reason=length`.
- Archived all raw and judged pre-fix files under `data/system_runs/pre_length_fix/`.

### Post-fix locked test

- Changed only response-completeness handling in `llm.py`.
- Did not modify the benchmark.
- Did not modify the S3 prompt or workflow after locked-test inspection.
- Reran all four systems on the same 30 questions.
- Rejudged all post-fix outputs.
- Primary analysis is stored in `test_comparison_postfix.json`.

## Reproduction commands

```bash
python scripts/prepare_corpus.py
python scripts/validate_benchmark.py
python scripts/run_retrieval.py --split all --top-k 5
python scripts/run_systems.py --split dev --systems s0,s1,s2,s3 --top-k 5
python scripts/run_systems.py --split test --systems s0,s1,s2,s3 --top-k 5
python scripts/evaluate_runs.py data/system_runs/s3_test_deepseek-flash_top5.jsonl
python scripts/analyze_judgments.py <judged files> --output data/system_runs/test_comparison_postfix.json
```

## 2026-12-06

### Evidence-alignment correction

- Audited the S1/S2 judged runs and found that their raw records did not retain the
  Top-5 passages used during generation.
- The judge therefore fell back to the first-page excerpt when auditing extra S1/S2
  claims. It also labeled evidence as `[S1]`, while system responses cited `[E1]`.
- Corrected the evaluator to:
  - reconstruct the same deterministic Top-5 TF-IDF evidence for historical S1/S2
    records that lack stored evidence;
  - present evidence to the judge with the same `[E1]` identifiers used in generation.
- The generated S1/S2 answers remain unchanged. Old judgments will be archived before
  rejudging under the corrected evidence-alignment protocol.
- Rejudged all four systems on the locked test with the corrected evidence protocol.
- Corrected locked-test success: S0 33.3%, S1 96.7%, S2 96.7%, S3 93.3%.
- The earlier large S3 advantage disappeared. S1 and S2 have identical pass/fail
  outcomes; S3 is one question worse.
- The primary analysis is now `data/system_runs/test_comparison_evidencefix.json`.

### Strict RAG ablations

- Added `s1_strict` and `s2_strict` development-time variants.
- They constrain the answer to the requested information, limit response length,
  require evidence identifiers on paper facts, prohibit unrequested background, and
  require abstention when evidence is insufficient.
- These variants must be tuned on the development split only. The existing locked test
  remains the v1 evaluation of the original systems.
- Development results after evidence alignment: S1 10/10, S2 9/10,
  S1-strict 10/10, S2-strict 10/10.
- S1-strict has no observed gain over S1; S2-strict repairs one development failure.
- There is not enough evidence to claim strict prompting improves locked-test
  performance.

## 2026-12-09

### Two-reviewer manual validation

- Collected two independent human annotation sets for the fixed 12-case S3 sample.
  Reviewer 2's worksheet export kept the `reviewer1_*` header prefix, so
  `scripts/merge_annotations.py --reviewer2-prefix reviewer1` maps it onto the
  `reviewer2_*` columns of `data/manual_review/s3_annotation.csv`.
- Validated all 12 `case_id` values and every label against the controlled vocabulary
  before merging.
- Recomputed agreement with `scripts/compute_manual_agreement.py`:
  - success: raw agreement 8/12 (66.7%), Cohen's kappa -0.20;
  - unsupported claim: raw agreement 10/12 (83.3%), Cohen's kappa 0.43;
  - citation quality (supplementary): raw agreement 7/12 (58.3%), kappa -0.25.
- Each reviewer agrees with the automatic judge on 8/12 success labels, on different
  cases (reviewer 1: 03, 06, 07, 11; reviewer 2: 07, 08, 11, 12). The majority vote of
  the two reviewers matches the judge on 10/12.
- The two-human results show that the rubric is not yet operationalised for partial
  credit, unsupported-claim thresholds and numeric precision. `ANNOTATION_GUIDE.md` now
  lists the clarifications for the next round.
- Both reviewers rate S3 at 10/12 (83.3%) on the sample. The automatic judge assigns the
  same 10 successes to these same 12 items, so the aggregate counts agree exactly; the
  disagreement is in the per-item labels rather than in the strictness of the rubric. The
  12-case sample is not comparable with the 93.3% (28/30) S3 rate on the full locked-test
  set.
- Full analysis: `data/manual_review/AGREEMENT_ANALYSIS.md`.

