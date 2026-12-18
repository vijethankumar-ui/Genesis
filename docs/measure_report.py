"""T14: single-source performance JSON.

  py -3.12 docs/measure_report.py
  py -3.12 docs/measure_report.py --no-fsync
"""

from __future__ import annotations

import argparse
import os
import platform
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_parser = argparse.ArgumentParser()
_parser.add_argument("--no-fsync", action="store_true")
_parser.add_argument("--n", type=int, default=200)
_parser.add_argument("--warmup", type=int, default=20)
_args, _ = _parser.parse_known_args()
os.environ["GENESIS_AUDIT_FSYNC"] = "0" if _args.no_fsync else "1"

from security_testing import lab  # noqa: E402
from security_testing.lab import ok  # noqa: E402
from security_testing import privacy_attacks as privacy  # noqa: E402

from app.core import config  # noqa: E402
from app.db.database import get_connection  # noqa: E402
from app.services import audit_service as audit  # noqa: E402
from app.services import capability_service as capabilities  # noqa: E402
from app.services import consent_service as consent  # noqa: E402
from app.services import identity_service as identity  # noqa: E402
from app.services import question_service  # noqa: E402

SEEDS = (20261218, 20261219, 20261220)


def _git() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _ram_gb() -> float | None:
    try:
        import ctypes
        class M(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = M()
        m.dwLength = ctypes.sizeof(M)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return round(m.ullTotalPhys / 1024**3, 2)
    except Exception:
        return None


def _pct(xs: list[float], p: float) -> float:
    ys = sorted(xs)
    i = min(len(ys) - 1, max(0, round(p / 100 * (len(ys) - 1))))
    return ys[i] * 1000


def _ms(times: list[float]) -> dict:
    return {
        "n": len(times),
        "median_ms": round(statistics.median(times) * 1000, 3),
        "p95_ms": round(_pct(times, 95), 3),
        "p99_ms": round(_pct(times, 99), 3),
        "mean_ms": round(statistics.mean(times) * 1000, 3),
    }


def _time(fn, n: int, warmup: int) -> list[float]:
    for _ in range(warmup):
        fn()
    out = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn()
        out.append(time.perf_counter() - t0)
    return out


def _people(n: int):
    people = []
    for _ in range(n):
        person = lab.participant()
        lab.agree(person)
        people.append(person)
    return people


def measure(n: int, warmup: int) -> dict:
    lab.build()
    env = {
        "python": sys.version.replace("\n", " "),
        "os": platform.platform(),
        "cpu": platform.processor(),
        "ram_gb": _ram_gb(),
        "commit": _git(),
        "GENESIS_AUDIT_FSYNC": os.environ.get("GENESIS_AUDIT_FSYNC"),
        "config.AUDIT_FSYNC": config.AUDIT_FSYNC,
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "lab": "genesis_test",
        "n": n,
        "warmup": warmup,
        "seeds": list(SEEDS),
    }
    asker = lab.researcher()
    people = _people(max(8, n // 10 + 2))
    project = lab.project(asker)
    idx = {"i": 0}

    def e2e():
        person = people[idx["i"] % len(people)]
        idx["i"] += 1
        return lab.ask(asker, project, person)

    # Warm authorized path (may consume budget on early people).
    for _ in range(min(warmup, 5)):
        e2e()

    stages = {}
    stages["vault_open"] = _ms(_time(lambda: question_service.vault().get_variant_records(lab.VARIANT), n, warmup))

    pid = people[0].account["participant_id"]
    stages["consent_check"] = _ms(_time(lambda: _consent(pid, asker.account["account_id"]), n, warmup))
    with get_connection() as conn:
        proj = conn.execute("SELECT * FROM projects WHERE project_id::text = %s", (project,)).fetchone()
        pool = identity.pool_for_project(conn, proj)
        token = capabilities.ensure(conn, asker.account["account_id"], pid, lab.CANCER, pool)
    stages["revocation_check"] = _ms(_time(lambda: _live(token, pid), n, warmup))
    stages["identity_pool"] = _ms(_time(lambda: _pool(proj), n, warmup))
    stages["audit_append"] = _ms(_time(lambda: _audit(), n, warmup))

    dummy = lab.participant()
    lab.agree(dummy)
    scope = question_service.person_scope(dummy.account["participant_id"], {**proj, "purpose": lab.CANCER})
    stages["budget_kinship"] = _ms(_time(
        lambda: _budget(scope), min(n, 8), 2))

    e2e_people = _people(22)
    e2e_project = lab.project(asker)
    conc = {}
    for workers in (1, 8, 32):
        conc[str(workers)] = _concurrency(asker, e2e_project, e2e_people, workers, n)
    stages["authorized_query_by_concurrency"] = conc

    revokes = []
    for _ in range(min(30, n)):
        p = lab.participant()
        lab.agree(p)
        a = lab.researcher()
        pr = lab.project(a)
        first = ok(lab.ask(a, pr, p))
        t0 = time.perf_counter()
        policy = next(row["policy_id"] for row in ok(p.get("/consents"))["purposes"] if row["policy_id"])
        ok(p.post(f"/consents/{policy}/revoke"))
        reply = lab.ask(a, pr, p, capability_jti=first["capability"])
        revokes.append(time.perf_counter() - t0)
        assert reply.status_code == 403
    stages["revocation_propagation"] = _ms(revokes)

    randomized = []
    for seed in SEEDS:
        randomized.append({
            "seed": seed,
            "genesis_cap": privacy.genesis_budget_beacon(),
            "collusion_unlinked": privacy.collusion_without_link(),
            "collusion_linked": privacy.collusion_with_link(),
        })
    drain = [r["collusion_unlinked"]["unlinked_answers"] for r in randomized]
    linked = [r["collusion_linked"]["linked_answers"] for r in randomized]
    attacker_stats = {
        "unlinked_answers_mean": statistics.mean(drain),
        "unlinked_answers_variance": statistics.pvariance(drain) if len(drain) > 1 else 0.0,
        "linked_answers_mean": statistics.mean(linked),
        "linked_answers_variance": statistics.pvariance(linked) if len(linked) > 1 else 0.0,
        "runs": randomized,
        "note": "Lab identities are UUID-based; remaining randomness is dataset draws inside lab.build (once per process).",
    }

    with get_connection() as conn:
        verify = audit.verify(conn)

    return {
        "experiment_id": "T14",
        "env": env,
        "stages": stages,
        "randomized_attackers": attacker_stats,
        "audit_verify": verify,
        "baselines_from_privacy_attacks": {
            "unprotected": {k: v for k, v in privacy.unprotected_beacon(12).items() if k != "answers"},
            "genesis": privacy.genesis_budget_beacon(),
        },
    }


def _consent(pid, actor):
    with get_connection() as conn:
        consent.authorize(conn, pid, lab.CANCER, actor=actor)


def _live(token, pid):
    with get_connection() as conn:
        capabilities.assert_live(conn, token, pid, lab.CANCER)


def _pool(proj):
    with get_connection() as conn:
        identity.pool_for_project(conn, proj)


def _audit():
    with get_connection() as conn:
        audit.record(conn, "REPORT_PROBE", actor="measure", subject="probe")


def _budget(scope):
    try:
        question_service.person_budget().consume_with_familial_exposure(**scope, familial_exposure=True)
    except PermissionError:
        pass


def _concurrency(asker, project, people, workers: int, n: int) -> dict:
    cursor = {"i": 0}

    def one(_):
        person = people[cursor["i"] % len(people)]
        cursor["i"] += 1
        t0 = time.perf_counter()
        reply = lab.ask(asker, project, person)
        return time.perf_counter() - t0, reply.status_code

    t0 = time.perf_counter()
    with ThreadPoolExecutor(workers) as pool:
        pairs = list(pool.map(one, range(n)))
    wall = time.perf_counter() - t0
    times = [dt for dt, _ in pairs]
    codes = [c for _, c in pairs]
    ok_times = [dt for dt, c in pairs if c == 200]
    return {
        "workers": workers,
        "attempts": n,
        "elapsed_s": round(wall, 4),
        "throughput_rps": round(n / wall, 3),
        "http_200": codes.count(200),
        "http_429": codes.count(429),
        "all": _ms(times),
        "authorized_only": _ms(ok_times) if ok_times else None,
    }


def main() -> None:
    payload = measure(_args.n, _args.warmup)
    path = ROOT / "docs" / "report_measurements.json"
    import json
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    env = payload["env"]
    print("commit", env["commit"], "AUDIT_FSYNC", env["GENESIS_AUDIT_FSYNC"])
    print("vault", payload["stages"]["vault_open"])
    print("conc", {k: v["all"]["median_ms"] for k, v in payload["stages"]["authorized_query_by_concurrency"].items()})
    print("wrote", path)


if __name__ == "__main__":
    main()
