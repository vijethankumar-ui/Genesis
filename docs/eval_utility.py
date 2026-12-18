"""T9: three research tasks under 10/30/50 caps.  py -3.12 docs/eval_utility.py"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_lib import (  # noqa: E402
    COUNT_PRIVACY, COUNT_STEP, GROUP_QUESTIONS, MIN_GROUP, QUESTIONS_PER_PERSON,
    QUESTIONS_PER_PURPOSE, RESULTS, SEED, dump_json, eval_blur, find_vcf,
    load_genotype_matrix, publish_count,
)

EVAL_KEY = SEED.to_bytes(16, "big")


def carrier_screening(matrix: dict, panel: list[int], n_people: int) -> dict:
    """Each person needs len(panel) presence queries; cap is 10 per person, 30 lifetime."""
    need = len(panel)
    completed_people, queries, blocked = 0, 0, 0
    lifetime = 0
    for person in range(min(n_people, len(matrix["samples"]))):
        person_used = 0
        ok = True
        for _ in panel:
            if person_used >= QUESTIONS_PER_PERSON or lifetime >= QUESTIONS_PER_PURPOSE:
                blocked += 1
                ok = False
                break
            person_used += 1
            lifetime += 1
            queries += 1
        if ok:
            completed_people += 1
    return {
        "task": "carrier_screening",
        "panel_size": need,
        "people_attempted": min(n_people, len(matrix["samples"])),
        "people_completed": completed_people,
        "queries_spent": queries,
        "blocked": blocked,
        "note": "A panel larger than 10 cannot finish for any one person under QUESTIONS_PER_PERSON.",
    }


def allele_frequency(matrix: dict, n_variants: int) -> dict:
    """One group-count per variant, up to GROUP_QUESTIONS. Error vs exact count after blur/round."""
    samples = set(matrix["samples"])
    n = len(samples)
    refused_small = n < MIN_GROUP
    rows = []
    for i, col in enumerate(matrix["matrix"][:n_variants]):
        if i >= GROUP_QUESTIONS:
            rows.append({"variant": matrix["variants"][i], "status": "blocked_group_cap"})
            continue
        if refused_small:
            rows.append({"variant": matrix["variants"][i], "status": "blocked_min_group", "group_size": n})
            continue
        exact = sum(col)
        blur = eval_blur(matrix["variants"][i], samples, EVAL_KEY)
        published = publish_count(exact, blur, n)
        err = None if published is None else abs(published - exact)
        rows.append({
            "variant": matrix["variants"][i], "status": "ok" if published is not None else "hidden_below_5",
            "exact": exact, "blur": blur, "published": published, "abs_error": err,
        })
    ok_rows = [r for r in rows if r.get("abs_error") is not None]
    return {
        "task": "allele_frequency_estimation",
        "COUNT_PRIVACY": COUNT_PRIVACY, "COUNT_STEP": COUNT_STEP, "MIN_GROUP": MIN_GROUP,
        "group_size": n, "queries_attempted": min(n_variants, len(matrix["matrix"])),
        "queries_published": len(ok_rows),
        "mean_abs_error": (sum(r["abs_error"] for r in ok_rows) / len(ok_rows)) if ok_rows else None,
        "hidden_or_blocked": len(rows) - len(ok_rows),
        "rows": rows,
    }


def cohort_eligibility(matrix: dict, n_filters: int) -> dict:
    """Eligibility counts as group queries with the same blur rule (one count per filter SNP)."""
    return {**allele_frequency(matrix, n_filters), "task": "cohort_eligibility_counts"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=2504)
    parser.add_argument("--snps", type=int, default=60)
    args = parser.parse_args()
    matrix = load_genotype_matrix(find_vcf(), max_samples=args.samples, max_snps=args.snps, seed=SEED)
    panel = list(range(min(8, len(matrix["variants"]))))
    screening = carrier_screening(matrix, panel, n_people=20)
    af = allele_frequency(matrix, n_variants=min(60, len(matrix["variants"])))
    elig = cohort_eligibility(matrix, n_filters=min(12, len(matrix["variants"])))
    payload = {
        "experiment_id": "T9",
        "seed": SEED,
        "caps": {"person": QUESTIONS_PER_PERSON, "lifetime": QUESTIONS_PER_PURPOSE, "group": GROUP_QUESTIONS},
        "dataset": {"synthetic": matrix["synthetic"], "n_samples": len(matrix["samples"]),
                    "source": matrix["source"]},
        "carrier_screening": screening,
        "allele_frequency": {k: v for k, v in af.items() if k != "rows"},
        "allele_frequency_rows": af["rows"],
        "cohort_eligibility": {k: v for k, v in elig.items() if k != "rows"},
        "cohort_eligibility_rows": elig["rows"],
    }
    dump_json(RESULTS / "utility.json", payload)
    print("screening people_completed", screening["people_completed"], "of", screening["people_attempted"])
    print("AF mean_abs_error", af["mean_abs_error"], "published", af["queries_published"])


if __name__ == "__main__":
    main()
