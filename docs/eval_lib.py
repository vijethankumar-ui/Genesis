"""Shared helpers for GENESIS evaluation scripts. No FastAPI, no database."""

from __future__ import annotations

import gzip
import hmac
import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261218
RESULTS = ROOT / "docs" / "results"

# Match app.core.config (copied so evals run without loading the vault).
QUESTIONS_PER_PERSON = 10
QUESTIONS_PER_PURPOSE = 30
GROUP_QUESTIONS = 50
MIN_GROUP = 20
COUNT_STEP = 5
COUNT_PRIVACY = 0.5

VCF_NAME = "ALL.chr22.phase3_shapeit2_mvncall_integrated_v5a.20130502.genotypes.vcf.gz"


def ensure_results() -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    return RESULTS


def dump_json(path: Path, payload: dict) -> Path:
    ensure_results()
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return path


def find_vcf() -> Path | None:
    candidates = [
        ROOT / "data" / "raw" / VCF_NAME,
        Path.home() / "data" / "raw" / VCF_NAME,
        ROOT / "fixtures" / "demo.vcf.gz",
    ]
    for path in candidates:
        if path.is_file() and path.stat().st_size > 1000:
            return path
    return None


def find_pedigree() -> Path | None:
    for path in (
        ROOT / "data" / "raw" / "20130606_g1k.ped",
        ROOT / "data" / "20130606_g1k.ped",
        ROOT / "data" / "raw" / "pedigree.tsv",
    ):
        if path.is_file():
            return path
    return None


def carrier(gt: str) -> bool:
    if not gt or gt[0] in ".~":
        return False
    return "1" in gt.replace("/", "|")


def load_genotype_matrix(path: Path | None, *, max_samples: int, max_snps: int, seed: int = SEED) -> dict:
    """Rows = sample IDs, columns = variant IDs, values = carrier bools."""
    if path is None:
        return _synthetic_matrix(max_samples, max_snps, seed)
    rng = random.Random(seed)
    samples: list[str] = []
    variants: list[str] = []
    afs: list[float] = []
    columns: list[list[bool]] = []
    with gzip.open(path, "rt", encoding="ascii") as lines:
        for line in lines:
            if line.startswith("##"):
                continue
            if line.startswith("#CHROM"):
                samples = line.rstrip("\n").split("\t")[9:][:max_samples]
                continue
            parts = line.rstrip("\n").split("\t", 9)
            if len(parts) < 10:
                continue
            _chrom, _pos, name, ref, alt, _q, passed, info, _fmt, rest = parts
            if passed != "PASS" or not name.startswith("rs") or len(ref) != 1 or len(alt) != 1:
                continue
            try:
                af = float(next(f[3:] for f in info.split(";") if f.startswith("AF=")))
            except StopIteration:
                continue
            if not 0.05 <= af <= 0.95:
                continue
            gts = rest.split("\t")[: len(samples)]
            if len(gts) < len(samples):
                continue
            if rng.random() > min(1.0, max_snps / 400) and len(variants) > 8:
                continue
            variants.append(name)
            afs.append(af)
            columns.append([carrier(g.split(":", 1)[0]) for g in gts])
            if len(variants) >= max_snps:
                break
    if not variants:
        return _synthetic_matrix(max_samples, max_snps, seed)
    return {
        "source": str(path),
        "synthetic": False,
        "samples": samples,
        "variants": variants,
        "afs": afs,
        "matrix": columns,  # variant-major
    }


def _synthetic_matrix(max_samples: int, max_snps: int, seed: int) -> dict:
    rng = random.Random(seed)
    n = max(20, max_samples)
    m = max(8, max_snps)
    samples = [f"HG{i:05d}" for i in range(1, n + 1)]
    variants, afs, columns = [], [], []
    for j in range(m):
        af = rng.uniform(0.08, 0.45)
        variants.append(f"rs{9000 + j}")
        afs.append(af)
        columns.append([rng.random() < af for _ in samples])
    return {"source": "synthetic_fallback", "synthetic": True, "samples": samples,
            "variants": variants, "afs": afs, "matrix": columns}


def load_pedigree(path: Path | None, samples: list[str], seed: int = SEED) -> dict:
    """Return parent-child pairs among `samples`. Synthetic if no file."""
    if path and path.is_file():
        pairs = []
        text = path.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if not line or line.startswith("#"):
                continue
            parts = line.replace(",", "\t").split()
            if len(parts) < 4:
                continue
            # PED: family, individual, father, mother, ...
            child, father, mother = parts[1], parts[2], parts[3]
            for parent in (father, mother):
                if parent not in ("0", "NA", ".") and child in samples and parent in samples:
                    pairs.append({"child": child, "parent": parent, "source": "pedigree-file"})
        return {"source": str(path), "synthetic": False, "parent_child": pairs}
    rng = random.Random(seed)
    ids = list(samples)
    rng.shuffle(ids)
    pairs = []
    for i in range(0, min(len(ids) - 1, 80), 2):
        pairs.append({"child": ids[i], "parent": ids[i + 1], "source": "synthetic_fallback"})
    return {"source": "synthetic_fallback", "synthetic": True, "parent_child": pairs,
            "note": "No 1000 Genomes PED in data/. Pairs are shuffled sample IDs, not real relatedness."}


def eval_blur(variant_id: str, samples: set[str], key: bytes) -> int:
    """Same geometric construction as question_service._blur (evaluation key, not vault key)."""
    group = "|".join([variant_id, *sorted(samples)]).encode("utf-8")
    chance = random.Random(hmac.digest(key, b"genesis-count:" + group, "sha256"))
    up, down = (int(math.log(1 - chance.random()) / -COUNT_PRIVACY) for _ in range(2))
    return up - down


def publish_count(raw: int, blur: int, group_size: int) -> int | None:
    count = min(raw + blur, group_size)
    if count < COUNT_STEP:
        return None
    return COUNT_STEP * round(count / COUNT_STEP)


def percentile(xs: list[float], p: float) -> float:
    if not xs:
        return 0.0
    ys = sorted(xs)
    i = min(len(ys) - 1, max(0, round(p / 100 * (len(ys) - 1))))
    return ys[i]
