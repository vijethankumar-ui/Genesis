"""Disclosure budgets in PostgreSQL, keyed by a canonical identity pool.

Limits are public (10 per identity per person, 30 per person per purpose).
Knowing the numbers does not create extra allowance.
"""

from app.core import config
from app.db.database import get_connection
from app.services import identity_service as identity


class PostgresBudget:
    def __init__(self, default_limit: int, overall_limit: int | None = None):
        self.default_limit = default_limit
        self.overall_limit = overall_limit

    def get_status(self, participant_id, requester_id, project_id, purpose, consent_id) -> dict:
        scope = (participant_id, requester_id, project_id, purpose, consent_id)
        with get_connection() as conn:
            self._ensure(conn, scope)
            return self._read(conn, scope)

    def consume(self, participant_id, requester_id, project_id, purpose, consent_id, cost: int = 1) -> dict:
        scope = (participant_id, requester_id, project_id, purpose, consent_id)
        with get_connection() as conn:
            self._ensure(conn, scope)
            if not self._charge(conn, scope, cost):
                raise PermissionError("Disclosure budget exhausted")
            return self._read(conn, scope)

    def consume_with_familial_exposure(self, participant_id, requester_id, project_id, purpose, consent_id,
                                       familial_exposure=None, cost: int = 1) -> dict:
        """Charge this person, then a Mendel-weighted charge on each listed relative."""
        scope = (participant_id, requester_id, project_id, purpose, consent_id)
        with get_connection() as conn:
            self._ensure(conn, scope)
            if not self._charge(conn, scope, cost):
                raise PermissionError("Disclosure budget exhausted")
            relatives = conn.execute(
                """
                SELECT relative_id, weight FROM family_relationships WHERE participant_id = %s
                UNION
                SELECT participant_id AS relative_id, weight FROM family_relationships WHERE relative_id = %s
                """,
                (participant_id, participant_id),
            ).fetchall()
            for relative in relatives:
                extra = max(1, round(cost * float(relative["weight"])))
                rel_scope = (relative["relative_id"], requester_id, project_id, purpose, consent_id)
                self._ensure(conn, rel_scope)
                self._charge(conn, rel_scope, extra)
            return self._read(conn, scope)

    def _ensure(self, conn, scope) -> None:
        conn.execute(
            """
            INSERT INTO disclosure_budgets
                (participant_id, requester_id, project_id, purpose, consent_id, budget_limit, used)
            VALUES (%s, %s, %s, %s, %s, %s, 0)
            ON CONFLICT DO NOTHING
            """,
            (*scope, self.default_limit),
        )

    def _read(self, conn, scope) -> dict:
        participant_id, requester_id, project_id, purpose, consent_id = scope
        row = conn.execute(
            """
            SELECT budget_limit, used FROM disclosure_budgets
            WHERE participant_id = %s AND requester_id = %s AND project_id = %s
              AND purpose = %s AND consent_id = %s
            """,
            scope,
        ).fetchone()
        used = row["used"]
        remaining = row["budget_limit"] - used
        if self.overall_limit is not None:
            total = conn.execute(
                "SELECT COALESCE(SUM(used), 0) AS n FROM disclosure_budgets WHERE consent_id = %s AND participant_id = %s",
                (consent_id, participant_id),
            ).fetchone()["n"]
            remaining = min(remaining, self.overall_limit - total)
        return {"limit": row["budget_limit"], "used": used, "remaining": max(0, remaining)}

    def _charge(self, conn, scope, cost: int) -> bool:
        participant_id, _, _, _, consent_id = scope
        overall = "TRUE"
        params = [*scope, cost]
        if self.overall_limit is not None:
            overall = """
              %s <= %s - (SELECT COALESCE(SUM(used), 0) FROM disclosure_budgets
                          WHERE consent_id = %s AND participant_id = %s)
            """
            params = [*scope, cost, cost, self.overall_limit, consent_id, participant_id]
        sql = f"""
            UPDATE disclosure_budgets
            SET used = used + %s
            WHERE participant_id = %s AND requester_id = %s AND project_id = %s
              AND purpose = %s AND consent_id = %s
              AND %s <= budget_limit - used
              AND {overall if self.overall_limit is None else overall}
        """
        if self.overall_limit is None:
            cursor = conn.execute(
                """
                UPDATE disclosure_budgets SET used = used + %s
                WHERE participant_id = %s AND requester_id = %s AND project_id = %s
                  AND purpose = %s AND consent_id = %s AND %s <= budget_limit - used
                """,
                (cost, *scope, cost),
            )
        else:
            cursor = conn.execute(
                """
                UPDATE disclosure_budgets SET used = used + %s
                WHERE participant_id = %s AND requester_id = %s AND project_id = %s
                  AND purpose = %s AND consent_id = %s
                  AND %s <= budget_limit - used
                  AND %s <= %s - (SELECT COALESCE(SUM(used), 0) FROM disclosure_budgets
                                  WHERE consent_id = %s AND participant_id = %s)
                """,
                (cost, *scope, cost, cost, self.overall_limit, consent_id, participant_id),
            )
        return cursor.rowcount == 1


def person_budget() -> PostgresBudget:
    return PostgresBudget(config.QUESTIONS_PER_PERSON, overall_limit=config.QUESTIONS_PER_PURPOSE)


def group_budget() -> PostgresBudget:
    return PostgresBudget(config.GROUP_QUESTIONS)
