"""T13: honest coverage fraction for docs/cases_2024_2026.csv.

py -3.12 docs/eval_coverage.py
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "docs" / "cases_2024_2026.csv"
PLACEHOLDER = "PLACEHOLDER_PASTE_FROM_SURVEY"


def load_rows() -> list[dict]:
    with CSV_PATH.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def coverage(rows: list[dict]) -> dict:
    total = len(rows)
    named = [r for r in rows if r["case_name"] != PLACEHOLDER]
    covered = [r for r in named if r["coverage_status"] == "covered"]
    partial = [r for r in named if r["coverage_status"] == "partial"]
    return {
        "experiment_id": "T13",
        "total_rows": total,
        "named_cases": len(named),
        "placeholder_rows": total - len(named),
        "covered": len(covered),
        "partial": len(partial),
        "coverage_named": f"{len(covered)} / {len(named)}" if named else "0 / 0",
        "coverage_of_25": f"{len(covered)} / {total}",
        "partial_of_25": f"{len(partial)} / {total}",
        "honest_fraction_covered_of_25": (len(covered) / total) if total else 0.0,
        "note": "Placeholders are not covered. Do not treat coverage_of_25 as 1.0 until names are pasted.",
    }


def main() -> None:
    rows = load_rows()
    stats = coverage(rows)
    for key, value in stats.items():
        print(f"{key}: {value}")
    if stats["placeholder_rows"]:
        sys.exit(0)


if __name__ == "__main__":
    main()
