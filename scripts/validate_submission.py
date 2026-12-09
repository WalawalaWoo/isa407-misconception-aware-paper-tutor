"""Validate final artifacts and the primary evidence-aligned results."""

from __future__ import annotations

import csv
import io
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    benchmark = load_jsonl(ROOT / "data" / "benchmark" / "benchmark.jsonl")
    require(len(benchmark) == 40, "Benchmark must contain 40 items")
    require(
        sum(item["split"] == "dev" for item in benchmark) == 10,
        "Development split must contain 10 items",
    )
    require(
        sum(item["split"] == "test" for item in benchmark) == 30,
        "Locked test must contain 30 items",
    )

    result_path = ROOT / "data" / "system_runs" / "test_comparison_evidencefix.json"
    result = json.loads(result_path.read_text(encoding="utf-8"))
    expected = {"s0": 1 / 3, "s1": 29 / 30, "s2": 29 / 30, "s3": 28 / 30}
    systems = {item["system"]: item for item in result["systems"]}
    require(set(systems) == set(expected), "Unexpected system set in primary results")

    for system, success_rate in expected.items():
        require(
            math.isclose(
                systems[system]["success_rate"],
                success_rate,
                rel_tol=0,
                abs_tol=1e-9,
            ),
            f"Unexpected success rate for {system}",
        )
        require(systems[system]["n"] == 30, f"Unexpected sample size for {system}")

        judged_path = (
            ROOT
            / "data"
            / "system_runs"
            / f"{system}_test_deepseek-flash_top5_judged_evidencefix.jsonl"
        )
        judged = load_jsonl(judged_path)
        require(len(judged) == 30, f"Expected 30 judged records in {judged_path.name}")
        observed = (
            sum(record["judgment"].get("success") is True for record in judged)
            / len(judged)
        )
        require(
            math.isclose(observed, success_rate, rel_tol=0, abs_tol=1e-9),
            f"Judged file and summary disagree for {system}",
        )

    strict_summary = json.loads(
        (
            ROOT
            / "data"
            / "system_runs"
            / "dev_comparison_strict_ablation.json"
        ).read_text(encoding="utf-8")
    )
    strict_systems = {item["system"]: item for item in strict_summary["systems"]}
    require(
        set(strict_systems) == {"s1", "s2", "s1_strict", "s2_strict"},
        "Unexpected strict ablation systems",
    )
    for item in strict_systems.values():
        require(
            item["n"] == 10,
            f"Unexpected strict-ablation sample size for {item['system']}",
        )

    required_artifacts = [
        ROOT / "presentation" / "output" / "ISA407_Group_Project_Slides_final.pptx",
        ROOT / "report" / "output" / "ISA407_Project_Report.pdf",
        ROOT / "report" / "ISA407_Project_Report.tex",
        ROOT / "RESULTS.md",
        ROOT / "EXPERIMENT_LOG.md",
        ROOT / "data" / "manual_review" / "s3_annotation.csv",
    ]
    for artifact in required_artifacts:
        require(
            artifact.exists() and artifact.stat().st_size > 0,
            f"Missing artifact: {artifact}",
        )

    annotation_text = (
        ROOT / "data" / "manual_review" / "s3_annotation.csv"
    ).read_text(encoding="utf-8")
    for field in (
        "reviewer1_success",
        "reviewer1_citation",
        "reviewer1_unsupported_claim",
        "reviewer1_notes",
        "reviewer2_success",
        "reviewer2_citation",
        "reviewer2_unsupported_claim",
        "reviewer2_notes",
    ):
        require(field in annotation_text, f"Missing manual-review field: {field}")

    annotation_rows = list(csv.DictReader(io.StringIO(annotation_text)))
    require(len(annotation_rows) == 12, "Manual review must cover 12 cases")
    for row in annotation_rows:
        for field in (
            "reviewer1_success",
            "reviewer1_citation",
            "reviewer1_unsupported_claim",
            "reviewer2_success",
            "reviewer2_citation",
            "reviewer2_unsupported_claim",
        ):
            require(
                row.get(field, "").strip() != "",
                f"Unfilled manual-review field: {row['case_id']}:{field}",
            )

    agreement_path = ROOT / "data" / "manual_review" / "s3_agreement.json"
    require(agreement_path.exists(), f"Missing artifact: {agreement_path}")
    agreement = json.loads(agreement_path.read_text(encoding="utf-8"))
    require(agreement["cases"] == 12, "Agreement summary must cover 12 cases")
    for key in (
        "reviewer_success_raw_agreement",
        "reviewer_success_cohen_kappa",
        "reviewer_unsupported_raw_agreement",
        "reviewer_unsupported_cohen_kappa",
        "reviewer1_vs_automatic_success_agreement",
        "reviewer2_vs_automatic_success_agreement",
    ):
        require(key in agreement, f"Agreement summary is missing {key}")

    print("Submission validation passed.")
    print("Benchmark: 40 items (10 development, 30 locked test)")
    print("Primary evidence-aligned results: S0 33.3%, S1 96.7%, S2 96.7%, S3 93.3%")
    print("Presentation, report, result files and manual-review table are present.")
    print(
        "Two-reviewer manual annotation is complete: success kappa "
        f"{agreement['reviewer_success_cohen_kappa']:.2f} "
        f"(raw {agreement['reviewer_success_raw_agreement']:.3f}), "
        "unsupported-claim kappa "
        f"{agreement['reviewer_unsupported_cohen_kappa']:.2f} "
        f"(raw {agreement['reviewer_unsupported_raw_agreement']:.3f})."
    )
    print(
        "Human vs automatic judge agreement: reviewer 1 "
        f"{agreement['reviewer1_vs_automatic_success_agreement']:.3f}, reviewer 2 "
        f"{agreement['reviewer2_vs_automatic_success_agreement']:.3f}."
    )


if __name__ == "__main__":
    main()
