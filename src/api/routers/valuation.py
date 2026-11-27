"""Historical valuation multiples endpoint (2019-2024)."""

from fastapi import APIRouter, HTTPException
from src.api.database import fetch_all, fetch_one, normalize_ticker

router = APIRouter(tags=["Valuation"])


@router.get("/market-cap/{ticker}")
def get_historical_valuation(ticker: str) -> dict:
    """Return historical valuation multiples (P/E, P/B, EV/EBITDA, dividend yield) for 2019-2024."""
    cid = normalize_ticker(ticker)
    company = fetch_one(
        "SELECT company_id, company_name, book_value, face_value FROM companies WHERE UPPER(company_id) = ?",
        (cid,),
    )
    if company is None:
        raise HTTPException(status_code=404, detail=f"Company ticker '{ticker}' not found")

    prices = fetch_all(
        """
        SELECT SUBSTR(date, 1, 4) AS yr, AVG(close_price) AS avg_close
        FROM stock_prices
        WHERE company_id = ? AND SUBSTR(date, 1, 4) BETWEEN '2019' AND '2024'
        GROUP BY SUBSTR(date, 1, 4)
        ORDER BY yr ASC
        """,
        (company["company_id"],),
    )
    price_map = {p["yr"]: p["avg_close"] for p in prices}

    ratios = fetch_all(
        """
        SELECT CAST(year_num AS TEXT) AS yr, eps, operating_profit, dividend_payout,
               equity_capital, reserves, borrowings
        FROM financial_ratios
        WHERE company_id = ? AND year_num BETWEEN 2019 AND 2024
        ORDER BY year_num ASC
        """,
        (company["company_id"],),
    )

    history = []
    for r in ratios:
        yr = r["yr"]
        px = price_map.get(yr)
        eps = r.get("eps")
        bv = company.get("book_value")
        fv = company.get("face_value") or 1.0
        eq_cap = r.get("equity_capital") or 0.0
        shares = (eq_cap / fv) if fv and eq_cap else None
        mcap = (px * shares) if (px and shares) else None
        borrowings = r.get("borrowings") or 0.0
        op_profit = r.get("operating_profit")
        div_payout = r.get("dividend_payout")

        pe = round(px / eps, 2) if (px and eps and eps > 0) else None
        pb = round(px / bv, 2) if (px and bv and bv > 0) else None
        ev_ebitda = round((mcap + borrowings) / op_profit, 2) if (mcap and op_profit and op_profit > 0) else None
        div_yield = round((div_payout / pe), 2) if (div_payout is not None and pe and pe > 0) else None

        history.append(
            {
                "year": int(yr),
                "avg_close_price": round(px, 2) if px else None,
                "pe_ratio": pe,
                "pb_ratio": pb,
                "ev_ebitda": ev_ebitda,
                "dividend_yield_pct": div_yield,
            }
        )

    return {
        "company_id": company["company_id"],
        "company_name": company["company_name"],
        "valuation_history": history,
    }
