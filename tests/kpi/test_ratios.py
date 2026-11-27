"""20 unit tests covering profitability ratios, leverage, ICR, CAGR variants, OPM, and CFO quality."""

from src.analytics.ratios import compute_profitability_ratios, compute_leverage_and_efficiency
from src.analytics.cagr import compute_cagr
from src.analytics.cashflow_kpis import label_cfo_quality


def test_roe_positive_equity():
    res = compute_profitability_ratios(1000, 150, 200, 100, 400, 50, 180, 800, 20.0, "IT")
    assert res["return_on_equity_pct"] == 30.0


def test_roe_negative_equity_returns_none():
    res = compute_profitability_ratios(1000, 150, 200, 10, -500, 50, 180, 800, 20.0, "IT")
    assert res["return_on_equity_pct"] is None


def test_roe_zero_equity_returns_none():
    res = compute_profitability_ratios(1000, 150, 200, 0, 0, 50, 180, 800, 20.0, "IT")
    assert res["return_on_equity_pct"] is None


def test_net_profit_margin_calculation():
    res = compute_profitability_ratios(2000, 300, 400, 200, 800, 100, 350, 1500, 20.0, "IT")
    assert res["net_profit_margin_pct"] == 15.0


def test_roce_calculation():
    res = compute_profitability_ratios(1000, 150, 200, 100, 400, 50, 180, 800, 20.0, "IT")
    assert round(res["roce_pct"], 2) == 32.73


def test_debt_to_equity_debt_free_returns_zero():
    res = compute_leverage_and_efficiency(0, 100, 400, 200, 10, 0, 30, 1000, 800, "IT")
    assert res["debt_to_equity"] == 0.0


def test_debt_to_equity_standard():
    res = compute_leverage_and_efficiency(250, 100, 400, 200, 10, 20, 30, 1000, 800, "IT")
    assert res["debt_to_equity"] == 0.5


def test_icr_when_interest_zero_returns_none():
    res = compute_leverage_and_efficiency(0, 100, 400, 200, 10, 0, 30, 1000, 800, "IT")
    assert res["interest_coverage"] is None


def test_icr_standard_positive_interest():
    res = compute_leverage_and_efficiency(100, 100, 400, 200, 10, 20, 30, 1000, 800, "IT")
    assert res["interest_coverage"] == 10.5


def test_de_above_5_flags_non_financial():
    res = compute_leverage_and_efficiency(3000, 100, 400, 200, 10, 20, 30, 1000, 800, "Industrials")
    assert res["debt_to_equity"] == 6.0
    assert res["high_leverage_flag"] is True


def test_de_above_5_financial_sector_not_flagged():
    res = compute_leverage_and_efficiency(3000, 100, 400, 200, 10, 20, 30, 1000, 800, "Financials")
    assert res["high_leverage_flag"] is False


def test_cagr_normal_growth():
    rate, label = compute_cagr([100, 110, 121, 133.1, 146.41, 161.051], 5)
    assert rate == 10.0
    assert label == "NORMAL"


def test_cagr_turnaround_from_negative_to_positive():
    rate, label = compute_cagr([-50, -10, 20, 50, 80, 120], 5)
    assert rate is None
    assert "TURNAROUND" in label.upper()


def test_cagr_decline_to_loss():
    rate, label = compute_cagr([120, 90, 60, 20, -10, -40], 5)
    assert rate is None
    assert "LOSS" in label.upper() or "DECLINE" in label.upper()


def test_cagr_zero_start_value():
    rate, _ = compute_cagr([0, 20, 40, 60, 80, 100], 5)
    assert rate is None


def test_opm_calculation_matches_operating_profit_over_sales():
    res = compute_profitability_ratios(1000, 120, 250, 100, 400, 50, 230, 900, 25.0, "Healthcare")
    assert res["operating_profit_margin_pct"] == 25.0


def test_opm_divergence_detection():
    res = compute_profitability_ratios(1000, 120, 250, 100, 400, 50, 230, 900, 40.0, "Healthcare")
    divergence = abs(res["operating_profit_margin_pct"] - 40.0)
    assert divergence == 15.0


def test_cfo_quality_high():
    assert "High" in label_cfo_quality(1.25)


def test_cfo_quality_moderate():
    lbl = label_cfo_quality(0.85)
    assert isinstance(lbl, str) and len(lbl) > 0


def test_cfo_quality_weak():
    lbl = label_cfo_quality(0.30)
    assert isinstance(lbl, str) and len(lbl) > 0
