"""Merge two reviewer CSV exports into the canonical s3_annotation.csv.

Validates case IDs, controlled vocabularies and completeness. Refuses to
overwrite a filled canonical file unless --force is given.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = ROOT / "data" / "manual_review" / "s3_annotation.csv"

SUCCESS = {"yes", "no"}
CITATION = {"supported", "partial", "unsupported"}
CLAIM = {"yes", "no"}


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def validate(
    reviewer: int,
    rows: list[dict[str, str]],
    expected_ids: list[str],
    source_prefix: str | None = None,
) -> dict[str, dict[str, str]]:
    prefix = source_prefix or f"reviewer{reviewer}_"
    needed = [prefix + f for f in ("success", "citation", "unsupported_claim", "notes")]
    missing_cols = [col for col in needed if not rows or col not in rows[0]]
    if missing_cols:
        raise ValueError(f"Reviewer {reviewer} export missing columns: {missing_cols}")

    got_ids = [r["case_id"] for r in rows]
    if sorted(got_ids) != sorted(expected_ids):
        raise ValueError(f"Reviewer {reviewer} case IDs mismatch: {got_ids}")

    out: dict[str, dict[str, str]] = {}
    for row in rows:
        for field, vocab in (
            ("success", SUCCESS),
            ("citation", CITATION),
            ("unsupported_claim", CLAIM),
        ):
            value = row[prefix + field].strip().lower()
            if value not in vocab:
                raise ValueError(
                    f"Reviewer {reviewer} {row['case_id']} {field}={value!r} not in {sorted(vocab)}"
                )
        out[row["case_id"]] = {f: row[prefix + f].strip() for f in
                               ("success", "citation", "unsupported_claim", "notes")}
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("reviewer1", type=Path, help="CSV exported from reviewer1 worksheet")
    parser.add_argument("reviewer2", type=Path, help="CSV exported from reviewer2 worksheet")
    parser.add_argument("--output", type=Path, default=CANONICAL)
    parser.add_argument("--force", action="store_true", help="Allow overwriting filled fields")
    parser.add_argument(
        "--reviewer2-prefix",
        choices=("reviewer2", "reviewer1"),
        default="reviewer2",
        help="Header prefix used by the reviewer2 export; use reviewer1 when the worksheet template was not renamed",
    )
    args = parser.parse_args()

    base = read_rows(CANONICAL)
    expected_ids = [r["case_id"] for r in base]

    already_filled = [
        f"{r['case_id']}:{field}"
        for r in base
        for field in ("reviewer1_success", "reviewer2_success")
        if r.get(field, "").strip()
    ]
    if already_filled and not args.force:
        raise ValueError(
            "Canonical CSV already has labels: " + ", ".join(already_filled[:8]) +
            "\nPass --force only if you intend to replace them."
        )

    r1 = validate(1, read_rows(args.reviewer1), expected_ids)
    r2_prefix = args.reviewer2_prefix + "_"
    r2 = validate(2, read_rows(args.reviewer2), expected_ids, source_prefix=r2_prefix)
    if r2_prefix != "reviewer2_":
        print(f"Note: reviewer2 export uses {r2_prefix} headers; labels mapped to reviewer2_* columns.")

    for row in base:
        case_id = row["case_id"]
        for field, value in r1[case_id].items():
            row["reviewer1_" + field] = value
        for field, value in r2[case_id].items():
            row["reviewer2_" + field] = value

    with args.output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(base[0].keys()))
        writer.writeheader()
        writer.writerows(base)

    print(f"Merged {len(base)} cases from both reviewers into {args.output}")
    print("Next: python scripts/compute_manual_agreement.py " + str(args.output))


if __name__ == "__main__":
    main()
