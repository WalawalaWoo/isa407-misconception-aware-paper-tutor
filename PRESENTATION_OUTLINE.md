# 10-Minute Presentation Outline

> Historical planning outline. The current deliverable is
> `presentation/output/ISA407_Group_Project_Slides_final.pptx`, which uses the
> evidence-aligned results in `RESULTS.md`. The old S3 advantage listed below is not
> the current conclusion.

## Slide 1: Problem

Paper RAG often answers a student's question even when the question contains a wrong
assumption.

Example:

- evidence: improvement only under one condition;
- student: asks why it works on every dataset;
- correct tutor: first rejects the universal claim.

## Slide 2: Research Question

Can a claim-aware evidence-gated agent correct student misconceptions while preserving
citation faithfulness?

## Slide 3: Prior Work

- PaperQA2;
- standard RAG;
- adaptive/self-reflective RAG;
- paper-reading assistants.

Our gap: student misconception correction and controlled abstention.

## Slide 4: Benchmark

- five recent papers;
- 10 development and 30 locked-test questions;
- seven neutral/confident misconception pairs;
- page-grounded gold evidence.

## Slide 5: Systems

S0 direct LLM; S1 standard RAG; S2 beginner RAG; S3 claim verification and evidence
gating.

## Slide 6: Agent Workflow

extract claims -> retrieve -> supported/contradicted/insufficient -> refine -> answer
or abstain -> cite.

## Slide 7: Main Results

Evidence-aligned locked-test success: S0 33.3%; S1 96.7%; S2 96.7%; S3 93.3%.

S1 - S3: +3.3 pp, exact McNemar p = 1.0; S1 and S2 agree on every item.

## Slide 7b: Judge Audit (why the earlier number changed)

Before alignment the judge saw a different evidence set for each system, which made
S3 appear 70.0 pp ahead (93.3% vs 23.3%, p = 9.54e-7). Re-judging every answer against
the passages its own generator used removes that gap.

## Slide 8: Evidence Quality

S3 citation support 0.965 and unsupported-claim rate 3.3%.

S0 has the highest unsupported-claim rate relative to its correctness: it answers well
on most questions but without grounding them in retrieved passages.

## Slide 9: Error Analysis

- missed TriviaQA counterexample;
- SETR table alignment;
- ambiguous ablation reference answer.

## Slide 10: Limitations and Next Steps

- two-reviewer manual review completed: success kappa -0.20, unsupported-claim kappa
  0.43, so the rubric still needs refinement;
- adjudicate the six disputed cases;
- table-aware retrieval;
- multiple seeds and generators;
- larger held-out benchmark.

