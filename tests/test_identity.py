"""Canonical identity pools, capability revocation, and kinship charging."""

from datetime import datetime, timedelta, timezone

from security_testing import lab
from security_testing.lab import CANCER, ok

from app.core import config
from app.db.database import get_connection
from app.services import capability_service as capabilities
from app.services import consent_service as consent
from app.services import audit_service as audit
from app.services import question_service


def test_providers_and_me_are_visible_to_a_researcher():
    person = lab.researcher()
    names = {row["id"] for row in ok(person.get("/identity/providers"))}
    assert names == {"orcid", "google", "institution"}
    me = ok(person.get("/identity/me"))
    assert me["canonical_id"].startswith("sub:") and me["providers"] == []


def test_linking_the_same_orcid_merges_budget_pools():
    person = lab.participant()
    lab.agree(person)
    a, b = lab.researcher("a"), lab.researcher("b")
    token = ok(a.post("/identity/challenge", {"provider": "orcid"}))["token"]
    ok(a.post("/identity/link", {"provider": "orcid", "provider_subject": "orcid-shared", "token": token}))
    token = ok(b.post("/identity/challenge", {"provider": "orcid"}))["token"]
    linked = ok(b.post("/identity/link", {"provider": "orcid", "provider_subject": "orcid-shared", "token": token}))
    pa, pb = lab.project(a), lab.project(b)
    for _ in range(config.QUESTIONS_PER_PERSON):
        ok(lab.ask(a, pa, person))
    refused = lab.ask(b, pb, person)
    assert refused.status_code == 429
    assert linked["canonical_id"] == ok(a.get("/identity/me"))["canonical_id"]


def test_a_link_token_is_bound_to_one_account_and_provider():
    a, b = lab.researcher("tok-a"), lab.researcher("tok-b")
    token = ok(a.post("/identity/challenge", {"provider": "google"}))["token"]
    stolen = b.post("/identity/link", {"provider": "google", "provider_subject": "g-1", "token": token})
    assert stolen.status_code == 400
    wrong = a.post("/identity/link", {"provider": "orcid", "provider_subject": "g-1", "token": token})
    assert wrong.status_code == 400


def test_withdrawing_consent_cancels_the_issued_query_token():
    asker, person = lab.researcher(), lab.participant()
    lab.agree(person)
    project = lab.project(asker)
    first = ok(lab.ask(asker, project, person))
    jti = first["capability"]
    policy = next(row["policy_id"] for row in ok(person.get("/consents"))["purposes"] if row["policy_id"])
    ok(person.post(f"/consents/{policy}/revoke"))
    replay = lab.ask(asker, project, person, capability_jti=jti)
    assert replay.status_code == 403
    assert replay.json()["stopped_at"] in ("consent",)
    with get_connection() as conn:
        row = conn.execute("SELECT revoked_at FROM query_capabilities WHERE jti = %s", (jti,)).fetchone()
    assert row["revoked_at"] is not None


def test_a_stale_capability_is_refused_even_if_consent_is_still_live():
    asker, person = lab.researcher(), lab.participant()
    lab.agree(person)
    project = lab.project(asker)
    first = ok(lab.ask(asker, project, person))
    with get_connection() as conn:
        capabilities.bump_and_revoke(conn, person.account["participant_id"], CANCER)
    replay = lab.ask(asker, project, person, capability_jti=first["capability"])
    assert (replay.status_code, replay.json()["stopped_at"]) == (403, "consent")
    # A new session token can still be minted while consent is live.
    ok(lab.ask(asker, project, person))


def test_querying_a_relative_charges_the_kinship_budget():
    with get_connection() as conn:
        pair = conn.execute(
            "SELECT participant_id, relative_id FROM family_relationships LIMIT 1"
        ).fetchone()
    assert pair
    asker = lab.researcher()
    project = lab.project(asker)
    until = datetime.now(timezone.utc) + timedelta(days=30)
    with get_connection() as conn:
        for pid in (pair["participant_id"], pair["relative_id"]):
            consent.give(conn, pid, CANCER, until, actor="test")
    before = question_service.used_about(pair["relative_id"], project, CANCER)
    ok(lab.ask(asker, project, pair["participant_id"]))
    assert question_service.used_about(pair["relative_id"], project, CANCER) == before + 1


def test_audit_head_is_pinned_outside_the_table():
    lab.researcher()
    with get_connection() as conn:
        check = audit.verify(conn)
    assert check["ok"] and check["pin"]["pinned"] and check["pin_matches_chain"]
