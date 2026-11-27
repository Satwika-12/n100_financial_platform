"""Shared SQLite database connection and query helpers for FastAPI."""

from pathlib import Path
import sqlite3
from typing import Any

DB_PATH = Path("data/nifty100.db")

CORE_TABLES = [
    "companies",
    "profitandloss",
    "balancesheet",
    "cashflow",
    "peer_groups",
    "sectors",
    "stock_prices",
    "prosandcons",
    "analysis",
    "documents",
]


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Return a SQLite connection with Row factory enabled."""
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def fetch_all(query: str, params: tuple[Any, ...] = (), db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    """Execute a SELECT query and return all rows as dictionaries."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def fetch_one(query: str, params: tuple[Any, ...] = (), db_path: Path = DB_PATH) -> dict[str, Any] | None:
    """Execute a SELECT query and return a single row as a dictionary or None."""
    conn = get_connection(db_path)
    try:
        row = conn.execute(query, params).fetchone()
        return dict(row) if row is not None else None
    finally:
        conn.close()


def normalize_ticker(ticker: str) -> str:
    """Normalize incoming ticker parameter to uppercase stripped format."""
    return ticker.strip().upper()
