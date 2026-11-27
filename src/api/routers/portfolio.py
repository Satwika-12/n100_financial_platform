"""Portfolio-wide percentile distribution endpoint across all 92 Nifty 100 companies."""

from pathlib import Path
import pandas as pd
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/portfolio", tags=["Portfolio"])

PORTFOLIO_STATS_CSV = Path("output/portfolio_stats.csv")


@router.get("/stats")
def get_portfolio_stats() -> list[dict]:
    """Return P10 through P90 percentile statistics for 10 core KPIs across all 92 companies."""
    if not PORTFOLIO_STATS_CSV.exists():
        raise HTTPException(status_code=404, detail="Portfolio statistics file not generated yet")

    df = pd.read_csv(PORTFOLIO_STATS_CSV)
    return df.where(pd.notnull(df), None).to_dict(orient="records")
