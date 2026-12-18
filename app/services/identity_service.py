"""Link researcher logins (mock ORCID, Google, institution) to one canonical budget pool.

The 10-question cap is public. Defence is that two logins for the same human share
one pool, not that the number is secret.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt

from app.core import config
from app.services import audit_service as audit

PROVIDERS = ("orcid", "google", "institution")
POOL_PROJECT = "identity-pool"


def ensure_account(conn, account_id) -> str:
    """Every researcher account is a canonical subject until it is linked to another."""
    account_id = str(account_id)
    row = conn.execute("SELECT canonical_id FROM identity_accounts WHERE account_id = %s", (account_id,)).fetchone()
    if row:
        return row["canonical_id"]
    canonical_id = f"sub:{account_id}"
    conn.execute("INSERT INTO identity_subjects (canonical_id) VALUES (%s) ON CONFLICT DO NOTHING", (canonical_id,))
    conn.execute("INSERT INTO identity_accounts (account_id, canonical_id) VALUES (%s, %s)", (account_id, canonical_id))
    return canonical_id


def pool_for_account(conn, account_id) -> str:
    return ensure_account(conn, account_id)


def pool_for_project(conn, project: dict) -> str:
    """Everyone on the project spends the owner's identity pool."""
    return ensure_account(conn, project["owner_id"])


def issue_link_token(account_id, provider: str) -> str:
    if provider not in PROVIDERS:
        raise ValueError("Unknown identity provider.")
    return jwt.encode(
        {"typ": "identity-link", "sub": str(account_id), "provider": provider,
         "nonce": uuid4().hex, "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        config.JWT_SECRET_KEY, algorithm="HS256",
    )


def _decode_link_token(token: str) -> dict:
    claims = jwt.decode(token, config.JWT_SECRET_KEY, algorithms=["HS256"], options={"require": ["exp", "sub", "provider"]})
    if claims.get("typ") != "identity-link":
        raise ValueError("wrong token")
    return claims


def link(conn, account_id, provider: str, provider_subject: str, token: str | None = None) -> dict:
    """Bind this account to a provider subject. Same subject on two accounts merges pools."""
    if provider not in PROVIDERS:
        raise ValueError("Unknown identity provider.")
    subject = provider_subject.strip()
    if not subject:
        raise ValueError("Provider subject is empty.")
    if token:
        claims = _decode_link_token(token)
        if claims["sub"] != str(account_id) or claims["provider"] != provider:
            raise ValueError("That linking token is not for this sign-in.")
    mine = ensure_account(conn, account_id)
    existing = conn.execute(
        "SELECT canonical_id FROM identity_providers WHERE provider = %s AND provider_subject = %s",
        (provider, subject),
    ).fetchone()
    if existing and existing["canonical_id"] != mine:
        kept = existing["canonical_id"]
        _merge(conn, kept, mine)
        mine = kept
    conn.execute(
        """
        INSERT INTO identity_providers (provider, provider_subject, canonical_id)
        VALUES (%s, %s, %s)
        ON CONFLICT (provider, provider_subject) DO UPDATE SET canonical_id = EXCLUDED.canonical_id
        """,
        (provider, subject, mine),
    )
    audit.record(conn, "IDENTITY_LINKED", actor=account_id, subject=mine, provider=provider)
    return {"canonical_id": mine, "provider": provider}


def _merge(conn, kept: str, absorbed: str) -> None:
    if kept == absorbed:
        return
    conn.execute("UPDATE identity_accounts SET canonical_id = %s WHERE canonical_id = %s", (kept, absorbed))
    conn.execute("UPDATE identity_providers SET canonical_id = %s WHERE canonical_id = %s", (kept, absorbed))
    conn.execute(
        """
        UPDATE disclosure_budgets AS d SET requester_id = %s
        WHERE requester_id = %s
          AND NOT EXISTS (
            SELECT 1 FROM disclosure_budgets e
            WHERE e.participant_id = d.participant_id AND e.requester_id = %s
              AND e.project_id = d.project_id AND e.purpose = d.purpose AND e.consent_id = d.consent_id
          )
        """,
        (kept, absorbed, kept),
    )
    conn.execute(
        """
        UPDATE disclosure_budgets AS kept SET used = kept.used + absorbed.used
        FROM disclosure_budgets AS absorbed
        WHERE absorbed.requester_id = %s AND kept.requester_id = %s
          AND kept.participant_id = absorbed.participant_id AND kept.project_id = absorbed.project_id
          AND kept.purpose = absorbed.purpose AND kept.consent_id = absorbed.consent_id
        """,
        (absorbed, kept),
    )
    conn.execute("DELETE FROM disclosure_budgets WHERE requester_id = %s", (absorbed,))
    conn.execute("DELETE FROM identity_subjects WHERE canonical_id = %s", (absorbed,))


def links_for(conn, account_id) -> list[dict]:
    canonical = ensure_account(conn, account_id)
    rows = conn.execute(
        "SELECT provider, provider_subject FROM identity_providers WHERE canonical_id = %s ORDER BY provider",
        (canonical,),
    ).fetchall()
    return {"canonical_id": canonical, "providers": rows}
