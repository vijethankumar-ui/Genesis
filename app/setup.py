"""Set GENESIS up on this computer:  python -m app.setup

Creates the secret keys, the database, the first admin and, unless told not to,
loads the real genome data. Run it again at any time: it only adds what is missing.
"""

import argparse
import os
import secrets
import sys
import time
import urllib.request
from uuid import uuid4

from app.core import config, security
from app.db.database import create_database, get_connection
from app.services import audit_service as audit
from app.services import dataset_service as dataset
from app.services import question_service

SIGN_IN_FILE = config.DATA_DIR / "sign-in.txt"


def prepare_secrets() -> None:
    from genesis_plugin.crypto_vault.keys import generate_dev_keys

    config.KEY_DIR.mkdir(parents=True, exist_ok=True)
    if not (config.KEY_DIR / "master.key").exists():
        generate_dev_keys(config.KEY_DIR)
        print(f"Made new vault keys in {config.KEY_DIR}. Without them the vault can't be opened, so back them up.")
    if not config.JWT_SECRET_KEY:
        config.JWT_SECRET_KEY = secrets.token_hex(32)
        os.environ["JWT_SECRET_KEY"] = config.JWT_SECRET_KEY
        env_path = config.ROOT / ".env"
        try:
            with env_path.open("a", encoding="utf-8") as env:
                env.write(f"\nJWT_SECRET_KEY={config.JWT_SECRET_KEY}\n")
            print("Added a new JWT_SECRET_KEY to .env.")
        except OSError:
            print("JWT_SECRET_KEY is set for this process. Set it as an environment variable so it survives a restart.")


def add_account(conn, role: str, name: str, email: str, **extra) -> str | None:
    """Create an approved account and return its password, or None if it already exists."""
    if conn.execute("SELECT 1 FROM accounts WHERE email = %s", (email,)).fetchone():
        return None
    password, account_id = security.new_code().lower(), uuid4()
    conn.execute(
        """
        INSERT INTO accounts (account_id, email, name, role, status, organisation, participant_id, password_hash)
        VALUES (%s, %s, %s, %s, 'ACTIVE', %s, %s, %s)
        """,
        (account_id, email, name, role, extra.get("organisation"), extra.get("participant_id"), security.hash_password(password)),
    )
    audit.record(conn, "ACCOUNT_CREATED", actor="setup", subject=account_id, role=role)
    if role == "researcher":
        from app.services import identity_service as identity
        identity.ensure_account(conn, account_id)
    with SIGN_IN_FILE.open("a", encoding="utf-8") as out:
        out.write(f"{role:12} {email:28} {password}\n")
    return password


DEMO_ACCOUNTS = (
    ("admin", "Admin", "admin@example.com", {}),
    ("researcher", "Maya Rao", "researcher@example.com", {"organisation": "Riverside Kidney Study"}),
    ("participant", "Sam Okafor", "participant@example.com", {}),
)


def restore_demo_sign_in(conn) -> None:
    """On hosts without a disk, sign-in.txt disappears while the accounts stay in Postgres."""
    have = set()
    if SIGN_IN_FILE.is_file():
        for line in SIGN_IN_FILE.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) >= 3:
                have.add(parts[1].lower())
    needed = []
    for role, _name, email, _extra in DEMO_ACCOUNTS:
        if conn.execute("SELECT 1 FROM accounts WHERE email = %s", (email,)).fetchone():
            needed.append((role, email))
    if needed and have.issuperset(email for _role, email in needed):
        return
    SIGN_IN_FILE.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for role, email in needed:
        row = conn.execute("SELECT account_id FROM accounts WHERE email = %s", (email,)).fetchone()
        password = security.new_code().lower()
        conn.execute(
            "UPDATE accounts SET password_hash = %s, failed_logins = 0, locked_until = NULL WHERE account_id = %s",
            (security.hash_password(password), row["account_id"]),
        )
        lines.append(f"{role:12} {email:28} {password}\n")
    if lines:
        SIGN_IN_FILE.write_text("".join(lines), encoding="utf-8")
        print("Wrote demo sign-in file (passwords are not logged).")


def add_example_people(conn) -> None:
    """One researcher with an approved project, and one participant, to try things with."""
    add_account(conn, "researcher", "Maya Rao", "researcher@example.com", organisation="Riverside Kidney Study")
    owner = conn.execute("SELECT account_id FROM accounts WHERE email = 'researcher@example.com'").fetchone()
    if owner and not conn.execute("SELECT 1 FROM projects WHERE owner_id = %s", (owner["account_id"],)).fetchone():
        project_id = uuid4()
        conn.execute(
            "INSERT INTO projects (project_id, title, summary, purpose, owner_id, status) VALUES (%s, %s, %s, 'organ_health', %s, 'APPROVED')",
            (project_id, "Kidney health in later life",
             "Are people who carry the two APOL1 changes more likely to need kidney care?", owner["account_id"]),
        )
        conn.execute("INSERT INTO project_members VALUES (%s, %s)", (project_id, owner["account_id"]))
        audit.record(conn, "PROJECT_APPROVED", actor="setup", subject=project_id, reason="Example project.")
    if conn.execute("SELECT 1 FROM accounts WHERE email = %s", ("participant@example.com",)).fetchone():
        return
    place = conn.execute(
        """
        SELECT participant_id FROM participants
        WHERE participant_id NOT IN (SELECT participant_id FROM accounts WHERE participant_id IS NOT NULL)
        ORDER BY participant_id DESC LIMIT 1
        """
    ).fetchone()
    if place:
        add_account(conn, "participant", "Sam Okafor", "participant@example.com", participant_id=place["participant_id"])


