"""Company profile, historical financial statements, ratios, and tearsheet PDF endpoints."""

from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from src.api.database import fetch_all, fetch_one, normalize_ticker

router = APIRouter(prefix="/companies", tags=["Companies"])

TEARSHEET_DIR = Path("reports/tearsheets")


def _ensure_company_exists(ticker: str) -> dict:
    """Fetch company record or raise HTTP 404 if ticker does not exist."""
    cid = normalize_ticker(ticker)
    company = fetch_one("SELECT * FROM companies WHERE UPPER(company_id) = ?", (cid,))
    if company is None:
        raise HTTPException(status_code=404, detail=f"Company ticker '{ticker}' not found")
    return company


@router.get("")
def list_companies(
    sector: Optional[str] = Query(default=None, description="Filter by broad_sector"),
    market_cap_category: Optional[str] = Query(default=None, description="Filter by market_cap_category"),
    search: Optional[str] = Query(default=None, description="Partial match on company_name or ticker"),
) -> list[dict]:
    """Return list of all companies with core sector and profitability metrics."""
    query = """
        SELECT
            c.company_id AS id,
            c.company_name,
            s.broad_sector,
            s.sub_sector,
            s.market_cap_category,
            c.roe_percentage AS roe_pct,
            c.roce_percentage AS roce_pct
        FROM companies c
        LEFT JOIN sectors s ON c.company_id = s.company_id
        WHERE 1=1
    """
    params: list = []

    if sector:
        query += " AND LOWER(s.broad_sector) = LOWER(?)"
        params.append(sector.strip())
    if market_cap_category:
        query += " AND LOWER(s.market_cap_category) = LOWER(?)"
        params.append(market_cap_category.strip())
    if search:
        query += " AND (LOWER(c.company_name) LIKE LOWER(?) OR LOWER(c.company_id) LIKE LOWER(?))"
        term = f"%{search.strip()}%"
        params.extend([term, term])

    query += " ORDER BY c.company_id ASC"
    return fetch_all(query, tuple(params))


@router.get("/{ticker}")
def get_company_profile(ticker: str) -> dict:
    """Return full company profile with sector metadata and latest year financial KPIs."""
    company = _ensure_company_exists(ticker)
    cid = company["company_id"]

    sector = fetch_one(
        "SELECT broad_sector, sub_sector, index_weight_pct, market_cap_category FROM sectors WHERE company_id = ?",
        (cid,),
    )
    latest_kpis = fetch_one(
        """
        SELECT year_pnl AS latest_year, sales, operating_profit, opm_percentage, net_profit, eps,
               return_on_equity_pct, roce_pct, net_profit_margin_pct, debt_to_equity,
               free_cash_flow_cr, revenue_cagr_5yr, pat_cagr_5yr, interest_coverage, icr_label
        FROM financial_ratios
        WHERE company_id = ?
        ORDER BY year_num DESC
        LIMIT 1
        """,
        (cid,),
    )

    return {
        **company,
        "sector": sector or {},
        "latest_kpis": latest_kpis or {},
    }


def _filter_year_range(rows: list[dict], from_year: Optional[str], to_year: Optional[str]) -> list[dict]:
    """Filter statement rows using optional YYYY-MM year bounds."""
    filtered = rows
    if from_year:
        filtered = [r for r in filtered if str(r.get("year", "")) >= from_year.strip()]
    if to_year:
        filtered = [r for r in filtered if str(r.get("year", "")) <= to_year.strip()]
    return filtered


@router.get("/{ticker}/pl")
def get_company_pl(
    ticker: str,
    from_year: Optional[str] = Query(default=None, description="Start period in YYYY-MM format"),
    to_year: Optional[str] = Query(default=None, description="End period in YYYY-MM format"),
) -> list[dict]:
    """Return historical Profit & Loss statement records for a company."""
    company = _ensure_company_exists(ticker)
    rows = fetch_all(
        "SELECT * FROM profitandloss WHERE company_id = ? ORDER BY year ASC",
        (company["company_id"],),
    )
    return _filter_year_range(rows, from_year, to_year)


