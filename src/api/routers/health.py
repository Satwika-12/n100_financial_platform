"""Health check endpoint returning database row counts, uptime, and API version."""

import time
from fastapi import APIRouter
from src.api.database import CORE_TABLES, get_connection

router = APIRouter(tags=["Health"])

APP_START_TIME = time.time()
API_VERSION = "1.0.0"


@router.get("/health")
def health_check() -> dict:
    """Return service health status, row counts for all 10 tables, uptime, and version."""
    conn = get_connection()
    row_counts: dict[str, int] = {}
    try:
        for table in CORE_TABLES:
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            row_counts[table] = int(count)
    finally:
        conn.close()

    return {
        "status": "ok",
        "db_row_counts": row_counts,
        "uptime_seconds": round(time.time() - APP_START_TIME, 2),
        "version": API_VERSION,
    }
