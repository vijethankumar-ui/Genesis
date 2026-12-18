"""Settings, read from environment variables or the .env file next to this project."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

# PostgreSQL. Render (and similar hosts) give DATABASE_URL instead of the pieces.
DATABASE_URL = os.getenv("DATABASE_URL")
if DATABASE_URL:
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
    if "sslmode=" not in DATABASE_URL and os.getenv("RENDER"):
        DATABASE_URL += ("&" if "?" in DATABASE_URL else "?") + "sslmode=require"

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "genesis_app")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD")

# Keys, the encrypted vault, the question budgets and the raw dataset. Keep this
# outside any folder that syncs to the cloud.
DATA_DIR = Path(os.getenv("GENESIS_DATA_DIR", ROOT / "data")).resolve()
KEY_DIR = DATA_DIR / "keys"
RAW_DIR = DATA_DIR / "raw"
VAULT_INDEX_PATH = DATA_DIR / "vault" / "variant_index.db"
BUDGET_DB_PATH = DATA_DIR / "budgets" / "disclosure_budget.db"
EXPOSURE_DB_PATH = DATA_DIR / "budgets" / "familial_exposure.db"

# The vault module reads these itself.
os.environ.setdefault("GENESIS_VAULT_DIR", str(DATA_DIR / "vault"))
os.environ.setdefault("GENESIS_MASTER_KEY_FILE", str(KEY_DIR / "master.key"))
os.environ.setdefault("GENESIS_SIGNING_KEY_FILE", str(KEY_DIR / "ed25519-private.pem"))
os.environ.setdefault("GENESIS_TRUSTED_PUBLIC_KEY_FILE", str(KEY_DIR / "ed25519-public.pem"))

# Signing in
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = "HS256"
SESSION_HOURS = 8          # sign in again after this long, whatever happens
SESSION_IDLE_MINUTES = 30  # or after this long without doing anything
PROOF_SECONDS = 60         # how old a signed request may be
MAX_FAILED_LOGINS = 5
LOCK_MINUTES = 5
AUDIT_FSYNC = os.getenv("GENESIS_AUDIT_FSYNC", "1").lower() not in ("0", "false", "no")

def _host_from_url(value: str) -> str:
    return value.replace("https://", "").replace("http://", "").split("/")[0].strip()


def allowed_hosts() -> list[str]:
    """Names this server answers to. Render and Vercel fill these in from their own env."""
    hosts = [h.strip() for h in os.getenv("GENESIS_HOSTS", "localhost,127.0.0.1,testserver").split(",") if h.strip()]
    if os.getenv("RENDER"):
        if "*.onrender.com" not in hosts:
            hosts.append("*.onrender.com")
        host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
        if host and host not in hosts:
            hosts.append(host)
    if os.getenv("VERCEL"):
        if "*.vercel.app" not in hosts:
            hosts.append("*.vercel.app")
        for key in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_BRANCH_URL"):
            host = _host_from_url(os.getenv(key, ""))
            if host and host not in hosts:
                hosts.append(host)
    return hosts


# The names this server answers to. Add your own when it sits behind a domain.
ALLOWED_HOSTS = allowed_hosts()

# What people can agree to, and what a project can be approved for.
PURPOSES = {
    "cancer_research": "Cancer research",
    "medicine_response": "How people respond to medicines",
    "organ_health": "Liver and kidney health",
    "ancestry_research": "Ancestry and human history",
}

# Disclosure limits. These numbers are public. Extra logins do not mint a new pool.
# 10 ≈ one modest SNP panel about one person before a profile starts to form.
# 30 is a lifetime cap per purpose so several approved projects cannot stack 10s forever.
# They are a student-scale policy choice, not a fitted utility study.
QUESTIONS_PER_PERSON = 10      # one identity pool, one person, one purpose
QUESTIONS_PER_PURPOSE = 30     # one person, one purpose: all pools together
GROUP_QUESTIONS = 50           # one project's questions about the whole group
MIN_GROUP = 20                 # smallest group a count is given for
COUNT_STEP = 5                 # counts are rounded to this, and hidden below it
COUNT_PRIVACY = 0.5            # geometric-noise heuristic; not a DP accountant
