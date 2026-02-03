"""Database connection pool management."""

import os
from contextlib import contextmanager
from .schema import create_tables

import psycopg2
from psycopg2 import pool

# Global connection pool
_pool: pool.ThreadedConnectionPool | None = None


def get_pool() -> pool.ThreadedConnectionPool:
    """Get or create the connection pool."""
    global _pool
    if _pool is None:
        _pool = pool.ThreadedConnectionPool(
            minconn=2,
            maxconn=10,
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=int(os.getenv("POSTGRES_PORT", "5432")),
            database=os.getenv("POSTGRES_DB", "gyde"),
            user=os.getenv("POSTGRES_USER", "gyde"),
            password=os.getenv("POSTGRES_PASSWORD", "gyde_dev_password"),
        )
    return _pool


def close_pool() -> None:
    """Close the connection pool."""
    global _pool
    if _pool is not None:
        _pool.closeall()
        _pool = None


@contextmanager
def get_connection():
    """Get a connection from the pool.

    Usage:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT ...")
    """
    pool = get_pool()
    conn = pool.getconn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        pool.putconn(conn)


def init_db() -> None:
    """Initialize the database schema (tables only, use scripts/seed.py for data)."""
    with get_connection() as conn:
        create_tables(conn)
        print("Database tables created successfully.")
