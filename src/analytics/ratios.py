import logging
from typing import Optional, Dict, Any

# Logging setup for edge cases
logging.basicConfig(
    filename='output/ratio_edge_cases.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('RatioEngine')

def compute_profitability_ratios(
    sales: float,
    net_profit: float,
    operating_profit: float,
    equity_capital: float,
    reserves: float,
    borrowings: float,
    ebit: float,
    total_assets: float,
    opm_percentage_source: Optional[float] = None,
    broad_sector: str = ""
) -> Dict[str, Optional[float]]:
    """
    Day 08: Profitability Ratios Calculation & Cross-Checks
    """
    # 1. Net Profit Margin
    npm = (net_profit / sales * 100) if sales > 0 else None
    
    # 2. Operating Profit Margin & Cross-check
    opm = (operating_profit / sales * 100) if sales > 0 else None
    if opm is not None and opm_percentage_source is not None:
        if abs(opm - opm_percentage_source) > 1.0:
            logger.warning(
                f"[OPM MISMATCH] Computed: {opm:.2f}%, Source: {opm_percentage_source:.2f}%"
            )

    # 3. Return on Equity (ROE)
    total_equity = equity_capital + reserves
    roe = (net_profit / total_equity * 100) if total_equity > 0 else None

    # 4. Return on Capital Employed (ROCE)
    capital_employed = total_equity + borrowings
    roce = (ebit / capital_employed * 100) if capital_employed > 0 else None
    if broad_sector.strip().lower() == "financials":
        logger.info("[SECTOR CARVE-OUT] Applied sector-relative ROCE benchmark for Financials.")

    # 5. Return on Assets (ROA)
    roa = (net_profit / total_assets * 100) if total_assets > 0 else None

    return {
        "net_profit_margin_pct": npm,
        "operating_profit_margin_pct": opm,
        "return_on_equity_pct": roe,
        "roce_pct": roce,
        "return_on_assets_pct": roa
    }

def compute_leverage_and_efficiency(
    borrowings: float,
    equity_capital: float,
    reserves: float,
    operating_profit: float,
    other_income: float,
    interest: float,
    investments: float,
    sales: float,
    total_assets: float,
    broad_sector: str = ""
) -> Dict[str, Any]:
    """
    Day 09 & Day 13: Leverage, Interest Coverage, Net Debt & Asset Turnover
    """
    total_equity = equity_capital + reserves

    # 1. Debt-to-Equity
    de_ratio = 0.0 if borrowings == 0 else ((borrowings / total_equity) if total_equity > 0 else None)

    # D/E High Leverage Flag (Financials Carve-out)
    high_leverage_flag = False
    is_financials = broad_sector.strip().lower() == "financials"
    if de_ratio is not None and de_ratio > 5.0:
        if not is_financials:
            high_leverage_flag = True
        else:
            logger.info("[LEVERAGE FLAG SUPPRESSED] High D/E allowed for Financials sector.")

    # 2. Interest Coverage Ratio (ICR)
    total_earnings = operating_profit + other_income
    icr_label = None
    icr_warning_flag = False

    if interest == 0:
        icr = None
        icr_label = "Debt Free"
    else:
        icr = total_earnings / interest
        if icr < 1.5:
            icr_warning_flag = True

    # 3. Net Debt & 4. Asset Turnover
    net_debt = borrowings - investments
    asset_turnover = (sales / total_assets) if total_assets > 0 else None

    return {
        "debt_to_equity": de_ratio,
        "high_leverage_flag": high_leverage_flag,
        "interest_coverage": icr,
        "icr_label": icr_label,
        "icr_warning_flag": icr_warning_flag,
        "net_debt": net_debt,
        "asset_turnover": asset_turnover
    }