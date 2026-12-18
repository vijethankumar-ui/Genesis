"""Short-lived query capabilities bound to a consent version.

Stop-sharing increments the epoch and revokes every jti for that person and purpose
before the vault is allowed to open.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.core import config


def epoch(conn, subject_id: str, purpose: str) -> int:
    conn.execute(
        "INSERT INTO consent_epochs (subject_id, purpose, version) VALUES (%s, %s, 1) ON CONFLICT DO NOTHING",
        (subject_id, purpose),
    )
    return conn.execute(
        "SELECT version FROM consent_epochs WHERE subject_id = %s AND purpose = %s",
        (subject_id, purpose),
    ).fetchone()["version"]


def bump_and_revoke(conn, subject_id: str, purpose: str) -> int:
    version = epoch(conn, subject_id, purpose) + 1
    conn.execute(
        "UPDATE consent_epochs SET version = %s WHERE subject_id = %s AND purpose = %s",
        (version, subject_id, purpose),
    )
    conn.execute(
        """
        UPDATE query_capabilities SET revoked_at = CURRENT_TIMESTAMP
        WHERE subject_id = %s AND purpose = %s AND revoked_at IS NULL
        """,
        (subject_id, purpose),
    )
    return version


def ensure(conn, account_id, subject_id: str, purpose: str, budget_pool_id: str) -> dict:
    version = epoch(conn, subject_id, purpose)
    row = conn.execute(
        """
        SELECT * FROM query_capabilities
        WHERE account_id = %s AND subject_id = %s AND purpose = %s
          AND revoked_at IS NULL AND expires_at > CURRENT_TIMESTAMP
          AND consent_version = %s
        ORDER BY expires_at DESC LIMIT 1
        """,
        (account_id, subject_id, purpose, version),
    ).fetchone()
    if row:
        return row
    jti = uuid4().hex
    expires = datetime.now(timezone.utc) + timedelta(minutes=config.SESSION_IDLE_MINUTES)
    return conn.execute(
        """
        INSERT INTO query_capabilities
            (jti, account_id, subject_id, purpose, budget_pool_id, consent_version, expires_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (jti, account_id, subject_id, purpose, budget_pool_id, version, expires),
    ).fetchone()


def get(conn, jti: str) -> dict:
    row = conn.execute("SELECT * FROM query_capabilities WHERE jti = %s", (jti,)).fetchone()
    if row is None:
        raise PermissionError("This query token was cancelled.")
    return row


def assert_live(conn, capability: dict, subject_id: str, purpose: str) -> None:
    """Refuse a token that was revoked or whose consent version is stale."""
    current = epoch(conn, subject_id, purpose)
    row = conn.execute("SELECT revoked_at, consent_version FROM query_capabilities WHERE jti = %s",
                       (capability["jti"],)).fetchone()
    if row is None or row["revoked_at"] is not None or row["consent_version"] != current:
        raise PermissionError("This query token was cancelled.")
