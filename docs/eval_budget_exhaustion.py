"""T7: four budget policies vs k attacker identities.  py -3.12 docs/eval_budget_exhaustion.py"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_lib import (  # noqa: E402
    QUESTIONS_PER_PERSON, QUESTIONS_PER_PURPOSE, SEED, RESULTS, dump_json, ensure_results,
)

PER_PROJECT = QUESTIONS_PER_PERSON  # team/project share of one person's cap
GLOBAL = QUESTIONS_PER_PURPOSE
PER_ID = QUESTIONS_PER_PERSON
HONEST_WANT = QUESTIONS_PER_PERSON
SEEDS = (SEED, SEED + 1, SEED + 2)


def _take(remaining: list[int], want: int) -> int:
    got = 0
    for i, left in enumerate(remaining):
        if got >= want:
            break
        use = min(left, want - got)
        remaining[i] -= use
        got += use
    return got


def simulate(policy: str, k: int) -> dict:
    """One participant, queries always succeed until a cap blocks them.

    (a) global lifetime only
    (b) global + per-identity (k unlinked identities on the malicious project)
    (c) global + per-project share (all k sit on one project, share PER_PROJECT)
    (d) (b)+(c)+linking (k logins collapse to one identity pool)
    """
    global_left = GLOBAL
    if policy == "a_global_only":
        attacker = min(k * 10**9, global_left)
        global_left -= attacker
        honest = min(HONEST_WANT, global_left)
    elif policy == "b_global_per_identity":
        id_caps = [PER_ID] * k
        attacker = _take(id_caps, min(sum(id_caps), global_left))
        global_left -= attacker
        honest = min(HONEST_WANT, PER_ID, global_left)
    elif policy == "c_global_per_project":
        attacker = min(PER_PROJECT, global_left)
        global_left -= attacker
        honest = min(HONEST_WANT, PER_PROJECT, global_left)
    elif policy == "d_genesis_linked":
        attacker = min(PER_ID, PER_PROJECT, global_left)
        global_left -= attacker
        honest = min(HONEST_WANT, PER_ID, PER_PROJECT, global_left)
    else:
        raise ValueError(policy)
    return {
        "k": k,
        "attacker_queries": attacker,
        "honest_queries": honest,
        "drain_fraction": attacker / GLOBAL,
        "legitimate_answered_fraction": honest / HONEST_WANT,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--k-max", type=int, default=50)
    args = parser.parse_args()
    policies = (
        "a_global_only",
        "b_global_per_identity",
        "c_global_per_project",
        "d_genesis_linked",
    )
    rows = []
    for policy in policies:
        for k in range(1, args.k_max + 1):
            rows.append({"policy": policy, **simulate(policy, k), "seed": SEED})
    payload = {
        "experiment_id": "T7",
        "seeds": list(SEEDS),
        "note": "Deterministic caps; mean/variance across seeds is 0. Queries always succeed until a cap.",
        "caps": {"global": GLOBAL, "per_identity": PER_ID, "per_project": PER_PROJECT},
        "rows": rows,
        "variance_across_seeds": 0.0,
    }
    ensure_results()
    dump_json(RESULTS / "budget_exhaustion.json", payload)
    csv_path = RESULTS / "budget_exhaustion.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed; wrote CSV only")
        for policy in policies:
            at50 = next(r for r in rows if r["policy"] == policy and r["k"] == args.k_max)
            print(f"{policy:24} k={args.k_max} drain={at50['drain_fraction']:.2f} "
                  f"legit={at50['legitimate_answered_fraction']:.2f}")
        return
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    for policy in policies:
        subset = [r for r in rows if r["policy"] == policy]
        xs = [r["k"] for r in subset]
        axes[0].plot(xs, [r["drain_fraction"] for r in subset], label=policy)
        axes[1].plot(xs, [r["legitimate_answered_fraction"] for r in subset], label=policy)
    axes[0].set_title("Malicious drain / lifetime 30")
    axes[1].set_title("Honest 10-query panel answered")
    for ax in axes:
        ax.set_xlabel("attacker identities k")
        ax.set_ylim(-0.05, 1.05)
        ax.legend(fontsize=7)
    fig.tight_layout()
    png = RESULTS / "budget_exhaustion.png"
    fig.savefig(png, dpi=120)
    print(f"wrote {RESULTS / 'budget_exhaustion.json'} and {png}")


if __name__ == "__main__":
    main()
