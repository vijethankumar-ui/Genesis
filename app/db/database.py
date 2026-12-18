"""PostgreSQL connections. ``with get_connection() as conn`` is one transaction."""

import atexit
from functools import lru_cache
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.core import config


def _settings(dbname: str) -> dict:
    if not config.DB_PASSWORD:
        raise RuntimeError("DB_PASSWORD is missing from .env")
    return {
        "host": config.DB_HOST, "port": config.DB_PORT, "dbname": dbname,
        "user": config.DB_USER, "password": config.DB_PASSWORD, "connect_timeout": 3,
    }


@lru_cache(maxsize=1)
def pool() -> ConnectionPool:
    wait = 30 if config.DATABASE_URL else 4
    common = dict(min_size=1, max_size=10, timeout=wait, open=True, check=ConnectionPool.check_connection)
    if config.DATABASE_URL:
        connections = ConnectionPool(conninfo=config.DATABASE_URL, kwargs={"row_factory": dict_row}, **common)
    else:
        connections = ConnectionPool(kwargs={**_settings(config.DB_NAME), "row_factory": dict_row}, **common)
    atexit.register(connections.close)
    return connections


def get_connection():
    """Commits when the block ends normally, rolls back if it raises."""
    return pool().connection()


def create_database() -> None:
    """Create the database if it isn't there yet, then every table."""
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    if config.DATABASE_URL:
        with get_connection() as conn:
            conn.execute(schema)
        return
    with psycopg.connect(**_settings("postgres"), autocommit=True) as conn:
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (config.DB_NAME,)).fetchone():
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(config.DB_NAME)))
    with get_connection() as conn:
        conn.execute(schema)