@router.get("/{ticker}/bs")
def get_company_bs(
    ticker: str,
    from_year: Optional[str] = Query(default=None, description="Start period in YYYY-MM format"),
    to_year: Optional[str] = Query(default=None, description="End period in YYYY-MM format"),
) -> list[dict]:
    """Return historical Balance Sheet statement records for a company."""
    company = _ensure_company_exists(ticker)
    rows = fetch_all(
        "SELECT * FROM balancesheet WHERE company_id = ? ORDER BY year ASC",
        (company["company_id"],),
    )
    return _filter_year_range(rows, from_year, to_year)


@router.get("/{ticker}/cashflow")
def get_company_cashflow(
    ticker: str,
    from_year: Optional[str] = Query(default=None, description="Start period in YYYY-MM format"),
    to_year: Optional[str] = Query(default=None, description="End period in YYYY-MM format"),
) -> list[dict]:
    """Return historical Cash Flow statement records for a company."""
    company = _ensure_company_exists(ticker)
    rows = fetch_all(
        "SELECT * FROM cashflow WHERE company_id = ? ORDER BY year ASC",
        (company["company_id"],),
    )
    return _filter_year_range(rows, from_year, to_year)


@router.get("/{ticker}/ratios")
def get_company_ratios(
    ticker: str,
    year: Optional[str] = Query(default=None, description="Optional single year filter (YYYY or YYYY-MM)"),
) -> list[dict]:
    """Return computed financial ratios across all years or a specific year for a company."""
    company = _ensure_company_exists(ticker)
    cid = company["company_id"]

    rows = fetch_all(
        """
        SELECT
            p.company_id,
            p.year,
            p.sales,
            p.operating_profit,
            p.opm_percentage,
            p.net_profit,
            p.eps,
            CASE WHEN p.sales > 0 THEN ROUND((p.net_profit * 100.0) / p.sales, 2) ELSE NULL END AS net_profit_margin_pct,
            CASE WHEN (COALESCE(b.equity_capital, 0) + COALESCE(b.reserves, 0)) > 0
                 THEN ROUND((p.net_profit * 100.0) / (COALESCE(b.equity_capital, 0) + COALESCE(b.reserves, 0)), 2)
                 ELSE NULL END AS return_on_equity_pct,
            CASE WHEN (COALESCE(b.equity_capital, 0) + COALESCE(b.reserves, 0)) > 0
                 THEN ROUND(COALESCE(b.borrowings, 0) * 1.0 / (COALESCE(b.equity_capital, 0) + COALESCE(b.reserves, 0)), 2)
                 ELSE NULL END AS debt_to_equity,
            CASE WHEN p.interest > 0 THEN ROUND((p.operating_profit + COALESCE(p.other_income, 0)) / p.interest, 2) ELSE NULL END AS interest_coverage,
            (COALESCE(cf.operating_activity, 0) + COALESCE(cf.investing_activity, 0)) AS free_cash_flow_cr
        FROM profitandloss p
        LEFT JOIN balancesheet b ON p.company_id = b.company_id AND p.year = b.year
        LEFT JOIN cashflow cf ON p.company_id = cf.company_id AND p.year = cf.year
        WHERE p.company_id = ?
        ORDER BY p.year ASC
        """,
        (cid,),
    )
    if year:
        yr_clean = year.strip()
        rows = [r for r in rows if yr_clean in str(r.get("year", ""))]
    return rows


@router.get("/{ticker}/tearsheet")
def get_company_tearsheet(ticker: str) -> FileResponse:
    """Return pre-generated PDF tearsheet as a binary file download."""
    company = _ensure_company_exists(ticker)
    cid = company["company_id"]

    candidates = [
        TEARSHEET_DIR / f"{cid}_tearsheet.pdf",
        TEARSHEET_DIR / f"{cid}.pdf",
    ]
    for pdf_path in candidates:
        if pdf_path.exists():
            return FileResponse(
                path=str(pdf_path),
                media_type="application/pdf",
                filename=f"{cid}_tearsheet.pdf",
            )

    raise HTTPException(status_code=404, detail=f"Tearsheet PDF not found for '{cid}'")
