"""Sector aggregation and sector-filtered company listing endpoints."""

import statistics
from fastapi import APIRouter, HTTPException
from src.api.database import fetch_all

router = APIRouter(prefix="/sectors", tags=["Sectors"])


def _safe_median(values: list[float]) -> float | None:
    """Compute median of non-null numeric values or return None."""
    clean = [v for v in values if v is not None]
    return round(float(statistics.median(clean)), 2) if clean else None


@router.get("")
def list_sectors() -> list[dict]:
    """Return all sectors with company counts and median ROE, P/E, and Debt-to-Equity."""
    rows = fetch_all(
        """
        WITH latest_ratios AS (
            SELECT fr.*,
                   ROW_NUMBER() OVER (PARTITION BY fr.company_id ORDER BY fr.year_num DESC) AS rn
            FROM financial_ratios fr
        ),
        latest_prices AS (
            SELECT sp.company_id, sp.close_price,
                   ROW_NUMBER() OVER (PARTITION BY sp.company_id ORDER BY sp.date DESC) AS rn
            FROM stock_prices sp
        )
        SELECT
            s.broad_sector,
            c.company_id,
            COALESCE(lr.return_on_equity_pct, c.roe_percentage) AS roe,
            lr.debt_to_equity AS de,
            CASE
                WHEN lr.eps IS NOT NULL AND lr.eps > 0 AND lp.close_price IS NOT NULL
                THEN lp.close_price / lr.eps
                ELSE NULL
            END AS pe
        FROM sectors s
        JOIN companies c ON s.company_id = c.company_id
        LEFT JOIN latest_ratios lr ON c.company_id = lr.company_id AND lr.rn = 1
        LEFT JOIN latest_prices lp ON c.company_id = lp.company_id AND lp.rn = 1
        """
    )

    grouped: dict[str, list[dict]] = {}
    for r in rows:
        sec = r["broad_sector"] or "Unclassified"
        grouped.setdefault(sec, []).append(r)

    result = []
    for sec_name in sorted(grouped.keys()):
        items = grouped[sec_name]
        result.append(
            {
                "sector": sec_name,
                "company_count": len(items),
                "median_roe": _safe_median([x["roe"] for x in items]),
                "median_pe": _safe_median([x["pe"] for x in items]),
                "median_de": _safe_median([x["de"] for x in items]),
            }
        )
    return result


@router.get("/{sector}/companies")
def get_sector_companies(sector: str) -> list[dict]:
    """Return all companies belonging to a specific sector along with latest year KPIs."""
    rows = fetch_all(
        """
        WITH latest_ratios AS (
            SELECT fr.*,
                   ROW_NUMBER() OVER (PARTITION BY fr.company_id ORDER BY fr.year_num DESC) AS rn
            FROM financial_ratios fr
        )
        SELECT
            c.company_id,
            c.company_name,
            s.broad_sector,
            s.sub_sector,
            s.market_cap_category,
            COALESCE(lr.return_on_equity_pct, c.roe_percentage) AS return_on_equity_pct,
            COALESCE(lr.roce_pct, c.roce_percentage) AS roce_pct,
            lr.opm_percentage,
            lr.net_profit_margin_pct,
            lr.debt_to_equity,
            lr.free_cash_flow_cr,
            lr.revenue_cagr_5yr,
            lr.pat_cagr_5yr,
            lr.interest_coverage
        FROM sectors s
        JOIN companies c ON s.company_id = c.company_id
        LEFT JOIN latest_ratios lr ON c.company_id = lr.company_id AND lr.rn = 1
        WHERE LOWER(s.broad_sector) = LOWER(?)
        ORDER BY c.company_id ASC
        """,
        (sector.strip(),),
    )

    if not rows:
        raise HTTPException(status_code=404, detail=f"Sector '{sector}' not found")
    return rows
