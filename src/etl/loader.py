"""SQLite and Excel table loader utilities for Nifty 100 datasets."""

from pathlib import Path
import sqlite3
import pandas as pd

DEFAULT_DB_PATH = Path("data/nifty100.db")

EXPECTED_TABLES = [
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


def load_table_dataframe(table_name: str, db_path: Path = DEFAULT_DB_PATH) -> pd.DataFrame:
    """Load a SQLite table into a pandas DataFrame after validating table name."""
    if table_name not in EXPECTED_TABLES and table_name != "financial_ratios":
        raise ValueError(f"Unsupported table name: {table_name}")
    conn = sqlite3.connect(str(db_path))
    try:
        return pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
    finally:
        conn.close()
