"""Multi-metric financial screener endpoint with validation."""

from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from src.api.database import fetch_all

router = APIRouter(tags=["Screener"])


@router.get("/screener")
def screen_companies(
    min_roe: Optional[float] = Query(default=None, description="Minimum Return on Equity (%)"),
    max_de: Optional[float] = Query(default=None, description="Maximum Debt-to-Equity ratio"),
    min_fcf: Optional[float] = Query(default=None, description="Minimum Free Cash Flow (Cr)"),
    sector: Optional[str] = Query(default=None, description="Broad sector filter"),
    min_rev_cagr_5yr: Optional[float] = Query(default=None, description="Minimum 5-year Revenue CAGR (%)"),
    min_pat_cagr_5yr: Optional[float] = Query(default=None, description="Minimum 5-year PAT CAGR (%)"),
    max_pe: Optional[float] = Query(default=None, description="Maximum P/E multiple"),
) -> list[dict]:
    """Filter and rank Nifty 100 companies by profitability, leverage, growth, and valuation."""
    if max_de is not None and max_de < 0:
        raise HTTPException(status_code=400, detail="max_de cannot be negative")
    if max_pe is not None and max_pe <= 0:
        raise HTTPException(status_code=400, detail="max_pe must be greater than 0")
    if min_roe is not None and (min_roe < -500 or min_roe > 1000):
        raise HTTPException(status_code=400, detail="min_roe out of valid bounds")

    query = """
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
            c.company_id,
            c.company_name,
            s.broad_sector,
            s.sub_sector,
            s.market_cap_category,
            COALESCE(lr.return_on_equity_pct, c.roe_percentage) AS return_on_equity_pct,
            COALESCE(lr.roce_pct, c.roce_percentage) AS roce_pct,
            lr.debt_to_equity,
            lr.free_cash_flow_cr,
            lr.revenue_cagr_5yr,
            lr.pat_cagr_5yr,
            lr.opm_percentage,
            CASE
                WHEN lr.eps IS NOT NULL AND lr.eps > 0 AND lp.close_price IS NOT NULL
                THEN ROUND(lp.close_price / lr.eps, 2)
                ELSE NULL
            END AS pe_ratio
        FROM companies c
        LEFT JOIN sectors s ON c.company_id = s.company_id
        LEFT JOIN latest_ratios lr ON c.company_id = lr.company_id AND lr.rn = 1
        LEFT JOIN latest_prices lp ON c.company_id = lp.company_id AND lp.rn = 1
        WHERE 1=1
    """
    params: list = []

    if min_roe is not None:
        query += " AND COALESCE(lr.return_on_equity_pct, c.roe_percentage) >= ?"
        params.append(min_roe)
    if max_de is not None:
        query += " AND lr.debt_to_equity IS NOT NULL AND lr.debt_to_equity <= ?"
        params.append(max_de)
    if min_fcf is not None:
        query += " AND lr.free_cash_flow_cr IS NOT NULL AND lr.free_cash_flow_cr >= ?"
        params.append(min_fcf)
    if sector is not None:
        query += " AND LOWER(s.broad_sector) = LOWER(?)"
        params.append(sector.strip())
    if min_rev_cagr_5yr is not None:
        query += " AND lr.revenue_cagr_5yr IS NOT NULL AND lr.revenue_cagr_5yr >= ?"
        params.append(min_rev_cagr_5yr)
    if min_pat_cagr_5yr is not None:
        query += " AND lr.pat_cagr_5yr IS NOT NULL AND lr.pat_cagr_5yr >= ?"
        params.append(min_pat_cagr_5yr)
    if max_pe is not None:
        query += " AND lr.eps IS NOT NULL AND lr.eps > 0 AND lp.close_price IS NOT NULL AND (lp.close_price / lr.eps) <= ?"
        params.append(max_pe)

    query += " ORDER BY return_on_equity_pct DESC NULLS LAST"
    return fetch_all(query, tuple(params))
