"""T10: Shringarpure/Raisaro-style LR Beacon vs GENESIS caps.

py -3.12 docs/eval_baselines.py

Policy labels (do not rename):
  unprotected_beacon       — unlimited Boolean answers
  raisaro_lr_budget        — stop when cumulative log-LR reaches tau
  genesis_presence_cap     — stop at QUESTIONS_PER_PERSON
  approved_users_unlimited — labeled separately; not an Oliveira/Portuguese implementation
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_lib import QUESTIONS_PER_PERSON, RESULTS, SEED, dump_json, find_vcf, load_genotype_matrix  # noqa: E402

# Raisaro-style: halt when log-likelihood of membership exceeds tau (nats).
TAU = 3.0  # about e^3 ≈ 20:1; a student-scale threshold, not a fitted α=0.05 table


def snp_log_lr(carrier: bool, af: float, in_beacon: bool) -> float:
    """One-SNP contribution to a membership LR when the Beacon answers `in_beacon`.

    Uses a small-Beacon Bernoulli model: P(yes | member) ≈ 1-(1-af)^2 for diploids
    approximated as af_carrier = 1-(1-af)**2, P(yes | non-member) ≈ 1-(1-p_pop)^N
    folded into the allele frequency the Beacon actually has. If the victim is a
    carrier and the Beacon says yes, LR increases more for rarer alleles.
    """
    af = min(0.49, max(0.01, af))
    p_yes_out = af  # chance a random outsider carries it (approx)
    if carrier and in_beacon:
        # Shringarpure-style: rare yes answers are more identifying
        return math.log((0.99) / max(p_yes_out, 1e-6))
    if (not carrier) and (not in_beacon):
        return math.log((0.99) / max(1 - p_yes_out, 1e-6))
    return math.log(max(1e-6, 1 - 0.99)) - math.log(max(p_yes_out, 1e-6))


def victim_order(matrix: dict, victim: int) -> list[int]:
    """Rarest SNPs the victim carries first (best-case membership queries)."""
    scored = [(matrix["afs"][v], v) for v, col in enumerate(matrix["matrix"]) if col[victim]]
    scored.sort()
    return [v for _af, v in scored]


def run_policy(matrix: dict, victim: int, order: list[int], policy: str) -> dict:
    log_lr, queries, stopped = 0.0, 0, "budget"
    if not order:
        return {"policy": policy, "queries": 0, "log_lr_nats": 0.0, "stopped": "no_carrier_snps"}
    for v in order:
        col = matrix["matrix"][v]
        af = matrix["afs"][v]
        in_beacon = any(col)  # Beacon yes iff anyone in the loaded cohort carries it
        victim_carries = col[victim]
        if policy == "genesis_presence_cap" and queries >= QUESTIONS_PER_PERSON:
            stopped = "genesis_cap"
            break
        if policy == "raisaro_lr_budget" and log_lr >= TAU:
            stopped = "raisaro_tau"
            break
        # unprotected and approved_users_unlimited never break here
        log_lr += snp_log_lr(victim_carries, af, in_beacon)
        queries += 1
        if policy == "raisaro_lr_budget" and log_lr >= TAU:
            stopped = "raisaro_tau"
            break
    if policy in ("unprotected_beacon", "approved_users_unlimited") and queries == len(order):
        stopped = "exhausted_panel"
    return {"policy": policy, "queries": queries, "log_lr_nats": log_lr, "stopped": stopped}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=2504)
    parser.add_argument("--snps", type=int, default=80)
    parser.add_argument("--victims", type=int, default=20)
    args = parser.parse_args()
    matrix = load_genotype_matrix(find_vcf(), max_samples=args.samples, max_snps=args.snps, seed=SEED)
    n = len(matrix["samples"])
    policies = (
        "unprotected_beacon",
        "raisaro_lr_budget",
        "genesis_presence_cap",
        "approved_users_unlimited",
    )
    by_policy = {p: [] for p in policies}
    n_victims = min(args.victims, n)
    for victim in range(n_victims):
        order = victim_order(matrix, victim)
        for p in policies:
            by_policy[p].append(run_policy(matrix, victim, order, p))
    summary = {}
    for p, runs in by_policy.items():
        qs = [r["queries"] for r in runs]
        lrs = [r["log_lr_nats"] for r in runs]
        summary[p] = {
            "n_victims": len(runs),
            "mean_queries": sum(qs) / len(qs),
            "mean_log_lr_nats": sum(lrs) / len(lrs),
            "stopped": {s: sum(1 for r in runs if r["stopped"] == s) for s in {r["stopped"] for r in runs}},
        }
    payload = {
        "experiment_id": "T10",
        "seed": SEED,
        "tau_nats": TAU,
        "dataset": {"synthetic": matrix["synthetic"], "n_samples": n, "n_snps": len(matrix["variants"]),
                    "source": matrix["source"]},
        "label_note": (
            "approved_users_unlimited is a policy variant in this script only. "
            "It is not an implementation of Oliveira et al. or the Portuguese Beacon."
        ),
        "summary": summary,
        "runs": by_policy,
    }
    dump_json(RESULTS / "baselines.json", payload)
    for p, s in summary.items():
        print(f"{p:28} mean_q={s['mean_queries']:.2f} mean_logLR={s['mean_log_lr_nats']:.2f} {s['stopped']}")


if __name__ == "__main__":
    main()
