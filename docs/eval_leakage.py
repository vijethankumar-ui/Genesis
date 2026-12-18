"""T8: unique-ID vs k SNPs, and Mendelian kinship inference.  py -3.12 docs/eval_leakage.py"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_lib import (  # noqa: E402
    QUESTIONS_PER_PERSON, QUESTIONS_PER_PURPOSE, RESULTS, SEED, dump_json, find_pedigree, find_vcf,
    load_genotype_matrix, load_pedigree,
)

SCALE = 10  # 10× integer credits so weight 0.5 charges 5, not round-to-1


def unique_identification(matrix: dict, k_max: int) -> list[dict]:
    """Greedy SNPs that maximize singleton bins (best-case common SNPs)."""
    n = len(matrix["samples"])
    remaining = set(range(len(matrix["matrix"])))
    bins: list[tuple[int, ...]] = [tuple(range(n))]
    history = []
    for k in range(1, k_max + 1):
        best_i, best_singletons = None, -1
        for i in remaining:
            col = matrix["matrix"][i]
            singles = 0
            for bin_ids in bins:
                yes = sum(1 for s in bin_ids if col[s])
                no = len(bin_ids) - yes
                singles += int(yes == 1) + int(no == 1)
            if singles > best_singletons:
                best_singletons, best_i = singles, i
        if best_i is None:
            break
        remaining.remove(best_i)
        col = matrix["matrix"][best_i]
        nxt = []
        for bin_ids in bins:
            yes = tuple(s for s in bin_ids if col[s])
            no = tuple(s for s in bin_ids if not col[s])
            if yes:
                nxt.append(yes)
            if no:
                nxt.append(no)
        bins = nxt
        unique = sum(1 for b in bins if len(b) == 1)
        history.append({
            "k": k, "variant": matrix["variants"][best_i],
            "unique_individuals": unique, "fraction_unique": unique / n, "n": n,
        })
    return history


def mendel_predict(parent_carrier: bool, af: float) -> bool:
    """If the parent carries the allele, guess the child does; else guess by AF < 0.5 → absent."""
    if parent_carrier:
        return True
    return af >= 0.5


def kinship_attack(matrix: dict, pedigree: dict, *, charging: str, scale: int = SCALE) -> dict:
    """Query the parent's SNPs to guess the child's carrier status.

    charging=off: parent budget SCALE*10 credits, child unused.
    charging=on:  each query costs SCALE on parent and SCALE*0.5 on child.
    """
    sample_index = {s: i for i, s in enumerate(matrix["samples"])}
    pairs = [p for p in pedigree["parent_child"]
             if p["parent"] in sample_index and p["child"] in sample_index]
    # OFF: relative can be queried up to the lifetime 30 (unlinked collusion on the parent).
    # ON: child's scaled cap binds first (10*scale credits, 0.5 weight → 5 per query → 20 queries).
    parent_cap = QUESTIONS_PER_PURPOSE * scale
    child_cap = QUESTIONS_PER_PERSON * scale
    cost_parent, cost_child = scale, (scale // 2 if charging == "on" else 0)
    per_pair = []
    for pair in pairs[:40]:
        pi, ci = sample_index[pair["parent"]], sample_index[pair["child"]]
        p_left, c_left, correct, asked = parent_cap, child_cap, 0, 0
        for v, col in enumerate(matrix["matrix"]):
            if p_left < cost_parent or c_left < cost_child:
                break
            p_left -= cost_parent
            c_left -= cost_child
            asked += 1
            guess = mendel_predict(col[pi], matrix["afs"][v])
            correct += int(guess == col[ci])
        per_pair.append({"asked": asked, "correct": correct,
                         "accuracy": (correct / asked) if asked else None})
    asked = [r["asked"] for r in per_pair]
    acc = [r["accuracy"] for r in per_pair if r["accuracy"] is not None]
    return {
        "charging": charging, "scale": scale, "weight": 0.5,
        "pairs": len(per_pair),
        "mean_queries": sum(asked) / len(asked) if asked else 0,
        "mean_accuracy": sum(acc) / len(acc) if acc else None,
        "per_pair": per_pair,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=2504)
    parser.add_argument("--snps", type=int, default=80)
    parser.add_argument("--pedigree-file", type=Path, default=None)
    parser.add_argument("--k-max", type=int, default=30)
    args = parser.parse_args()
    vcf = find_vcf()
    matrix = load_genotype_matrix(vcf, max_samples=args.samples, max_snps=args.snps, seed=SEED)
    if matrix["synthetic"] and args.samples > len(matrix["samples"]):
        matrix = load_genotype_matrix(None, max_samples=args.samples, max_snps=args.snps, seed=SEED)
    ped_path = args.pedigree_file or find_pedigree()
    pedigree = load_pedigree(ped_path, matrix["samples"], seed=SEED)
    k_max = min(args.k_max, len(matrix["variants"]))
    unique = unique_identification(matrix, k_max)
    at_10 = next((r for r in unique if r["k"] == 10), unique[-1] if unique else None)
    at_30 = next((r for r in unique if r["k"] == 30), unique[-1] if unique else None)
    off = kinship_attack(matrix, pedigree, charging="off")
    on = kinship_attack(matrix, pedigree, charging="on")
    payload = {
        "experiment_id": "T8",
        "seed": SEED,
        "dataset": {
            "vcf": matrix["source"], "synthetic": matrix["synthetic"],
            "n_samples": len(matrix["samples"]), "n_snps": len(matrix["variants"]),
            "requested_samples": args.samples,
        },
        "pedigree": {"source": pedigree["source"], "synthetic": pedigree["synthetic"],
                     "n_pairs": len(pedigree["parent_child"]),
                     "note": pedigree.get("note")},
        "unique_identification": unique,
        "cap_critique": {
            "at_k_10": at_10, "at_k_30": at_30,
            "note": "These are greedy common-SNP splits on the loaded matrix, not a proof that 10 or 30 is optimal.",
        },
        "kinship_inference": {"off": {k: v for k, v in off.items() if k != "per_pair"},
                              "on_scaled_half_credit": {k: v for k, v in on.items() if k != "per_pair"},
                              "off_detail": off["per_pair"],
                              "on_detail": on["per_pair"]},
    }
    dump_json(RESULTS / "leakage_and_kinship.json", payload)
    print(f"dataset synthetic={matrix['synthetic']} n={len(matrix['samples'])} snps={len(matrix['variants'])}")
    if at_10:
        print(f"unique at k=10: {at_10['unique_individuals']}/{at_10['n']}")
    print(f"kinship accuracy off={off['mean_accuracy']} queries={off['mean_queries']}")
    print(f"kinship accuracy on ={on['mean_accuracy']} queries={on['mean_queries']}")


if __name__ == "__main__":
    main()
