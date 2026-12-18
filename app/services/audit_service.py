"""The audit log: every decision and change, in a chain of hashes.

Each entry's hash covers everything in it plus the hash before it, so editing,
removing or reordering an old entry breaks the chain from there on. Someone who
can rewrite the whole table could still recompute every hash: to catch that,
keep a copy of the latest hash somewhere else.
"""

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from app.core import config

AUDIT_ROOT = "GOVERNANCE-ROOT"
HEAD_FILE = Path(config.DATA_DIR) / "audit-head.log"
_LOCK = 7236001  # one writer at a time, so two events can't follow the same one


def _event_hash(event: dict) -> str:
    covered = ("timestamp", "actor_id", "action", "subject_id", "decision", "reason", "details", "previous_hash")
    text = json.dumps({name: event[name] for name in covered}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def record(conn, action: str, *, actor=None, subject=None, decision: str = "SUCCESS", reason: str = "", **details) -> None:
    """Add one event in the caller's transaction, so it is saved if and only if the change is."""
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK,))
    last = conn.execute("SELECT event_hash FROM governance_audit ORDER BY id DESC LIMIT 1").fetchone()
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "actor_id": str(actor) if actor else None,
        "action": action,
        "subject_id": str(subject) if subject else None,
        "decision": decision,
        "reason": reason,
        "details": {name: value if isinstance(value, int) else str(value) for name, value in details.items() if value is not None},
        "previous_hash": last["event_hash"] if last else AUDIT_ROOT,
    }
    digest = _event_hash(event)
    row = conn.execute(
        """
        INSERT INTO governance_audit (timestamp, actor_id, action, subject_id, decision, reason,
                                      details, previous_hash, event_hash)
        VALUES (%(timestamp)s, %(actor_id)s, %(action)s, %(subject_id)s, %(decision)s, %(reason)s,
                %(details)s, %(previous_hash)s, %(event_hash)s)
        RETURNING id
        """,
        {**event, "details": json.dumps(event["details"]), "event_hash": digest},
    ).fetchone()
    _pin_head(digest, row["id"])


def _pin_head(event_hash: str, event_id: int) -> None:
    """Overwrite the latest chain head outside the table, so a full rewrite shows."""
    try:
        HEAD_FILE.parent.mkdir(parents=True, exist_ok=True)
        line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {event_id} {event_hash}\n"
        with HEAD_FILE.open("w", encoding="utf-8") as out:
            out.write(line)
            out.flush()
            if config.AUDIT_FSYNC:
                os.fsync(out.fileno())
    except OSError:
        pass


def pinned_head() -> dict:
    if not HEAD_FILE.is_file():
        return {"pinned": False, "ok": None, "head": None}
    line = HEAD_FILE.read_text(encoding="utf-8").strip().splitlines()[-1]
    parts = line.split()
    return {"pinned": True, "ok": True, "head": parts[-1], "at": parts[0], "id": int(parts[1]) if len(parts) > 2 else None}


def verify(conn) -> dict:
    """Recompute every hash. ``broken_at`` is the first entry that doesn't add up."""
    previous, checked = AUDIT_ROOT, 0
    with conn.cursor(name="audit_check") as rows:  # read in batches, not all at once
        for event in rows.execute("SELECT * FROM governance_audit ORDER BY id"):
            if event["previous_hash"] != previous or event["event_hash"] != _event_hash(event):
                return {"ok": False, "checked": checked, "broken_at": event["id"]}
            previous, checked = event["event_hash"], checked + 1
    pin = pinned_head()
    pin_ok = True
    if pin["pinned"] and pin["head"] and checked:
        pin_ok = pin["head"] == previous
    return {"ok": True, "checked": checked, "broken_at": None, "pin": pin, "pin_matches_chain": pin_ok}
