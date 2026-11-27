"""Peer group percentile ranking and radar comparison endpoints."""

import statistics
from fastapi import APIRouter, HTTPException
from src.api.database import fetch_all, fetch_one, normalize_ticker

router = APIRouter(tags=["Peers"])

PEER_METRICS = [
    "return_on_equity_pct",
    "roce_pct",
    "net_profit_margin_pct",
    "opm_percentage",
    "debt_to_equity",
    "free_cash_flow_cr",
    "revenue_cagr_5yr",
    "pat_cagr_5yr",
    "interest_coverage",
    "sales",
]

RADAR_METRICS = [
    "return_on_equity_pct",
    "roce_pct",
    "net_profit_margin_pct",
    "opm_percentage",
    "debt_to_equity",
    "free_cash_flow_cr",
    "revenue_cagr_5yr",
    "pat_cagr_5yr",
]


def _percentile_rank(val: float | None, series: list[float]) -> float | None:
    """Calculate percentile rank (0 to 100) of val within series."""
    if val is None or not series:
        return None
    less_or_equal = sum(1 for x in series if x <= val)
    return round((less_or_equal / len(series)) * 100.0, 2)


@router.get("/peers/{group_name}")
def get_peer_group_percentiles(group_name: str) -> list[dict]:
    """Return all companies in a peer group with percentile rank across 10 financial metrics."""
    members = fetch_all(
        """
        WITH latest_ratios AS (
            SELECT fr.*,
                   ROW_NUMBER() OVER (PARTITION BY fr.company_id ORDER BY fr.year_num DESC) AS rn
            FROM financial_ratios fr
        )
        SELECT
            pg.peer_group_name,
            pg.is_benchmark,
            c.company_id,
            c.company_name,
            COALESCE(lr.return_on_equity_pct, c.roe_percentage) AS return_on_equity_pct,
            COALESCE(lr.roce_pct, c.roce_percentage) AS roce_pct,
            lr.net_profit_margin_pct,
            lr.opm_percentage,
            lr.debt_to_equity,
            lr.free_cash_flow_cr,
            lr.revenue_cagr_5yr,
            lr.pat_cagr_5yr,
            lr.interest_coverage,
            lr.sales
        FROM peer_groups pg
        JOIN companies c ON pg.company_id = c.company_id
        LEFT JOIN latest_ratios lr ON c.company_id = lr.company_id AND lr.rn = 1
        WHERE LOWER(pg.peer_group_name) = LOWER(?)
        ORDER BY c.company_id ASC
        """,
        (group_name.strip(),),
    )

    if not members:
        raise HTTPException(status_code=404, detail=f"Peer group '{group_name}' not found")

    metric_pools: dict[str, list[float]] = {
        m: [float(row[m]) for row in members if row.get(m) is not None] for m in PEER_METRICS
    }

    output = []
    for row in members:
        pct_ranks = {
            f"{m}_percentile": _percentile_rank(
                float(row[m]) if row.get(m) is not None else None,
                metric_pools[m],
            )
            for m in PEER_METRICS
        }
        output.append(
            {
                "company_id": row["company_id"],
                "company_name": row["company_name"],
                "peer_group_name": row["peer_group_name"],
                "is_benchmark": bool(row["is_benchmark"]),
                "metrics": {m: row.get(m) for m in PEER_METRICS},
                "percentiles": pct_ranks,
            }
        )
    return output


@router.get("/companies/{ticker}/peers/compare")
def compare_company_peers(ticker: str) -> dict:
    """Return 8-axis radar comparison for a company against its peer average and benchmark."""
    cid = normalize_ticker(ticker)
    company_pg = fetch_one(
        "SELECT peer_group_name FROM peer_groups WHERE UPPER(company_id) = ? LIMIT 1",
        (cid,),
    )
    if company_pg is None:
        raise HTTPException(status_code=404, detail=f"Peer group for ticker '{ticker}' not found")

    group_name = company_pg["peer_group_name"]
    peers = fetch_all(
        """
        WITH latest_ratios AS (
            SELECT fr.*,
                   ROW_NUMBER() OVER (PARTITION BY fr.company_id ORDER BY fr.year_num DESC) AS rn
            FROM financial_ratios fr
        )
        SELECT
            pg.company_id,
            pg.is_benchmark,
            c.company_name,
            COALESCE(lr.return_on_equity_pct, c.roe_percentage) AS return_on_equity_pct,
            COALESCE(lr.roce_pct, c.roce_percentage) AS roce_pct,
            lr.net_profit_margin_pct,
            lr.opm_percentage,
            lr.debt_to_equity,
            lr.free_cash_flow_cr,
            lr.revenue_cagr_5yr,
            lr.pat_cagr_5yr
        FROM peer_groups pg
        JOIN companies c ON pg.company_id = c.company_id
        LEFT JOIN latest_ratios lr ON c.company_id = lr.company_id AND lr.rn = 1
        WHERE pg.peer_group_name = ?
        """,
        (group_name,),
    )

    target = next((p for p in peers if p["company_id"].upper() == cid), None)
    benchmark = next((p for p in peers if p["is_benchmark"]), peers[0] if peers else None)

    peer_avg = {}
    for m in RADAR_METRICS:
        vals = [float(p[m]) for p in peers if p.get(m) is not None]
        peer_avg[m] = round(float(statistics.mean(vals)), 2) if vals else None

    return {
        "ticker": cid,
        "peer_group_name": group_name,
        "axes": RADAR_METRICS,
        "company_values": {m: target.get(m) for m in RADAR_METRICS} if target else {},
        "peer_group_average": peer_avg,
        "benchmark_company": {
            "company_id": benchmark["company_id"] if benchmark else None,
            "company_name": benchmark["company_name"] if benchmark else None,
            "values": {m: benchmark.get(m) for m in RADAR_METRICS} if benchmark else {},
        },
    }
