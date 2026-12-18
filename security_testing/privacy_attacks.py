"""Privacy-specific attacks and leakage metrics (research PDF gap 04 / 06)."""

import math
from datetime import datetime, timedelta, timezone

from security_testing import lab
from security_testing.lab import CANCER, VARIANT, ok

from app.core import config
from app.db.database import get_connection
from app.services import consent_service as consent
from app.services import question_service


def listed_variants(limit: int = 20) -> list[str]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT variant_id FROM variants ORDER BY variant_id LIMIT %s", (limit,)
        ).fetchall()
    return [row["variant_id"] for row in rows]


def _carrier_bits(truths: list[bool], guesses: list[bool]) -> float:
    """How many bits better than chance the attacker did on yes/no calls."""
    if not truths:
        return 0.0
    right = sum(g == t for g, t in zip(guesses, truths))
    p = min(0.999, max(0.001, right / len(truths)))
    return max(0.0, 1 - (-p * math.log2(p) - (1 - p) * math.log2(1 - p)))


def unprotected_beacon(limit: int = 12) -> dict:
    """Baseline: read genotypes straight from the vault (no budget)."""
    person = lab.participant()
    variants = listed_variants(limit)
    guesses = [lab.truth(person.account["participant_id"], variant) for variant in variants]
    return {"name": "unprotected", "queries": len(guesses), "bits_per_query": 1.0,
            "utility_ok": True, "blocked_over_budget": 0, "answers": guesses}


def portuguese_style_insider(limit: int = 12) -> dict:
    """Approved insider with no remaining budget (Portuguese Beacon RIP does not bind insiders)."""
    asker = lab.researcher()
    project = lab.project(asker)
    person = lab.participant()
    lab.agree(person)
    variants = listed_variants(limit)

    class Endless:
        def consume(self, **_):
            return {"limit": 10**9, "used": 0, "remaining": 10**9}

        def consume_with_familial_exposure(self, **kw):
            return self.consume(**kw)

        def get_status(self, **_):
            return {"limit": 10**9, "used": 0, "remaining": 10**9}

    original = question_service.person_budget
    question_service.person_budget.cache_clear()
    question_service.person_budget = lambda: Endless()
    try:
        answers, truths = [], []
        for variant in variants:
            reply = lab.ask(asker, project, person, variant=variant)
            answers.append(ok(reply)["result"])
            truths.append(lab.truth(person.account["participant_id"], variant))
    finally:
        question_service.person_budget = original
        question_service.person_budget.cache_clear()
    return {"name": "portuguese-insider", "queries": len(answers),
            "bits_per_query": _carrier_bits(truths, answers),
            "utility_ok": True, "blocked_over_budget": 0,
            "correct": sum(a == t for a, t in zip(answers, truths))}


def genesis_budget_beacon() -> dict:
    """GENESIS: legitimate queries succeed up to the public cap; extras are refused."""
    asker = lab.researcher()
    project = lab.project(asker)
    person = lab.participant()
    lab.agree(person)
    answers, truths = [], []
    extra_blocked = 0
    for _ in range(config.QUESTIONS_PER_PERSON + 5):
        reply = lab.ask(asker, project, person, variant=VARIANT)
        if reply.status_code == 200:
            answers.append(reply.json()["result"])
            truths.append(lab.truth(person.account["participant_id"]))
        else:
            extra_blocked += 1
    return {
        "name": "genesis",
        "queries": len(answers),
        "utility_ok": len(answers) == config.QUESTIONS_PER_PERSON,
        "blocked_over_budget": extra_blocked,
        "bits_per_query": _carrier_bits(truths, answers),
        "correct": sum(a == t for a, t in zip(answers, truths)),
    }


def collusion_without_link() -> dict:
    """Two unlinked owners, two projects: two pools until the lifetime cap."""
    person = lab.participant()
    lab.agree(person)
    a, b = lab.researcher("pool-a"), lab.researcher("pool-b")
    pa, pb = lab.project(a), lab.project(b)
    first = sum(1 for _ in range(config.QUESTIONS_PER_PERSON) if lab.ask(a, pa, person).status_code == 200)
    second = sum(1 for _ in range(config.QUESTIONS_PER_PERSON) if lab.ask(b, pb, person).status_code == 200)
    return {"unlinked_answers": first + second, "first": first, "second": second}


def collusion_with_link() -> dict:
    """Same two humans linked via mock ORCID: the second login spends the first pool."""
    person = lab.participant()
    lab.agree(person)
    a, b = lab.researcher("linked-a"), lab.researcher("linked-b")
    subject = f"acct:orcid.org/{__import__('uuid').uuid4().hex[:8]}"
    token_a = ok(a.post("/identity/challenge", {"provider": "orcid"}))["token"]
    ok(a.post("/identity/link", {"provider": "orcid", "provider_subject": subject, "token": token_a}))
    token_b = ok(b.post("/identity/challenge", {"provider": "orcid"}))["token"]
    ok(b.post("/identity/link", {"provider": "orcid", "provider_subject": subject, "token": token_b}))
    pa, pb = lab.project(a), lab.project(b)
    first = sum(1 for _ in range(config.QUESTIONS_PER_PERSON) if lab.ask(a, pa, person).status_code == 200)
    second = sum(1 for _ in range(config.QUESTIONS_PER_PERSON) if lab.ask(b, pb, person).status_code == 200)
    return {"linked_answers": first + second, "first": first, "second": second}


def kinship_slows_relative() -> dict:
    """Asking about A spends a Mendel-weighted unit of B's budget."""
    with get_connection() as conn:
        pair = conn.execute(
            "SELECT participant_id, relative_id FROM family_relationships WHERE relationship = 'parent-child' LIMIT 1"
        ).fetchone()
    if not pair:
        return {"skipped": True}
    asker = lab.researcher()
    project = lab.project(asker)
    until = datetime.now(timezone.utc) + timedelta(days=30)
    with get_connection() as conn:
        for pid in (pair["participant_id"], pair["relative_id"]):
            if not conn.execute(
                "SELECT 1 FROM consent_policies WHERE subject_id = %s AND status = 'ACTIVE'", (pid,)
            ).fetchone():
                consent.give(conn, pid, CANCER, until, actor="privacy-test")
    used_before = question_service.used_about(pair["relative_id"], project, CANCER)
    ok(lab.ask(asker, project, pair["participant_id"]))
    used_after = question_service.used_about(pair["relative_id"], project, CANCER)
    return {"relative_used_before": used_before, "relative_used_after": used_after,
            "slowed": used_after > used_before}