def vault_has_files() -> bool:
    records = config.DATA_DIR / "vault" / "records"
    return records.is_dir() and any(records.iterdir())


def get_dataset():
    if os.getenv("GENESIS_MINI_DATA") == "1":
        path = config.ROOT / "fixtures" / "demo.vcf.gz"
        if not path.is_file():
            sys.exit("GENESIS_MINI_DATA is set but fixtures/demo.vcf.gz is missing.")
        print("Using the small bundled demo VCF (free-hosting mode).")
        return path
    path = config.RAW_DIR / dataset.VCF_NAME
    if not path.exists():
        print(f"Downloading the 1000 Genomes data for chromosome 22 (214 MB) from\n  {dataset.VCF_URL}")
        config.RAW_DIR.mkdir(parents=True, exist_ok=True)
        unfinished = path.with_suffix(".part")
        urllib.request.urlretrieve(dataset.VCF_URL, unfinished)
        unfinished.rename(path)
    if path.stat().st_size != dataset.VCF_BYTES:
        sys.exit(f"{path} isn't the right size, so it may be incomplete. Delete it and run this again.")
    return path


def seed_kinship(conn) -> None:
    """Documented synthetic parent-child and sibling pairs (Mendel weight 0.5)."""
    if conn.execute("SELECT 1 FROM family_relationships LIMIT 1").fetchone():
        return
    ids = [row["participant_id"] for row in conn.execute(
        "SELECT participant_id FROM participants ORDER BY participant_id").fetchall()]
    # Pair enrolled (simulated) people only, so live joiners are not pre-charged.
    ids = ids[: len(ids) // 2]
    for i in range(0, min(len(ids) - 1, 40), 2):
        conn.execute(
            """
            INSERT INTO family_relationships (participant_id, relative_id, relationship, weight)
            VALUES (%s, %s, 'parent-child', 0.5)
            ON CONFLICT DO NOTHING
            """,
            (ids[i], ids[i + 1]),
        )
    for i in range(1, min(len(ids) - 1, 21), 4):
        conn.execute(
            """
            INSERT INTO family_relationships (participant_id, relative_id, relationship, weight)
            VALUES (%s, %s, 'sibling', 0.5)
            ON CONFLICT DO NOTHING
            """,
            (ids[i], ids[i + 1]),
        )


def wait_for_database(tries: int = 30) -> None:
    last = None
    for _ in range(tries):
        try:
            create_database()
            return
        except Exception as exc:
            last = exc
            time.sleep(2)
    raise RuntimeError("PostgreSQL did not become ready.") from last


def variants_loaded() -> bool:
    with get_connection() as conn:
        return conn.execute("SELECT 1 FROM variants LIMIT 1").fetchone() is not None


def run(*, admin: str = "admin@example.com", variants: int = 5000, examples: bool = False) -> None:
    if not config.DATABASE_URL and not config.DB_PASSWORD:
        sys.exit("Copy .env.example to .env and fill in DB_PASSWORD first.")
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    prepare_secrets()
    wait_for_database()
    print("Database is ready.")

    refill = not vault_has_files()
    if variants and (not variants_loaded() or refill):
        path = get_dataset()
        print("Loading variants into the encrypted vault.")
        with get_connection() as conn:
            added = dataset.load(conn, question_service.vault(), path, variants, refill_files=refill)
        print(f"Added {added} variants.")

    with get_connection() as conn:
        seed_kinship(conn)

    with get_connection() as conn:
        created = add_account(conn, "admin", "Admin", admin.lower())
        if examples:
            add_example_people(conn)
            restore_demo_sign_in(conn)
    if created:
        print(f"Sign-in details are in {SIGN_IN_FILE}. Change the passwords, then delete that file.")


def ensure_ready() -> None:
    """First boot on a host: keys, schema, genomes, and demo accounts. Safe to run again."""
    n = int(os.getenv("GENESIS_VARIANTS", "5000"))
    run(examples=True, variants=n)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.setup", description=__doc__)
    parser.add_argument("--admin", default="admin@example.com", help="email for the first admin account")
    parser.add_argument("--variants", type=int, default=5000, help="how many variants to load (0 for none)")
    parser.add_argument("--examples", action="store_true", help="also add an example researcher, project and participant")
    args = parser.parse_args()
    run(admin=args.admin, variants=args.variants, examples=args.examples)
    print("Start GENESIS with:  python -m app")


if __name__ == "__main__":
    main()
